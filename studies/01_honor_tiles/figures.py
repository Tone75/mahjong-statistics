"""Draw the article figures from the exact distributions."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DEFAULT_RESULTS = Path(__file__).resolve().parent / "results"


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def save_figure(fig, results: Path, name: str) -> None:
    fig.tight_layout()
    fig.savefig(results / f"{name}.png", dpi=150)
    with matplotlib.rc_context({"svg.fonttype": "none", "svg.hashsalt": name}):
        fig.savefig(results / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)


def plot_honor_count(results: Path) -> None:
    rows = read_rows(results / "by_honor_count.csv")
    counts = [int(row["honors"]) for row in rows]
    minimum = [float(row["mean"]) for row in rows]
    standard = [float(row["mean_normal"]) for row in rows]
    standard_or_seven = [float(row["mean_normal_or_seven"]) for row in rows]
    probabilities = [100 * float(row["p_honors"]) for row in rows]

    with plt.style.context("default"):
        fig, (means, frequency) = plt.subplots(
            2, 1, sharex=True, figsize=(8, 5.6), height_ratios=(2, 1)
        )
        means.plot(counts, minimum, "o-", label="Minimum of three forms")
        means.plot(counts, standard, "s--", label="Standard form only")
        means.plot(counts, standard_or_seven, ":", label="Standard form or seven pairs")
        means.set_ylabel("Mean shanten")
        means.legend()

        frequency.bar(counts, probabilities)
        frequency.set_xticks(counts)
        frequency.set_xlabel("Number of honor tiles")
        frequency.set_ylabel("Probability (%)")
        save_figure(fig, results, "honor_count")


def plot_paired_comparison(results: Path) -> None:
    rows = read_rows(results / "paired_difference.csv")
    # A is five singles and B is triplet plus two singles. Positive S(A) − S(B) favors B.
    shanten_differences = [int(row["delta_loose_minus_triplet"]) for row in rows]
    probabilities = [100 * float(row["probability"]) for row in rows]

    with plt.style.context("default"):
        fig, ax = plt.subplots(figsize=(8, 4.2))
        ax.barh(shanten_differences, probabilities)
        ax.set_yticks(shanten_differences)
        ax.set_xlabel("Proportion (%)")
        ax.set_ylabel("Shanten difference S(A) − S(B)")
        save_figure(fig, results, "paired_comparison")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args()
    plot_honor_count(args.results)
    plot_paired_comparison(args.results)


if __name__ == "__main__":
    main()
