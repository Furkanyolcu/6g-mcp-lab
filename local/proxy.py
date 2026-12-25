import asyncio
import os
import random

PROFILES = {
    "ideal":     {"latency_ms": 1,   "jitter_ms": 0.5},
    "cell_edge": {"latency_ms": 40,  "jitter_ms": 15},
    "ntn":       {"latency_ms": 300, "jitter_ms": 30},
    "congested": {"latency_ms": 120, "jitter_ms": 50},
}

PROFILE_NAME = os.getenv("PROFILE", "ideal")
PROFILE = PROFILES[PROFILE_NAME]
TARGET_HOST = os.getenv("TARGET_HOST", "host.docker.internal")
TARGET_PORT = int(os.getenv("TARGET_PORT", "8000"))

async def pipe(reader, writer):
    try:
        while data := await reader.read(65536):
            delay = max(0, PROFILE["latency_ms"] + random.uniform(-PROFILE["jitter_ms"], PROFILE["jitter_ms"]))
            await asyncio.sleep(delay / 1000.0)
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        writer.close()

async def handle(client_reader, client_writer):
    server_reader, server_writer = await asyncio.open_connection(TARGET_HOST, TARGET_PORT)
    await asyncio.gather(
        pipe(client_reader, server_writer),
        pipe(server_reader, client_writer),
    )

async def main():
    server = await asyncio.start_server(handle, "0.0.0.0", 8666)
    print(f"6G Proxy çalışıyor | Profil: {PROFILE_NAME} ({PROFILE['latency_ms']}ms ±{PROFILE['jitter_ms']}ms) | Port: 8666")
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
