import csv, os, re, statistics, subprocess, sys

MAC_IP = os.environ["MAC_IP"]
RUNS = int(os.getenv("RUNS", "20"))
SLICES = ["urllc", "embb", "mmtc"]
MODES = ["none", "oauth", "sacva"]
PROFILES = ["ideal", "cell_edge", "congested", "ntn"]

rows = []
port = 9000
print(f"Pi 4 tam benchmark başlıyor: {len(MODES)} yöntem x {len(PROFILES)} profil x {len(SLICES)} dilim x {RUNS} tekrar\n")

for mode in MODES:
    for profile in PROFILES:
        base_url = f"http://{MAC_IP}:{port}"
        port += 1
        for slc in SLICES:
            walls, cpus = [], []
            for i in range(1, RUNS + 1):
                out = subprocess.check_output(
                    [sys.executable, "agent_ed.py"],
                    env={**os.environ, "BASE_URL": base_url, "AUTH_MODE": mode, "SLICE": slc},
                    text=True,
                )
                w = float(re.search(r"WALL=([\d.]+)", out).group(1))
                c = float(re.search(r"CPU=([\d.]+)", out).group(1))
                walls.append(w)
                cpus.append(c)
                rows.append({"profile": profile, "slice": slc, "auth_mode": mode, "run": i, "wall_ms": w, "cpu_ms": c})
            print(f"{profile:10s} | {slc:5s} | {mode:6s} | Süre: {statistics.mean(walls):8.2f} ms (±{statistics.stdev(walls):6.2f}) | CPU: {statistics.mean(cpus):6.2f} ms")

with open("results_pi4.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["profile", "slice", "auth_mode", "run", "wall_ms", "cpu_ms"])
    writer.writeheader()
    writer.writerows(rows)

print("\nBitti! Tüm makale verileri results_pi4.csv dosyasına kaydedildi.")
