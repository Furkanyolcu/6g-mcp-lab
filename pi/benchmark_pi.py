"""Mode B, Raspberry Pi side: runs the agent against the host's ports.

Run from the repository root on the Pi:
    MAC_IP=<host ip> python pi/benchmark_pi.py

Environment (all optional except MAC_IP):
  PROFILES  must match the host, default: ideal,cell_edge,congested,ntn_leo,ntn_geo
  VARIANTS  default: none,oauth_per_session,oauth_cached,sacva
  CALLS     default: 2,20
  RUNS      default: 20
  SLICES    default: urllc. In this testbed the slice does not change the
            network conditions, so extra slices only add repetitions.
  OUT       default: results/pi_results.csv
"""
import csv
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core import profiles  # noqa: E402
from core.keys import load_agent_identity  # noqa: E402
from core.bench import FIELDS, VARIANT_MODE, TokenCache, env_list, run_agent, summarize  # noqa: E402


def main() -> None:
    mac_ip = os.environ["MAC_IP"]
    profile_names = profiles.from_env()
    pmap = profiles.port_map(profile_names, int(os.getenv("BASE_PORT", "9000")))
    port_of = {pair: port for port, pair in pmap.items()}
    variants = env_list("VARIANTS", ",".join(VARIANT_MODE))
    calls_list = [int(c) for c in env_list("CALLS", "2,20")]
    runs = int(os.getenv("RUNS", "20"))
    slices = env_list("SLICES", "urllc")
    out_path = Path(os.getenv("OUT", REPO / "results" / "pi_results.csv"))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    identity = load_agent_identity() if any(VARIANT_MODE[v] != "none" for v in variants) else None
    total = len(profile_names) * len(variants) * len(slices) * len(calls_list) * runs
    print(f"Mode B benchmark: {len(profile_names)} profiles x {len(variants)} variants x "
          f"{len(slices)} slices x calls {calls_list} x {runs} runs = {total} sessions\n")

    with out_path.open("w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=FIELDS).writeheader()

    for prof in profile_names:
        for variant in variants:
            mode = VARIANT_MODE[variant]
            base_url = f"http://{mac_ip}:{port_of[(mode, prof)]}"
            cache = TokenCache(identity, base_url) if variant == "oauth_cached" else None
            for slice_name in slices:
                for calls in calls_list:
                    rows = []
                    for run in range(1, runs + 1):
                        token = cache.get(slice_name) if cache else None
                        result = run_agent(base_url, mode, slice_name, calls, token)
                        rows.append({"profile": prof, "variant": variant, "slice": slice_name,
                                     "calls": calls, "run": run, **result})
                    with out_path.open("a", newline="", encoding="utf-8") as f:
                        csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore").writerows(rows)
                    summarize(f"{prof:9s} | {variant:17s} | {slice_name:5s} | calls {calls:3d}", rows)

    print(f"\nDone. Raw results: {out_path}")


if __name__ == "__main__":
    main()
