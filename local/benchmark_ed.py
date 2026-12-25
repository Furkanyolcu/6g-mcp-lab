import csv
import os
import re
import statistics
import subprocess
import sys
import time

PROFILES = ["ideal", "cell_edge", "congested", "ntn"]
AUTH_MODES = ["none", "oauth", "sacva"]
RUNS = 20  # yaklaşık 3-4 dakika sürer

def main():
    rows = []
    print(f"Ed25519 test başlıyor: {len(PROFILES)} profil x {len(AUTH_MODES)} yöntem x {RUNS} tekrar\n")

    for mode in AUTH_MODES:
        server = subprocess.Popen(
            [sys.executable, "server_ed.py"],
            env={**os.environ, "AUTH_MODE": mode},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(1.5)

        try:
            for profile in PROFILES:
                proxy = subprocess.Popen(
                    [sys.executable, "proxy.py"],
                    env={**os.environ, "PROFILE": profile, "TARGET_HOST": "127.0.0.1", "TARGET_PORT": "8000"},
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                time.sleep(0.6)

                walls, cpus = [], []
                try:
                    for run_i in range(1, RUNS + 1):
                        out = subprocess.check_output(
                            [sys.executable, "agent_ed.py"],
                            env={**os.environ, "AUTH_MODE": mode, "BASE_URL": "http://127.0.0.1:8666"},
                            text=True,
                        )
                        w = float(re.search(r"WALL=([\d.]+)", out).group(1))
                        c = float(re.search(r"CPU=([\d.]+)", out).group(1))
                        walls.append(w)
                        cpus.append(c)
                        rows.append({"profile": profile, "auth_mode": mode, "run": run_i, "wall_ms": w, "cpu_ms": c})
                finally:
                    proxy.terminate()
                    proxy.wait(timeout=5)
                    time.sleep(0.3)

                print(
                    f"{profile:10s} | {mode:6s} | "
                    f"Süre: {statistics.mean(walls):8.2f} ms (±{statistics.stdev(walls):6.2f}) | "
                    f"CPU: {statistics.mean(cpus):6.2f} ms"
                )
        finally:
            server.terminate()
            server.wait(timeout=5)
            time.sleep(0.5)

    with open("results_ed25519.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["profile", "auth_mode", "run", "wall_ms", "cpu_ms"])
        writer.writeheader()
        writer.writerows(rows)

    print("\nBitti! Tüm veriler results_ed25519.csv dosyasına kaydedildi.")

if __name__ == "__main__":
    main()
