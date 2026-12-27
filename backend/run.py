"""Start EvidenceQA on an available loopback port without releasing the reservation."""
import os
from pathlib import Path
import socket
import subprocess
import sys

import uvicorn

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"


def reserve_backend(ports=(8000, 18080, 0)):
    for port in ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((HOST, port))
            return sock
        except OSError as exc:
            sock.close()
            print(f"Cannot bind {HOST}:{port}: {exc}", flush=True)
    raise SystemExit("No available loopback port. Check Windows networking permissions.")


class AppServer(uvicorn.Server):
    frontend = None

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started or "--with-ui" not in sys.argv:
            return
        url = f"http://{HOST}:{self.config.port}"
        # Only this child gets the selected API target. Use Vite's same-origin proxy.
        env = dict(os.environ, EVIDENCEQA_BACKEND=url, VITE_API_BASE_URL="")
        self.frontend = subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js", "--strictPort", "--open"],
            cwd=ROOT.parent / "frontend", env=env,
        )

    async def on_tick(self, counter):
        if self.frontend and self.frontend.poll() is not None:
            print("Frontend stopped. Close any older Vite server on port 5173 before relaunching.")
            self.should_exit = True
        return await super().on_tick(counter)


if __name__ == "__main__":
    os.chdir(ROOT)
    with reserve_backend() as sock:
        port = sock.getsockname()[1]
        print(f"EvidenceQA API: http://{HOST}:{port}/docs", flush=True)
        server = AppServer(uvicorn.Config("app.main:app", host=HOST, port=port))
        try:
            server.run(sockets=[sock])
        finally:
            if server.frontend and server.frontend.poll() is None:
                server.frontend.terminate()
                server.frontend.wait()
