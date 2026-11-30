#!/usr/bin/env python3
"""Compare RiichiEnv initial honor counts with a hypergeometric reference.

One newly seeded four-player game contributes the 13 starting tiles of player 1.
No actions are taken, and no match-strength or strategy claim is measured.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.metadata
import io
import json
import math
import platform
from pathlib import Path
import time

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from riichienv import RiichiEnv


TILE_COUNT = 136
HONOR_TILE_COUNT = 28
HAND_SIZE = 13
SEAT = 1
DEALER = 0
MODE = "4p-red-single"


def initial_hand(seed: int) -> list[int]:
    """Get a non-dealer's own hand, after reset and before any action."""
    env = RiichiEnv(game_mode=MODE, seed=seed)
    env.reset(oya=DEALER)
    assert env.oya == DEALER
    # reset returns observations only for active players. Obtain player 1's
    # observation explicitly; .hand is that player's own hand.
    hand = list(env.get_observation(SEAT).hand)
    assert len(hand) == HAND_SIZE
    assert len(set(hand)) == HAND_SIZE  # physical tile IDs, not tile types
    assert all(0 <= tile < TILE_COUNT for tile in hand)
    return hand


def theoretical_probabilities() -> np.ndarray:
    return np.array([
        math.comb(HONOR_TILE_COUNT, k)
        * math.comb(TILE_COUNT - HONOR_TILE_COUNT, HAND_SIZE - k)
        / math.comb(TILE_COUNT, HAND_SIZE)
        for k in range(HAND_SIZE + 1)
    ])


def wilson_interval(successes: int, n: int) -> tuple[float, float]:
    """An individual two-sided 95% Wilson interval, not simultaneous bands."""
    z = 1.959963984540054
    p = successes / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return center - half, center + half


def event_summary(counts: np.ndarray, theory: np.ndarray, ks: list[int]) -> dict:
    n = int(counts.sum())
    total = int(counts[ks].sum())
    lower, upper = wilson_interval(total, n)
    return {
        "successes": total,
        "n": n,
        "empirical_probability": total / n,
        "theoretical_probability": float(theory[ks].sum()),
        "wilson_95_lower": lower,
        "wilson_95_upper": upper,
    }


JAPANESE_FONT_CANDIDATES = (
    "Noto Sans CJK JP",
    "Hiragino Sans",
    "Hiragino Kaku Gothic ProN",
    "BIZ UDGothic",
    "YuGothic",
    "IPAexGothic",
)


def select_chart_font() -> tuple[str, bool]:
    available_fonts = {font.name for font in font_manager.fontManager.ttflist}
    for candidate in JAPANESE_FONT_CANDIDATES:
        if candidate in available_fonts:
            return candidate, True
    return "DejaVu Sans", False


def draw_chart(counts: np.ndarray, theory: np.ndarray, output: Path) -> str:
    n = int(counts.sum())
    font_name, japanese = select_chart_font()
    riichienv_version = importlib.metadata.version("riichienv")
    plt.rcParams.update({
        "font.family": font_name,
        "font.size": 11,
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "figure.facecolor": "#F7F9FC",
        "axes.facecolor": "#F7F9FC",
        "text.color": "#182A3A",
        "axes.labelcolor": "#182A3A",
        "xtick.color": "#4C6174",
        "ytick.color": "#4C6174",
    })
    empirical = counts / n
    # Display k = 0..7, then pool k >= 8. The CSV retains all k = 0..13.
    display_emp = np.r_[empirical[:8], empirical[8:].sum()]
    display_theory = np.r_[theory[:8], theory[8:].sum()]
    labels = [str(k) for k in range(8)] + ["8+"]
    fig, ax = plt.subplots(figsize=(12, 7.2), layout="constrained")
    fig.set_constrained_layout_pads(w_pad=0.3, h_pad=0.3)
    x = np.arange(9)
    ax.bar(x, display_emp * 100, color="#187D8D", width=0.58,
           label=f"RiichiEnv: {n:,} hands", zorder=2)
    ax.scatter(x, display_theory * 100, color="#E37D43", s=64,
               edgecolor="white", linewidth=1.2, zorder=4,
               label="Hypergeometric reference")
    for position, value in zip(x, display_emp):
        ax.text(position, value * 100 + 0.72, f"{value * 100:.2f}%",
                ha="center", va="bottom", fontsize=10, color="#182A3A")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 33)
    ax.set_yticks(np.arange(0, 31, 5), [f"{k}%" for k in range(0, 31, 5)])
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DCE4EA", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#CBD6DE")
    ax.tick_params(axis="both", length=0)
    if japanese:
        ax.set_title("配牌13枚に、字牌は何枚入る？", fontsize=24,
                     fontweight="bold", loc="left", pad=38)
        ax.text(0, 1.045, f"四人麻雀・子の初期配牌を{n:,}回生成。点は理論値、棒は実測値。",
                transform=ax.transAxes, fontsize=12, color="#4C6174")
        ax.set_xlabel("字牌の枚数（8+ は8枚以上）", labelpad=12)
        ax.set_ylabel("配牌全体に占める割合", labelpad=12)
        footer = f"RiichiEnv {riichienv_version} / 1 seed = 1 hand / player 1 / dealer 0 / no actions"
    else:
        ax.set_title("How many honors are in 13 starting tiles?", fontsize=22,
                     fontweight="bold", loc="left", pad=38)
        ax.text(0, 1.045, f"{n:,} non-dealer hands. Dots: theory. Bars: simulation.",
                transform=ax.transAxes, fontsize=12, color="#4C6174")
        ax.set_xlabel("Number of honor tiles (8+ = eight or more)", labelpad=12)
        ax.set_ylabel("Share of initial hands", labelpad=12)
        footer = f"RiichiEnv {riichienv_version} / 1 seed = 1 hand / player 1 / dealer 0 / no actions"
    ax.legend(frameon=False, loc="upper right", fontsize=11)
    fig.supxlabel(footer, fontsize=9, color="#637789")
    fig.savefig(output / "honor_distribution.png", dpi=180)
    fig.savefig(output / "honor_distribution.svg")
    plt.close(fig)
    return font_name


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=100_000)
    parser.add_argument("--seed-start", type=int, default=20_261_130)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.n < 2 or args.seed_start < 0:
        parser.error("n must be >= 2; seed-start must be >= 0")
    args.output.mkdir(parents=True, exist_ok=True)

    # Check a deterministic prefix without selecting favorable seeds/results.
    replay_n = min(args.n, 1000)
    first = [initial_hand(args.seed_start + i) for i in range(replay_n)]
    repeated = [initial_hand(args.seed_start + i) for i in range(replay_n)]
    assert first == repeated

    counts = np.zeros(HAND_SIZE + 1, dtype=np.int64)
    data_path = args.output / "initial_hands.csv.gz"
    start = time.perf_counter()
    # mtime=0 gives a reproducible compressed output across reruns.
    with data_path.open("wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="utf-8", newline="") as text:
                writer = csv.writer(text, lineterminator="\n")
                writer.writerow(["sample_id", "seed", "player_id", "honor_count"]
                                + [f"tile_{i + 1:02d}" for i in range(HAND_SIZE)])
                for sample_id in range(args.n):
                    seed = args.seed_start + sample_id
                    hand = initial_hand(seed)
                    if sample_id < replay_n:
                        assert hand == first[sample_id]
                    honor_count = sum(tile >= 108 for tile in hand)
                    counts[honor_count] += 1
                    writer.writerow([sample_id, seed, SEAT, honor_count] + hand)
    elapsed = time.perf_counter() - start

    theory = theoretical_probabilities()
    k = np.arange(HAND_SIZE + 1)
    p = HONOR_TILE_COUNT / TILE_COUNT
    mean_theory = HAND_SIZE * p
    variance_theory = HAND_SIZE * p * (1 - p) * (TILE_COUNT - HAND_SIZE) / (TILE_COUNT - 1)
    assert abs(theory.sum() - 1) < 1e-12
    assert abs(float(k @ theory) - mean_theory) < 1e-12
    assert abs(float(((k - mean_theory) ** 2) @ theory) - variance_theory) < 1e-12
    assert int(counts.sum()) == args.n
    empirical = counts / args.n
    mean_empirical = float(int(k @ counts)) / args.n
    sample_variance = float(((k - mean_empirical) ** 2) @ counts / (args.n - 1))
    se = math.sqrt(sample_variance / args.n)
    with (args.output / "honor_distribution.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["honor_count", "observations", "empirical_probability",
                         "theoretical_probability", "difference_percentage_points"])
        for value in range(HAND_SIZE + 1):
            writer.writerow([value, int(counts[value]), float(empirical[value]),
                             float(theory[value]), float((empirical[value] - theory[value]) * 100)])

    summary = {
        "experiment": "00_initial_honor_count",
        "generator": "RiichiEnv",
        "riichienv_version": importlib.metadata.version("riichienv"),
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "matplotlib_version": matplotlib.__version__,
        "platform": platform.platform(),
        "sample_size": args.n,
        "seed_start_inclusive": args.seed_start,
        "seed_end_inclusive": args.seed_start + args.n - 1,
        "sampling_unit": "one fresh seeded four-player game, player 1 initial 13 tiles",
        "game_mode": MODE,
        "dealer": DEALER,
        "player_id": SEAT,
        "actions_taken": 0,
        "n_total_tiles": TILE_COUNT,
        "n_honor_tiles": HONOR_TILE_COUNT,
        "n_hand_tiles": HAND_SIZE,
        "physical_honor_tile_ids": [108, 135],
        "mean_theory": mean_theory,
        "mean_empirical": mean_empirical,
        "variance_theory": variance_theory,
        "variance_empirical_unbiased": sample_variance,
        "mean_standard_error": se,
        "mean_normal_95_interval": [mean_empirical - 1.959963984540054 * se,
                                    mean_empirical + 1.959963984540054 * se],
        "events": {
            "no_honors": event_summary(counts, theory, [0]),
            "two_or_three_honors": event_summary(counts, theory, [2, 3]),
            "at_least_five_honors": event_summary(counts, theory, list(range(5, 14))),
            "at_least_six_honors": event_summary(counts, theory, list(range(6, 14))),
        },
        "maximum_absolute_probability_difference": float(np.max(np.abs(empirical - theory))),
        "total_variation_distance": float(np.abs(empirical - theory).sum() / 2),
        "generation_and_csv_seconds_this_environment": elapsed,
        "reproducibility_prefix_hands_checked": replay_n,
        "raw_data_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
        "checks": {
            "all_hands_have_13_distinct_physical_tiles": True,
            "all_tile_ids_in_0_to_135": True,
            "same_seed_repeats_same_hand_in_prefix": True,
            "theory_probability_mean_variance_consistent": True,
            "counts_sum_to_sample_size": True,
        },
        "limits": [
            "Only initial deal generation is measured; no complete games were simulated.",
            "One seat per fresh seed avoids treating dependent hands in one deal as independent.",
            "Distinct pseudorandom seeds are treated as independent simulation trials.",
            "Honor count alone does not measure hand quality, strategic value, or player strength.",
            "Theoretical agreement for this statistic is not a validation of every rule or the RNG.",
            "Wilson intervals are individual 95% intervals, not simultaneous intervals.",
        ],
    }
    chart_font = draw_chart(counts, theory, args.output)
    summary["chart_font"] = chart_font
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
