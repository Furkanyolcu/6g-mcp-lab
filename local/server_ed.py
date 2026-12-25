import hashlib
import hmac
import os
import time
import uvicorn
from cryptography.hazmat.primitives import serialization
from fastmcp import FastMCP
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

AUTH_MODE = os.getenv("AUTH_MODE", "none")  # none | oauth | sacva
OAUTH_SECRET = b"6g-oauth-server-secret"

with open("agent_public.pem", "rb") as f:
    AGENT_PUBKEY = serialization.load_pem_public_key(f.read())

mcp = FastMCP("6G-Testbed-Ed25519")

@mcp.tool()
def get_slice_status(slice_name: str = "urllc") -> dict:
    return {"slice": slice_name, "status": "active", "latency_target_ms": 1.0 if slice_name == "urllc" else 20.0}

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
        if request.url.path == "/token" or AUTH_MODE == "none":
            return await call_next(request)

        if AUTH_MODE == "oauth":
            token = request.headers.get("authorization", "").replace("Bearer ", "", 1)
            if not verify_token(token):
                return JSONResponse({"error": "invalid_oauth_token"}, status_code=401)

        elif AUTH_MODE == "sacva":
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

app = mcp.http_app(path="/mcp", middleware=[Middleware(AuthMiddleware)])

if __name__ == "__main__":
    print(f"6G-MCP Ed25519 sunucusu başladı | AUTH_MODE={AUTH_MODE}")
    uvicorn.run(app, host="0.0.0.0", port=8000)
