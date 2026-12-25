# 6G-MCP Authentication Benchmark

[English](#english) | [Türkçe](#türkçe)

---

## English

Reproducible testbed comparing **3 authentication schemes** (`none`, `oauth`, and `sacva` using **Ed25519** signatures with **6G network-slice binding**) for **MCP (Model Context Protocol)** AI agents across **4 emulated 6G network profiles** (`ideal`, `cell_edge`, `congested`, `ntn`) and **3 network slices** (`urllc`, `embb`, `mmtc`), including security validation tests against missing credentials, tampered slice headers, and stale timestamps.

### Repository Structure
```text
6g-mcp-lab/
├── README.md
├── .gitignore
├── Dockerfile
├── docker-compose.yaml
├── keygen.py                 # Generates Ed25519 key pair
├── local/                    # Single-machine benchmark (no Raspberry Pi required)
│   ├── server_ed.py
│   ├── agent_ed.py
│   ├── proxy.py
│   ├── benchmark_ed.py
│   └── security_tests.py     # Security validation suite (missing auth, tampering, stale TS)
├── pi/                       # Two-device benchmark (Host + Raspberry Pi 4)
│   ├── mac_all_in_one.py     # Hosts all 3 auth servers & 12 profile proxies (9000–9011)
│   ├── agent_ed.py
│   ├── benchmark_pi.py
│   └── requirements-pi.txt
└── results/
    ├── results_ed25519.csv   # Single-machine Docker results (240 runs, n=20)
    ├── results_pi4.csv       # Real Raspberry Pi 4 + Ethernet results (720 runs, n=20)
    └── security_results.csv  # Security validation results (12 test cases)
```

### Prerequisites
- **Host machine:** Docker & Docker Compose
- **Edge client (for Mode B):** Raspberry Pi 4/5 (min. 4 GB RAM, Raspberry Pi OS 64-bit, Ethernet recommended)

### 1. Generate Ed25519 Key Pair (One-Time Setup)
Keys are excluded via `.gitignore`. Generate a fresh pair and place them in the folders below:
```bash
docker compose build
docker compose run --rm testbed-pi python /app/keygen.py
cp agent_private.pem agent_public.pem local/
cp agent_public.pem pi/
```
Keep `agent_private.pem` strictly on the client side (never on the server).

### 2A. Single-Machine Benchmark (No Raspberry Pi Needed)
Runs all 4 profiles × 3 auth schemes × 20 repeats (240 runs) inside a resource-constrained container (`1 CPU / 1 GB RAM`):
```bash
docker compose --profile local run --rm benchmark-local
```
Outputs `local/results_ed25519.csv`.

### 2B. Two-Device Benchmark (Host + Raspberry Pi 4)

**On the host machine:**
```bash
docker compose up testbed-pi
```
This exposes ports `9000–9011` (`none`, `oauth`, `sacva` × `ideal`, `cell_edge`, `congested`, `ntn`).

**On the Raspberry Pi:**
Copy `pi/agent_ed.py`, `pi/benchmark_pi.py`, `pi/requirements-pi.txt`, and `agent_private.pem` into `~/6g-mcp-agent/`, then run:
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv iperf3
cd ~/6g-mcp-agent
python3 -m venv mcp-agent-env && source mcp-agent-env/bin/activate
pip install -r requirements-pi.txt
MAC_IP=<HOST_IP> RUNS=20 python benchmark_pi.py
```
Outputs `~/6g-mcp-agent/results_pi4.csv` (720 runs). Copy it back with `scp`:
```bash
scp <PI_USER>@<PI_IP>:~/6g-mcp-agent/results_pi4.csv ./results/
```

### 3. Security Validation Tests
Validates authentication enforcement against missing credentials, tampered 6G network-slice headers, and stale timestamps (60 s old) without modifying server code:
```bash
docker compose --profile local run --rm benchmark-local python security_tests.py
```
Outputs `local/security_results.csv` (move to `results/` to match the repository layout).

| Scenario | `none` | `oauth` | `sacva` (Ed25519 + slice) |
| :--- | :---: | :---: | :---: |
| `missing_auth` | Passed | Blocked (`401`, `0.74 ms`) | **Blocked (`401`, `1.66 ms`)** |
| `tampered_slice` (`mmtc` → `urllc`) | Passed | Passed | **Blocked (`401`, `1.32 ms`)** |
| `stale_timestamp` (60 s old) | Passed | Passed | **Blocked (`401`, `0.74 ms`)** |
| `valid_request` (control) | Passed | Passed | **Passed** |

### Reference Performance Results (Raspberry Pi 4 4 GB, Ethernet `0.86 ms` avg RTT, `n=20` × 3 slices)

| 6G Profile | `none` (Wall / CPU) | `oauth` (Wall / CPU) | `sacva` (Wall / CPU) | `sacva` vs. `oauth` |
| :--- | :--- | :--- | :--- | :--- |
| `ideal` (1 ms) | 333.68 / 278.07 ms | 377.16 / 317.08 ms | **328.49 / 278.82 ms** | -12.9% time / -12.1% CPU |
| `cell_edge` (40 ms) | 676.39 / 278.20 ms | 836.14 / 317.16 ms | **678.49 / 278.83 ms** | -18.9% time / -12.1% CPU |
| `congested` (120 ms) | 1370.13 / 278.26 ms | 1692.65 / 317.50 ms | **1328.79 / 279.07 ms** | -21.5% time / -12.1% CPU |
| `ntn` (300 ms) | 2839.03 / 279.10 ms | 3551.09 / 320.20 ms | **2839.33 / 279.41 ms** | -20.0% time / -12.7% CPU |

*Note: Network profiles are emulated via an application/TCP delay proxy for cross-platform reproducibility. For kernel-level packet loss on Linux hosts, `tc/netem` can be substituted in place of the proxy.*

---

## Türkçe

Bu depo, **MCP (Model Context Protocol)** kullanan AI ajanların **4 farklı 6G ağ profili** (`ideal`, `cell_edge`, `congested`, `ntn`) ve **3 ağ dilimi** (`urllc`, `embb`, `mmtc`) altında **3 kimlik doğrulama yöntemini** (`none`, `oauth` ve **Ed25519 + dilim bağlı `sacva`**) karşılaştırmak için hazırlanmış tekrar üretilebilir bir test ortamıdır. Performans ölçümlerinin yanı sıra eksik kimlik, kurcalanmış dilim başlığı ve süresi dolmuş zaman damgası doğrulama testlerini içerir.

### Klasör Yapısı
```text
6g-mcp-lab/
├── README.md
├── .gitignore
├── Dockerfile
├── docker-compose.yaml
├── keygen.py                 # Ed25519 anahtar çiftini üretir
├── local/                    # Tek bilgisayar testi (Raspberry Pi gerekmez)
│   ├── server_ed.py
│   ├── agent_ed.py
│   ├── proxy.py
│   ├── benchmark_ed.py
│   └── security_tests.py     # Güvenlik doğrulama testleri
├── pi/                       # İki cihazlı test (Ana Makine + Raspberry Pi 4)
│   ├── mac_all_in_one.py     # 3 auth sunucusunu ve 12 proxy portunu (9000–9011) açar
│   ├── agent_ed.py
│   ├── benchmark_pi.py
│   └── requirements-pi.txt
└── results/
    ├── results_ed25519.csv   # Tek bilgisayar Docker sonuçları (240 ölçüm, n=20)
    ├── results_pi4.csv       # Gerçek Raspberry Pi 4 + Ethernet sonuçları (720 ölçüm, n=20)
    └── security_results.csv  # Güvenlik doğrulama sonuçları (12 test)
```

### Ön Gereksinimler
- **Ana makine:** Docker ve Docker Compose
- **İstemci (Mod B için):** Raspberry Pi 4/5 (min. 4 GB RAM, Raspberry Pi OS 64-bit, tercihen Ethernet)

### 1. Ed25519 Anahtar Çiftini Üret (İlk Kurulumda 1 Kez)
Anahtarlar `.gitignore` ile hariç tutulur. İlk çalıştırmada yeni bir çift üretip ilgili klasörlere kopyalayın:
```bash
docker compose build
docker compose run --rm testbed-pi python /app/keygen.py
cp agent_private.pem agent_public.pem local/
cp agent_public.pem pi/
```
`agent_private.pem` sadece istemci (ajan) tarafında tutulmalıdır; sunucuya gönderilmez.

### 2A. Tek Bilgisayarda Test (Raspberry Pi Yoksa)
`1 CPU / 1 GB RAM` kısıtlı tek konteynerde 4 profil × 3 yöntem × 20 tekrar (240 ölçüm) çalıştırır:
```bash
docker compose --profile local run --rm benchmark-local
```
Sonuçlar `local/results_ed25519.csv` dosyasına kaydedilir.

### 2B. İki Cihazlı Test (Ana Makine + Raspberry Pi 4)

**Ana makinede:**
```bash
docker compose up testbed-pi
```
Bu komut `9000–9011` portlarını açar (`none`, `oauth`, `sacva` × `ideal`, `cell_edge`, `congested`, `ntn`).

**Raspberry Pi'de:**
`pi/agent_ed.py`, `pi/benchmark_pi.py`, `pi/requirements-pi.txt` ve `agent_private.pem` dosyalarını `~/6g-mcp-agent/` klasörüne kopyalayın, ardından çalıştırın:
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv iperf3
cd ~/6g-mcp-agent
python3 -m venv mcp-agent-env && source mcp-agent-env/bin/activate
pip install -r requirements-pi.txt
MAC_IP=<ANA_MAKINE_IP> RUNS=20 python benchmark_pi.py
```
Sonuçlar `~/6g-mcp-agent/results_pi4.csv` dosyasına kaydedilir (720 ölçüm). Ana makineye çekmek için:
```bash
scp <PI_USER>@<PI_IP>:~/6g-mcp-agent/results_pi4.csv ./results/
```

### 3. Güvenlik Doğrulama Testleri
Sunucu kodunu değiştirmeden eksik kimlik, kurcalanmış 6G ağ dilimi başlığı ve süresi dolmuş zaman damgası (60 sn) senaryolarını test eder:
```bash
docker compose --profile local run --rm benchmark-local python security_tests.py
```
Sonuçlar `local/security_results.csv` dosyasına kaydedilir.

| Senaryo | `none` | `oauth` | `sacva` (Ed25519 + dilim) |
| :--- | :---: | :---: | :---: |
| `missing_auth` | Geçti | Engellendi (`401`, `0.74 ms`) | **Engellendi (`401`, `1.66 ms`)** |
| `tampered_slice` (`mmtc` → `urllc`) | Geçti | Geçti | **Engellendi (`401`, `1.32 ms`)** |
| `stale_timestamp` (60 sn eski) | Geçti | Geçti | **Engellendi (`401`, `0.74 ms`)** |
| `valid_request` (kontrol) | Geçti | Geçti | **Geçti** |

### Referans Performans Bulguları (Raspberry Pi 4 4 GB, Ethernet `0.86 ms` ort. RTT, `n=20` × 3 dilim)

| 6G Profili | `none` (Süre / CPU) | `oauth` (Süre / CPU) | `sacva` (Süre / CPU) | `sacva` vs. `oauth` |
| :--- | :--- | :--- | :--- | :--- |
| `ideal` (1 ms) | 333.68 / 278.07 ms | 377.16 / 317.08 ms | **328.49 / 278.82 ms** | -%12,9 süre / -%12,1 CPU |
| `cell_edge` (40 ms) | 676.39 / 278.20 ms | 836.14 / 317.16 ms | **678.49 / 278.83 ms** | -%18,9 süre / -%12,1 CPU |
| `congested` (120 ms) | 1370.13 / 278.26 ms | 1692.65 / 317.50 ms | **1328.79 / 279.07 ms** | -%21,5 süre / -%12,1 CPU |
| `ntn` (300 ms) | 2839.03 / 279.10 ms | 3551.09 / 320.20 ms | **2839.33 / 279.41 ms** | -%20,0 süre / -%12,7 CPU |

*Not: Ağ profilleri platform bağımsız çalışabilmesi için TCP/uygulama katmanı gecikme köprüsü ile simüle edilmiştir. Linux üzerinde çekirdek düzeyi paket kaybı testleri için köprü yerine `tc/netem` kullanılabilir.*
