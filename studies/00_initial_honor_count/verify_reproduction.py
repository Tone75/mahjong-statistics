#!/usr/bin/env python3
"""Independent verification of the 100,000 initial-hand honor count experiment.

Verifies:
1. Exact rational hypergeometric distribution using Python's fractions.Fraction.
2. Row-by-row integrity and SHA-256 of initial_hands.csv.gz (100,000 hands).
3. All 14 honor-count categories (0..13) in honor_distribution.csv.
4. Summary statistics and individual 95% Wilson intervals in summary.json.
5. Optional byte-level and row-by-row comparison against a reference directory.
"""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_TARGET = BASE_DIR / "results"

EXPECTED_RAW_GZ_SHA256 = "8f2601620c77127dd814581376f13ce5afef698e8483988c39d5b6b2b06fa43f"
EXPECTED_COUNTS = [4246, 16112, 26972, 26544, 16374, 7056, 2145, 466, 73, 10, 2, 0, 0, 0]
EXPECTED_N = 100_000
EXPECTED_SEED_START = 20_261_130


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_gunzip(path: Path) -> str:
    with gzip.open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def wilson_95(k: int, n: int) -> tuple[float, float]:
    z = NormalDist().inv_cdf(0.975)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return center - half, center + half


def read_dist(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def verify_directory(
    target_dir: Path,
    reference_dir: Path | None = None,
) -> dict:
    # 1. Exact rational hypergeometric distribution checks
    total_comb = math.comb(136, 13)
    exact_probs = [
        Fraction(math.comb(28, k) * math.comb(108, 13 - k), total_comb)
        for k in range(14)
    ]
    assert sum(exact_probs) == Fraction(1, 1), "Exact probabilities must sum to 1"

    exact_mean = sum(k * p for k, p in enumerate(exact_probs))
    expected_mean = Fraction(13 * 28, 136)
    assert exact_mean == expected_mean, f"Mean mismatch: {exact_mean} != {expected_mean}"

    exact_var = sum(((k - exact_mean) ** 2) * p for k, p in enumerate(exact_probs))
    expected_var = Fraction(13 * 28 * (136 - 28) * (136 - 13), 136 * 136 * (136 - 1))
    assert exact_var == expected_var, f"Variance mismatch: {exact_var} != {expected_var}"

    # 2. Raw data SHA-256 and row-by-row integrity
    target_gz = target_dir / "initial_hands.csv.gz"
    target_gz_sha = sha256_file(target_gz)
    target_raw_sha = sha256_gunzip(target_gz)

    assert target_gz_sha == EXPECTED_RAW_GZ_SHA256, (
        f"initial_hands.csv.gz SHA-256 mismatch: {target_gz_sha} != {EXPECTED_RAW_GZ_SHA256}"
    )

    recounted = [0] * 14
    n_rows = 0
    with gzip.open(target_gz, "rt", encoding="utf-8", newline="") as ft:
        reader = csv.reader(ft)
        header = next(reader)
        expected_header = ["sample_id", "seed", "player_id", "honor_count"] + [
            f"tile_{i + 1:02d}" for i in range(13)
        ]
        assert header == expected_header, f"Unexpected header: {header}"
        for row in reader:
            n_rows += 1
            sample_id = int(row[0])
            seed = int(row[1])
            player_id = int(row[2])
            honor_count = int(row[3])
            tiles = [int(x) for x in row[4:]]
            assert sample_id == n_rows - 1
            assert seed == EXPECTED_SEED_START + sample_id
            assert player_id == 1
            assert len(tiles) == 13
            assert len(set(tiles)) == 13
            assert all(0 <= t < 136 for t in tiles)
            assert honor_count == sum(t >= 108 for t in tiles)
            recounted[honor_count] += 1

    assert n_rows == EXPECTED_N, f"Expected {EXPECTED_N} rows, got {n_rows}"
    assert recounted == EXPECTED_COUNTS, f"Category counts mismatch: {recounted} != {EXPECTED_COUNTS}"

    # 3. Verify all 14 categories in honor_distribution.csv
    dist_target = read_dist(target_dir / "honor_distribution.csv")
    assert len(dist_target) == 14
    for k in range(14):
        assert int(dist_target[k]["honor_count"]) == k
        assert int(dist_target[k]["observations"]) == recounted[k]
        emp = float(dist_target[k]["empirical_probability"])
        th = float(dist_target[k]["theoretical_probability"])
        diff_pp = float(dist_target[k]["difference_percentage_points"])
        assert abs(emp - recounted[k] / EXPECTED_N) < 1e-15
        assert abs(th - float(exact_probs[k])) < 1e-15
        assert abs(diff_pp - (emp - th) * 100.0) < 1e-12

    # 4. Verify summary.json numeric consistency & Wilson intervals
    sum_target = json.loads((target_dir / "summary.json").read_text(encoding="utf-8"))
    exact_emp_mean = Fraction(sum(k * c for k, c in enumerate(recounted)), EXPECTED_N)
    assert sum_target["sample_size"] == EXPECTED_N
    assert sum_target["riichienv_version"] == "0.4.11"
    assert sum_target["raw_data_sha256"] == target_gz_sha
    assert abs(sum_target["mean_empirical"] - float(exact_emp_mean)) < 1e-14
    assert abs(sum_target["mean_theory"] - float(exact_mean)) < 1e-14
    assert abs(sum_target["variance_theory"] - float(exact_var)) < 1e-14

    event_ks = {
        "no_honors": [0],
        "two_or_three_honors": [2, 3],
        "at_least_five_honors": list(range(5, 14)),
        "at_least_six_honors": list(range(6, 14)),
    }
    coverage = {}
    for name, ks in event_ks.items():
        succ = sum(recounted[k] for k in ks)
        th_exact = float(sum(exact_probs[k] for k in ks))
        lo, hi = wilson_95(succ, EXPECTED_N)
        ev = sum_target["events"][name]
        assert ev["successes"] == succ
        assert abs(ev["empirical_probability"] - succ / EXPECTED_N) < 1e-15
        assert abs(ev["theoretical_probability"] - th_exact) < 1e-15
        assert abs(ev["wilson_95_lower"] - lo) < 1e-12
        assert abs(ev["wilson_95_upper"] - hi) < 1e-12
        coverage[name] = {
            "successes": succ,
            "empirical": succ / EXPECTED_N,
            "theoretical": th_exact,
            "wilson_95": [lo, hi],
            "theory_inside_individual_95_wilson": lo <= th_exact <= hi,
        }

    report: dict = {
        "status": "ALL_CHECKS_PASSED",
        "rows_verified": n_rows,
        "raw_gz_sha256": target_gz_sha,
        "raw_gz_sha256_matches_expected": target_gz_sha == EXPECTED_RAW_GZ_SHA256,
        "uncompressed_csv_sha256": target_raw_sha,
        "all_14_categories_exact_count_match": True,
        "recounted_14_categories": recounted,
        "exact_rational_theory": {
            "probability_sum": str(sum(exact_probs)),
            "mean_exact_fraction": str(exact_mean),
            "mean_float": float(exact_mean),
            "variance_exact_fraction": str(exact_var),
            "variance_float": float(exact_var),
            "p_ge_5_float": float(sum(exact_probs[5:])),
        },
        "exact_empirical_mean_fraction": str(exact_emp_mean),
        "mean_empirical_float": sum_target["mean_empirical"],
        "event_wilson_coverage": coverage,
        "target_platform": sum_target["platform"],
    }

    # 5. Optional comparison against reference directory
    if reference_dir is not None:
        ref_gz = reference_dir / "initial_hands.csv.gz"
        ref_gz_sha = sha256_file(ref_gz)
        ref_raw_sha = sha256_gunzip(ref_gz)
        assert ref_gz_sha == target_gz_sha, "Gzip SHA-256 differs from reference"
        assert ref_raw_sha == target_raw_sha, "Uncompressed CSV payload differs from reference"

        mismatched_rows = 0
        with gzip.open(ref_gz, "rt", encoding="utf-8", newline="") as fr, gzip.open(
            target_gz, "rt", encoding="utf-8", newline=""
        ) as ft:
            for row_r, row_t in zip(csv.reader(fr), csv.reader(ft), strict=True):
                if row_r != row_t:
                    mismatched_rows += 1
        assert mismatched_rows == 0, f"Found {mismatched_rows} mismatched rows vs reference"

        dist_ref = read_dist(reference_dir / "honor_distribution.csv")
        assert len(dist_ref) == 14
        max_csv_diff = 0.0
        for k in range(14):
            assert int(dist_ref[k]["observations"]) == int(dist_target[k]["observations"])
            max_csv_diff = max(
                max_csv_diff,
                abs(float(dist_ref[k]["empirical_probability"]) - float(dist_target[k]["empirical_probability"])),
                abs(float(dist_ref[k]["theoretical_probability"]) - float(dist_target[k]["theoretical_probability"])),
            )
        assert max_csv_diff < 1e-15

        sum_ref = json.loads((reference_dir / "summary.json").read_text(encoding="utf-8"))
        assert abs(sum_target["mean_empirical"] - sum_ref["mean_empirical"]) < 1e-14
        assert abs(
            sum_target["variance_empirical_unbiased"] - sum_ref["variance_empirical_unbiased"]
        ) < 1e-14

        report["reference_comparison"] = {
            "row_by_row_mismatches": mismatched_rows,
            "gz_sha256_identical": ref_gz_sha == target_gz_sha,
            "uncompressed_csv_identical": ref_raw_sha == target_raw_sha,
            "max_csv_probability_diff": max_csv_diff,
            "mean_empirical_abs_diff": abs(sum_target["mean_empirical"] - sum_ref["mean_empirical"]),
            "reference_platform": sum_ref["platform"],
        }

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        type=Path,
        default=DEFAULT_TARGET,
        help="Directory containing initial_hands.csv.gz, honor_distribution.csv, and summary.json",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        default=None,
        help="Optional reference results directory for byte-level and row-by-row comparison",
    )
    args = parser.parse_args()
    report = verify_directory(args.target, args.reference)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
