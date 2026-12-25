"""Summarize a benchmark CSV with bootstrap 95% confidence intervals.

    python analysis/summarize.py results/local_docker.csv [--metric wall_ms] [--ref none]

For every (profile, slice, calls) group it prints each variant's mean with
a 95% CI, and the difference to the reference variant with a 95% CI. A
difference whose CI contains 0 is not distinguishable from noise at this
sample size. Uses only the standard library.
"""
import argparse
import csv
import random
import statistics
from collections import defaultdict

RESAMPLES = 5000


def bootstrap_ci(values, rng):
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(RESAMPLES))
    return means[int(0.025 * RESAMPLES)], means[int(0.975 * RESAMPLES) - 1]


def bootstrap_diff_ci(a, b, rng):
    diffs = sorted(statistics.fmean(rng.choices(a, k=len(a))) - statistics.fmean(rng.choices(b, k=len(b)))
                   for _ in range(RESAMPLES))
    return diffs[int(0.025 * RESAMPLES)], diffs[int(0.975 * RESAMPLES) - 1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv")
    parser.add_argument("--metric", default="wall_ms")
    parser.add_argument("--ref", default="none", help="reference variant for differences")
    args = parser.parse_args()

    groups = defaultdict(lambda: defaultdict(list))
    failed = defaultdict(int)
    order = []
    with open(args.csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["profile"], row.get("slice", ""), int(row["calls"]))
            if key not in groups:
                order.append(key)
            if row.get("ok", "True") != "True":
                failed[(key, row["variant"])] += 1
                continue
            groups[key][row["variant"]].append(float(row[args.metric]))

    rng = random.Random(0)
    print(f"| profile | slice | calls | variant | n | {args.metric} mean [95% CI] | diff vs {args.ref} [95% CI] |")
    print("|---|---|---|---|---|---|---|")
    for key in order:
        profile, slice_name, calls = key
        ref = groups[key].get(args.ref)
        for variant, values in groups[key].items():
            lo, hi = bootstrap_ci(values, rng)
            cell = f"{statistics.fmean(values):.1f} [{lo:.1f}, {hi:.1f}]"
            if ref and variant != args.ref:
                dlo, dhi = bootstrap_diff_ci(values, ref, rng)
                diff = f"{statistics.fmean(values) - statistics.fmean(ref):+.1f} [{dlo:+.1f}, {dhi:+.1f}]"
                if dlo <= 0 <= dhi:
                    diff += " (n.s.)"
            else:
                diff = "-"
            n = f"{len(values)}" + (f" ({failed[(key, variant)]} failed)" if failed[(key, variant)] else "")
            print(f"| {profile} | {slice_name} | {calls} | {variant} | {n} | {cell} | {diff} |")


if __name__ == "__main__":
    main()
