"""Build the article tables from the integer counts in results/ (Python 3.10+)."""
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb, factorial, prod, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def records(name):
    with (RESULTS / name).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            yield {key: int(value) for key, value in row.items()}


def export(name, rows):
    with (RESULTS / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def average(counts):
    return Fraction(sum(value * n for value, n in counts.items()), sum(counts.values()))


def weight_for_shape(shape):
    # Frequency of distinct honors chosen at each multiplicity, including zero.
    multiplicities = Counter(shape)
    multiplicities[0] = 7 - len(shape)
    assignments = factorial(7) // prod(factorial(x) for x in multiplicities.values())
    return assignments * prod(comb(4, copies) for copies in shape)


def sample_summary(rows):
    n = sum(row["n"] for row in rows)
    total = sum(row["sum_shanten"] for row in rows)
    second = sum(row["sum_shanten_sq"] for row in rows)
    if not n:
        return {"n": n, "mean": None, "standard_error": None}
    mu = total / n
    se = sqrt((second - total * mu) / ((n - 1) * n)) if n > 1 else None
    return {"n": n, "mean": mu, "standard_error": se}


def main():
    totals = Counter()
    by_count = defaultdict(Counter)
    by_shape = defaultdict(Counter)
    columns = ["singleton_types", "pair_types", "triplet_types", "quad_types"]
    for row in records("exact_distribution.csv"):
        h, s, weight = row["honors"], row["shanten"], row["ways"]
        shape = tuple(size for size in range(4, 0, -1) for _ in range(row[columns[size - 1]]))
        assert sum(shape) == h
        totals[s] += weight
        by_count[h][s] += weight
        by_shape[shape][s] += weight
    # Published 13-tile totals in Rascal, 麻雀の数学, section 12.
    benchmark = [39270395383132, 3006175115638776, 45249205945148216,
                 175141291509958900, 192909046305573888, 63384201353756672,
                 4045365540028416]
    assert dict(totals) == dict(enumerate(benchmark))
    assert totals.total() == comb(136, 13)
    for h, counts in by_count.items():
        assert counts.total() == comb(28, h) * comb(108, 13 - h)
    for shape, counts in by_shape.items():
        assert counts.total() == weight_for_shape(shape) * comb(108, 13 - sum(shape))

    family_counts = defaultdict(Counter)
    for row in records("form_distributions.csv"):
        h, n, c, k, w = (row[key] for key in ["honors", "normal", "seven_pairs", "thirteen_orphans", "ways"])
        family_counts[h]["all"] += w
        family_counts[h]["normal_sum"] += n * w
        family_counts[h]["normal_seven_sum"] += min(n, c) * w
        family_counts[h]["special_closer"] += (min(c, k) < n) * w
    samples = {tag: {r["honor_count"]: r for r in records(tag + "_by_count.csv")}
               for tag in ["replay", "simulation"]}

    count_rows = []
    for h in range(14):
        counts = by_count[h]
        size = counts.total()
        f = family_counts[h]
        assert f["all"] == size
        row = dict(honors=h, ways=size, p_honors=size / totals.total(),
                   mean=float(average(counts)), p_tenpai=counts[0] / size,
                   p_one=counts[1] / size, p_at_most_one=(counts[0] + counts[1]) / size,
                   mean_normal=f["normal_sum"] / size,
                   mean_normal_or_seven=f["normal_seven_sum"] / size,
                   p_special_strictly_closer=f["special_closer"] / size)
        for tag, bins in samples.items():
            for key, value in sample_summary([bins[h]]).items():
                row[f"{tag}_{key}"] = value
        count_rows.append(row)
    export("by_honor_count.csv", count_rows)

    shape_rows = []
    for shape in [(1,1,1,1,1), (2,1,1,1), (2,2,1), (3,1,1), (3,2), (4,1)]:
        counts = by_shape[shape]
        shape_rows.append(dict(pattern="+".join(map(str, shape)), ways=counts.total(),
                               share_given_h5=counts.total() / by_count[5].total(),
                               mean=float(average(counts)), p_tenpai=counts[0] / counts.total(),
                               p_at_most_one=(counts[0] + counts[1]) / counts.total()))
    export("five_honor_patterns.csv", shape_rows)

    differences = Counter()
    loose, triplet = Counter(), Counter()
    for row in records("paired_h5.csv"):
        a, b, w = row["five_singles"], row["triplet_two_singles"], row["ways"]
        differences[a - b] += w
        loose[a] += w
        triplet[b] += w
    assert differences.total() == comb(108, 8)
    for shape, marginal in [((1,1,1,1,1), loose), ((3,1,1), triplet)]:
        assert all(marginal[s] * weight_for_shape(shape) == by_shape[shape][s] for s in range(7))
    export("paired_difference.csv",
           [dict(delta_loose_minus_triplet=x, ways=n, probability=n / differences.total())
            for x, n in sorted(differences.items())])

    # Independent direct enumeration of all eight-numbered-tile count vectors.
    for row in records("exact_five_by_pattern.csv"):
        shape = tuple(int(char) for char in str(row["pattern"]))
        assert row["best"] * weight_for_shape(shape) == by_shape[shape][row["shanten"]]
    independent = Counter()
    for row in records("exact_five_paired.csv"):
        if row["pattern_a"] == 11111 and row["pattern_b"] == 311:
            independent[row["shanten_a_minus_b"]] += row["best"]
    assert independent == differences
    reversals = list(records("exact_five_reversals.csv"))
    assert sum(r["total"] for r in reversals) == differences.total()
    reversed_weight = sum(n for delta, n in differences.items() if delta < 0)
    assert sum(r["all_distinct_beats_triplet"] for r in reversals) == reversed_weight
    assert all(r["all_distinct_beats_triplet"] == r["of_which_orphans_strictly_best"]
               for r in reversals)

    mu = average(totals)
    variance = sum((s - mu) ** 2 * w for s, w in totals.items()) / totals.total()

    def explained(groups):
        between = sum((average(b) - mu) ** 2 * b.total() for b in groups.values())
        return float(between / (totals.total() * variance))

    summary = dict(physical_deals=totals.total(), exact_mean=float(mu),
                   shanten_distribution=dict(sorted(totals.items())),
                   variance_explained_by_honor_count=explained(by_count),
                   variance_explained_by_honor_pattern=explained(by_shape),
                   paired_mean_difference=float(average(differences)),
                   paired_n=differences.total(),
                   samples={tag: sample_summary(bins.values()) for tag, bins in samples.items()})
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
