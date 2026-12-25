"""Mode A: single-machine benchmark.

Agent and server run in one container and talk over the loopback link,
which tc/netem shapes with the selected 6G profile (needs NET_ADMIN).

Variants:
  none               no authentication
  oauth_per_session  the agent requests a new token inside every timed run
                     (measures token acquisition, the cold-start case)
  oauth_cached       the token is fetched once outside the timed run and
                     reused until it is about to expire (normal OAuth use)
  sacva              every request signed (Ed25519)

Environment (all optional):
  PROFILES  comma list, default: ideal,cell_edge,congested,ntn_leo,ntn_geo
  VARIANTS  comma list, default: all four
  CALLS     tool calls per session, comma list, default: 2,20
  RUNS      repetitions per cell, default: 20
  SLICE     default: urllc
  OUT       default: results/local_docker.csv
  NETEM     set to 0 to skip tc/netem (no shaping, for debugging only)
"""
import csv
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core import netem, profiles  # noqa: E402
from core.bench import (FIELDS, VARIANT_MODE, TokenCache, env_list,  # noqa: E402
                        run_agent, summarize, wait_for_port)
from core.keys import load_agent_identity  # noqa: E402

PORT = 8000
BASE_URL = f"http://127.0.0.1:{PORT}"


def main() -> None:
    profile_names = profiles.from_env()
    variants = env_list("VARIANTS", ",".join(VARIANT_MODE))
    for v in variants:
        if v not in VARIANT_MODE:
            raise SystemExit(f"unknown variant {v!r}; choose from {', '.join(VARIANT_MODE)}")
    calls_list = [int(c) for c in env_list("CALLS", "2,20")]
    runs = int(os.getenv("RUNS", "20"))
    slice_name = os.getenv("SLICE", "urllc")
    use_netem = os.getenv("NETEM", "1") != "0"
    out_path = Path(os.getenv("OUT", REPO / "results" / "local_docker.csv"))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    identity = load_agent_identity() if any(VARIANT_MODE[v] != "none" for v in variants) else None
    modes = [m for m in profiles.AUTH_MODES if any(VARIANT_MODE[v] == m for v in variants)]
    total = len(profile_names) * len(variants) * len(calls_list) * runs
    print(f"Mode A benchmark: {len(profile_names)} profiles x {len(variants)} variants x "
          f"calls {calls_list} x {runs} runs = {total} sessions | netem={'on' if use_netem else 'OFF'}\n")

    with out_path.open("w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=FIELDS).writeheader()

    for mode in modes:
        server = subprocess.Popen([sys.executable, "-m", "core.server"], cwd=REPO,
                                  env={**os.environ, "AUTH_MODE": mode, "HOST": "127.0.0.1",
                                       "PORT": str(PORT)})
        try:
            wait_for_port(PORT)
            for prof in profile_names:
                if use_netem:
                    netem.shape_loopback(PORT, prof)
                try:
                    for variant in [v for v in variants if VARIANT_MODE[v] == mode]:
                        cache = TokenCache(identity, BASE_URL) if variant == "oauth_cached" else None
                        for calls in calls_list:
                            rows = []
                            for run in range(1, runs + 1):
                                token = cache.get(slice_name) if cache else None
                                result = run_agent(BASE_URL, mode, slice_name, calls, token)
                                rows.append({"profile": prof, "variant": variant, "slice": slice_name,
                                             "calls": calls, "run": run, **result})
                            with out_path.open("a", newline="", encoding="utf-8") as f:
                                writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
                                writer.writerows(rows)
                            summarize(f"{prof:9s} | {variant:17s} | calls {calls:3d}", rows)
                finally:
                    if use_netem:
                        netem.clear("lo")
        finally:
            server.terminate()
            server.wait(timeout=10)

    print(f"\nDone. Raw results: {out_path}")
    print(f"Summary with 95% CIs: python analysis/summarize.py {out_path.relative_to(REPO) if out_path.is_relative_to(REPO) else out_path}")


if __name__ == "__main__":
    main()
