import csv
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from cryptography.hazmat.primitives import serialization

with open("agent_private.pem", "rb") as f:
    AGENT_PRIVKEY = serialization.load_pem_private_key(f.read(), password=None)

MODES = ["none", "oauth", "sacva"]
MCP_PAYLOAD = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()

def wait_for_port(port: int, timeout: float = 15.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise RuntimeError(f"Port {port} açılmadı")

def post_mcp(headers: dict) -> int:
    req = urllib.request.Request(
        "http://127.0.0.1:8000/mcp",
        data=MCP_PAYLOAD,
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code

def get_oauth_token() -> str:
    req = urllib.request.Request("http://127.0.0.1:8000/token", method="POST")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode())["access_token"]

def sacva_headers(ts: int, slc: str, sign_slc: str = None) -> dict:
    sig_target = slc if sign_slc is None else sign_slc
    sig = AGENT_PRIVKEY.sign(f"{ts}:{sig_target}".encode()).hex()
    return {"X-SACVA-TS": str(ts), "X-6G-Slice": slc, "X-SACVA-SIG": sig}

def main():
    rows = []
    print(f"{'Senaryo':18s} | {'Yöntem':6s} | {'HTTP':4s} | Sonuç")
    print("-" * 58)

    for mode in MODES:
        srv = subprocess.Popen(
            [sys.executable, "server_ed.py"],
            env={**os.environ, "AUTH_MODE": mode},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_for_port(8000)

        try:
            now = int(time.time())
            token = get_oauth_token() if mode == "oauth" else None

            scenarios = [
                ("missing_auth", {}),
                (
                    "tampered_slice",
                    {"Authorization": f"Bearer {token}", "X-6G-Slice": "urllc"}
                    if mode == "oauth"
                    else sacva_headers(now, slc="urllc", sign_slc="mmtc"),
                ),
                (
                    "stale_timestamp",
                    {"Authorization": f"Bearer {token}", "X-SACVA-TS": str(now - 60)}
                    if mode == "oauth"
                    else sacva_headers(now - 60, slc="urllc"),
                ),
                (
                    "valid_request",
                    {"Authorization": f"Bearer {token}"}
                    if mode == "oauth"
                    else sacva_headers(now, slc="urllc"),
                ),
            ]

            for name, hdrs in scenarios:
                t0 = time.perf_counter()
                code = post_mcp(hdrs)
                ms = (time.perf_counter() - t0) * 1000
                outcome = "BLOCKED" if code == 401 else "PASSED"
                print(f"{name:18s} | {mode:6s} | {code:4d} | {outcome} ({ms:.2f} ms)")
                rows.append({
                    "scenario": name,
                    "auth_mode": mode,
                    "http_status": code,
                    "outcome": outcome,
                    "elapsed_ms": round(ms, 2),
                })
        finally:
            srv.terminate()
            srv.wait(timeout=5)
            time.sleep(0.3)

    with open("security_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["scenario", "auth_mode", "http_status", "outcome", "elapsed_ms"])
        writer.writeheader()
        writer.writerows(rows)

    print("\nBitti! Sonuçlar local/security_results.csv dosyasına kaydedildi.")

if __name__ == "__main__":
    main()
