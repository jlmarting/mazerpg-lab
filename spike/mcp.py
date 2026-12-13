"""Cliente mínimo de MCP por stdio (JSON-RPC con una línea por mensaje).

Suficiente para el spike: `initialize`, `tools/list` y `tools/call`. Se habla
con `sculta-mcp` como lo haría un agente real, sin SDK.
"""
from __future__ import annotations

import json
import subprocess

CMD = ["npx", "-y", "--package=sculta-3d", "sculta-mcp"]


class MCP:
    def __init__(self, cmd: list[str] | None = None, timeout: int = 120):
        self._p = subprocess.Popen(
            cmd or CMD,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._id = 0
        self._timeout = timeout

    def _rpc(self, metodo: str, params: dict | None = None) -> dict:
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": metodo}
        if params is not None:
            msg["params"] = params
        self._p.stdin.write(json.dumps(msg) + "\n")
        self._p.stdin.flush()
        for _ in range(200):
            linea = self._p.stdout.readline()
            if not linea:
                err = self._p.stderr.read()[-400:]
                raise RuntimeError(f"sculta-mcp cerró la conexión: {err}")
            try:
                resp = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if resp.get("id") == self._id:
                if "error" in resp:
                    raise RuntimeError(f"{metodo}: {resp['error']}")
                return resp.get("result", {})
        raise RuntimeError(f"{metodo}: sin respuesta")

    def initialize(self) -> dict:
        r = self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "spike-mazerpg-lab", "version": "0"},
            },
        )
        self._p.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        self._p.stdin.flush()
        return r

    def tools(self) -> list[dict]:
        return self._rpc("tools/list").get("tools", [])

    def llamar(self, nombre: str, args: dict) -> str:
        r = self._rpc("tools/call", {"name": nombre, "arguments": args})
        trozos = [c.get("text", "") for c in r.get("content", []) if c.get("type") == "text"]
        return "\n".join(trozos)

    def cerrar(self) -> None:
        try:
            self._p.stdin.close()
            self._p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            self._p.kill()


if __name__ == "__main__":
    m = MCP()
    info = m.initialize()
    print(json.dumps(info, ensure_ascii=False))
    for t in m.tools():
        print(f"- {t['name']}: {t['description'].splitlines()[0][:90]}")
    print("\n--- eval válido ---")
    print(m.llamar("eval", {"code": "torso = box(1, 1, 1)\n", "strict": True})[:300])
    print("\n--- eval inválido ---")
    print(m.llamar("eval", {"code": "torso = loft([(0,[(1,1)]),(1,[(1,1)])])\n", "strict": True})[:300])
    m.cerrar()
