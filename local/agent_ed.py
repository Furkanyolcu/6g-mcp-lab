import asyncio
import json
import os
import time
import urllib.request
from cryptography.hazmat.primitives import serialization
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8666")
AUTH_MODE = os.getenv("AUTH_MODE", "none")  # none | oauth | sacva
SLICE = os.getenv("SLICE", "urllc")

with open("agent_private.pem", "rb") as f:
    AGENT_PRIVKEY = serialization.load_pem_private_key(f.read(), password=None)

def fetch_token() -> str:
    req = urllib.request.Request(f"{BASE_URL}/token", method="POST")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())["access_token"]

async def main():
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    headers = {}

    if AUTH_MODE == "oauth":
        token = await asyncio.to_thread(fetch_token)
        headers["Authorization"] = f"Bearer {token}"

    elif AUTH_MODE == "sacva":
        ts = str(int(time.time()))
        sig = AGENT_PRIVKEY.sign(f"{ts}:{SLICE}".encode()).hex()
        headers["X-SACVA-TS"] = ts
        headers["X-6G-Slice"] = SLICE
        headers["X-SACVA-SIG"] = sig

    transport = StreamableHttpTransport(url=f"{BASE_URL}/mcp", headers=headers)
    async with Client(transport) as client:
        await client.list_tools()
        await client.call_tool("get_slice_status", {"slice_name": SLICE})
        await client.call_tool("request_bandwidth", {"mbps": 500})

    wall_ms = (time.perf_counter() - wall_start) * 1000
    cpu_ms = (time.process_time() - cpu_start) * 1000
    print(f"MODE={AUTH_MODE} | WALL={wall_ms:.2f} ms | CPU={cpu_ms:.2f} ms")

if __name__ == "__main__":
    asyncio.run(main())
