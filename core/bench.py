"""Helpers shared by the Mode A and Mode B benchmarks."""
import json
import os
import socket
import statistics
import subprocess
import sys
import time

from core.auth import fetch_token
from core.keys import REPO_ROOT as REPO

VARIANT_MODE = {"none": "none", "oauth_per_session": "oauth", "oauth_cached": "oauth", "sacva": "sacva"}
FIELDS = ["profile", "variant", "slice", "calls", "run", "ok",
          "wall_ms", "cpu_ms", "auth_ms", "auth_requests", "session_ms", "error"]
AGENT_TIMEOUT_S = 600


def env_list(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


def wait_for_port(port: int, timeout_s: float = 20.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise RuntimeError(f"server did not open port {port}; see its output above")


class TokenCache:
    """Keeps one token per slice, refreshed outside the timed runs."""

    def __init__(self, identity: dict, base_url: str, refresh_margin_s: float = 15):
        self.identity, self.base_url, self.margin = identity, base_url, refresh_margin_s
        self.tokens: dict[str, tuple[str, float]] = {}

    def get(self, slice_name: str) -> tuple[str, float]:
        token, expires_at = self.tokens.get(slice_name, (None, 0.0))
        if token is None or expires_at - time.time() < self.margin:
            token, expires_at = fetch_token(self.base_url, self.identity["client_id"],
                                            self.identity["client_secret"], slice_name)
            self.tokens[slice_name] = (token, expires_at)
        return token, expires_at


def run_agent(base_url: str, mode: str, slice_name: str, calls: int,
              token: tuple[str, float] | None = None) -> dict:
    env = {**os.environ, "BASE_URL": base_url, "AUTH_MODE": mode,
           "SLICE": slice_name, "CALLS": str(calls)}
    env.pop("OAUTH_TOKEN", None)
    env.pop("OAUTH_TOKEN_EXP", None)
    if token:
        env["OAUTH_TOKEN"], env["OAUTH_TOKEN_EXP"] = token[0], str(token[1])
    try:
        out = subprocess.run([sys.executable, "-m", "core.agent"], cwd=REPO, env=env,
                             capture_output=True, text=True, timeout=AGENT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {AGENT_TIMEOUT_S}s"}
    for line in out.stdout.splitlines():
        if line.startswith("RESULT "):
            result = json.loads(line[7:])
            result.setdefault("ok", True)
            return result
    tail = (out.stderr.strip().splitlines() or ["no output"])[-1]
    return {"ok": False, "error": tail[:200]}


def summarize(label: str, rows: list[dict]) -> None:
    good = [r for r in rows if r["ok"]]
    if len(good) < 2:
        print(f"{label} | only {len(good)} successful runs")
        return
    wall = [r["wall_ms"] for r in good]
    auth = [r["auth_ms"] for r in good]
    print(f"{label} | wall {statistics.mean(wall):9.2f} ms (sd {statistics.stdev(wall):8.2f})"
          f" | auth {statistics.mean(auth):8.2f} ms | ok {len(good)}/{len(rows)}", flush=True)


