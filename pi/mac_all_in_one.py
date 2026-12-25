import asyncio
import hashlib
import hmac
import random
import threading
import time
import uvicorn
from cryptography.hazmat.primitives import serialization
from fastmcp import FastMCP
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

OAUTH_SECRET = b"6g-oauth-server-secret"
with open("agent_public.pem", "rb") as f:
    AGENT_PUBKEY = serialization.load_pem_public_key(f.read())

PROFILES = {
    "ideal":     {"latency_ms": 1,   "jitter_ms": 0.5},
    "cell_edge": {"latency_ms": 40,  "jitter_ms": 15},
    "congested": {"latency_ms": 120, "jitter_ms": 50},
    "ntn":       {"latency_ms": 300, "jitter_ms": 30},
}
MODES = ["none", "oauth", "sacva"]
PROFILE_LIST = ["ideal", "cell_edge", "congested", "ntn"]

def build_app(auth_mode: str):
    mcp = FastMCP(f"6G-Server-{auth_mode}")

    @mcp.tool()
    def get_slice_status(slice_name: str = "urllc") -> dict:
        targets = {"urllc": 1.0, "embb": 10.0, "mmtc": 50.0}
        return {"slice": slice_name, "status": "active", "latency_target_ms": targets.get(slice_name, 20.0)}

    @mcp.tool()
    def request_bandwidth(mbps: int) -> dict:
        return {"requested_mbps": mbps, "granted_mbps": min(mbps, 1000), "status": "granted"}

    def make_token() -> str:
        ts = str(int(time.time()))
        sig = hmac.new(OAUTH_SECRET, ts.encode(), hashlib.sha256).hexdigest()
        return f"{ts}.{sig}"

    def verify_token(token: str) -> bool:
        try:
            ts, sig = token.split(".")
            expected = hmac.new(OAUTH_SECRET, ts.encode(), hashlib.sha256).hexdigest()
            return hmac.compare_digest(sig, expected) and abs(time.time() - int(ts)) < 60
        except Exception:
            return False

    @mcp.custom_route("/token", methods=["POST"])
    async def issue_token(request: Request) -> JSONResponse:
        return JSONResponse({"access_token": make_token(), "token_type": "Bearer"})

    class AuthMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            if request.url.path == "/token" or auth_mode == "none":
                return await call_next(request)
            if auth_mode == "oauth":
                token = request.headers.get("authorization", "").replace("Bearer ", "", 1)
                if not verify_token(token):
                    return JSONResponse({"error": "invalid_oauth_token"}, status_code=401)
            elif auth_mode == "sacva":
                ts = request.headers.get("x-sacva-ts", "")
                slc = request.headers.get("x-6g-slice", "")
                sig_hex = request.headers.get("x-sacva-sig", "")
                try:
                    if not ts or not slc or abs(time.time() - int(ts)) > 30:
                        raise ValueError("stale_or_missing")
                    AGENT_PUBKEY.verify(bytes.fromhex(sig_hex), f"{ts}:{slc}".encode())
                except Exception:
                    return JSONResponse({"error": "invalid_ed25519_signature"}, status_code=401)
            return await call_next(request)

    return mcp.http_app(path="/mcp", middleware=[Middleware(AuthMiddleware)])

def run_uvicorn(app, port: int):
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")

async def start_proxy(listen_port: int, target_port: int, profile: dict):
    async def pipe(reader, writer):
        try:
            while data := await reader.read(65536):
                delay = max(0, profile["latency_ms"] + random.uniform(-profile["jitter_ms"], profile["jitter_ms"]))
                await asyncio.sleep(delay / 1000.0)
                writer.write(data)
                await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()

    async def handle(cr, cw):
        sr, sw = await asyncio.open_connection("127.0.0.1", target_port)
        await asyncio.gather(pipe(cr, sw), pipe(sr, cw))

    return await asyncio.start_server(handle, "0.0.0.0", listen_port)

async def main():
    for i, mode in enumerate(MODES):
        threading.Thread(target=run_uvicorn, args=(build_app(mode), 8101 + i), daemon=True).start()
    await asyncio.sleep(1.5)

    servers = []
    port = 9000
    for i, mode in enumerate(MODES):
        for p_name in PROFILE_LIST:
            srv = await start_proxy(port, 8101 + i, PROFILES[p_name])
            servers.append(srv)
            print(f"Hazır: {port} -> {mode:6s} | {p_name}")
            port += 1

    print("\nTüm 6G-MCP sunucu ve profilleri hazır (9000-9011). Pi 4'ten başlatabilirsin!")
    await asyncio.gather(*(s.serve_forever() for s in servers))

if __name__ == "__main__":
    asyncio.run(main())
