"""Rebuild both calculations and the figures in a temporary directory."""
import argparse
import csv
import gzip
import hashlib
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPLAY = ROOT / "data" / "initial_hands.csv.gz"
REPLAY_SHA256 = "8f2601620c77127dd814581376f13ce5afef698e8483988c39d5b6b2b06fa43f"
FIRST_SEED = 20261130
REPLAY_SIZE = 100_000


def verify_replay():
    digest = hashlib.sha256(REPLAY.read_bytes()).hexdigest()
    if digest != REPLAY_SHA256:
        raise ValueError(f"Unexpected SHA-256 for {REPLAY.name}: {digest}")

    expected = Counter()
    with (ROOT / "results" / "replay_by_count.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            expected[int(row["honor_count"])] = int(row["n"])

    actual = Counter()
    with gzip.open(REPLAY, "rt", encoding="utf-8", newline="") as file:
        for index, row in enumerate(csv.DictReader(file)):
            tiles = [int(row[f"tile_{position:02d}"]) for position in range(1, 14)]
            honors = sum(tile >= 108 for tile in tiles)
            if (
                int(row["sample_id"]) != index
                or int(row["seed"]) != FIRST_SEED + index
                or int(row["player_id"]) != 1
                or len(set(tiles)) != 13
                or not all(0 <= tile < 136 for tile in tiles)
                or int(row["honor_count"]) != honors
            ):
                raise ValueError(f"Invalid replay row {index}")
            actual[honors] += 1
    if actual.total() != REPLAY_SIZE or actual != expected:
        raise ValueError("Unexpected replay size or honor count distribution")
    print(f"Replay input: {REPLAY_SIZE:,} rows checked; gzip SHA-256 matches.", flush=True)


def rebuild(work, cxx):
    results = work / "results"
    results.mkdir()
    for name in ("exact", "simulate"):
        subprocess.run(
            [cxx, "-O3", "-std=c++17", ROOT / f"{name}.cpp", "-o", work / name],
            check=True,
        )

    for args, filename in [
        ([], "exact_distribution.csv"),
        (["families"], "form_distributions.csv"),
        (["paired"], "paired_h5.csv"),
    ]:
        with (results / filename).open("wb") as file:
            subprocess.run([work / "exact", *args], stdout=file, check=True)

    subprocess.run([work / "simulate", "1000000", "20261206", results], check=True)
    with gzip.open(REPLAY, "rb") as compressed, tempfile.TemporaryFile() as rows:
        shutil.copyfileobj(compressed, rows)
        rows.seek(0)
        subprocess.run([work / "simulate", "--replay", results], stdin=rows, check=True)
    subprocess.run([work / "simulate", "--exact-five", results], check=True)

    # Keep the checked-in reference files untouched.
    analysis = shutil.copyfile(ROOT / "analyze.py", work / "analyze.py")
    subprocess.run([sys.executable, analysis], check=True)
    subprocess.run([sys.executable, ROOT / "figures.py", "--results", results], check=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="c++", help="C++17 compiler executable")
    parser.add_argument(
        "--verify-figure-bytes",
        action="store_true",
        help="also require byte equality for PNG/SVG on the reference rendering environment",
    )
    args = parser.parse_args()
    verify_replay()

    with tempfile.TemporaryDirectory(prefix="honor-tiles-") as work:
        rebuilt = rebuild(Path(work), args.cxx)
        for path in sorted(rebuilt.iterdir()):
            reference = ROOT / "results" / path.name
            if (
                path.suffix in {".csv", ".json"} or args.verify_figure_bytes
            ) and path.read_bytes() != reference.read_bytes():
                raise ValueError(f"Reproduction differs from reference: {path.name}")

        existing = {path.name for path in (ROOT / "results").iterdir() if path.is_file()}
        generated = {path.name for path in rebuilt.iterdir()}
        if existing != generated:
            raise ValueError(f"Generated file set differs: {sorted(existing ^ generated)}")
        print("Reproduction passed: 13 CSVs and summary.json match byte for byte.")
        if args.verify_figure_bytes:
            print("Both PNGs and both SVGs match byte for byte.")
        else:
            print("Both PNGs and both SVGs regenerated.")


if __name__ == "__main__":
    main()
