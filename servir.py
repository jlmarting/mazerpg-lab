#!/usr/bin/env python3
"""servir.py — banco de pruebas en vivo, sin dependencias.

    python3 servir.py            # http://localhost:8801
    python3 servir.py --puerto 9000

Sirve la MISMA plantilla que empaqueta `banco.py` (anim.tpl.html), pero con los
GLB por URL en vez de en base64. En cuanto cambia un `.glb`, un `.joints.json`
o la plantilla, avisa al navegador por SSE y la pestaña se recarga sola: no hay
que volver a abrir con ?v=NNN ni regenerar 3,8 MB.

Así se trabaja: se forja, se exporta el GLB y la página de al lado ya lo enseña.
"""
import argparse
import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from banco import FICHAS

LAB = Path(__file__).resolve().parent
VIGILAR = ("*.glb", "*.joints.json", "*.tpl.html")
ITEMS = ("m", "f")


def mtime(p: Path) -> int:
    """Versión de un fichero: cambia sola cuando se reexporta."""
    try:
        return int(p.stat().st_mtime * 1000)
    except OSError:
        return 0


def _item(ident: str, ranura: str, g: str, piezas: int = 0) -> dict:
    """Una pieza suelta del catálogo. El objeto NO tiene joints: la plantilla lo
    carga por su cuenta, sin Marioneta. Se emite lo que hace falta para el
    selector (género, ranura, nombre legible) y el tamaño del GLB en disco."""
    ruta = LAB / "items" / g / f"{ident}.glb"
    try:
        bytes_ = ruta.stat().st_size
    except OSError:
        bytes_ = 0
    return {"genero": g, "ranura": ranura, "nombre": ident.replace("_", " "),
            "piezas": piezas, "bytes": bytes_,
            "glb": f"/glb/items/{g}/{ident}.glb?v={mtime(ruta)}"}


def manifiestos() -> tuple[dict, dict, dict]:
    """Lo que la plantilla espera: CUERPOS, ITEMS y NPC, con URLs."""
    cuerpos, items_npcs = {}, {}
    for g in ITEMS:
        cuerpo = LAB / f"cuerpo_{g}.glb"
        joints = LAB / f"cuerpo_{g}.joints.json"
        if not cuerpo.exists():
            continue
        alto = 0.92 if g == "m" else 0.846
        cuerpos[g] = {
            "glb": f"/glb/cuerpo_{g}.glb?v={mtime(cuerpo)}",
            "joints": json.loads(joints.read_text()) if joints.exists() else None,
            # el banco escala por alto real / 0,60 como hacía banco.py
            "escala": round(alto / 0.60, 3),
        }
        manifiesto = LAB / "items" / g / "items.json"
        tabla = {}
        if manifiesto.exists():
            for ident, datos in json.loads(manifiesto.read_text(encoding="utf-8")).items():
                tabla[ident] = _item(ident, datos["ranura"], g, datos.get("piezas", 0))
        items_npcs[g] = tabla

    # Las mismas fichas que banco.py: el alto es el del JUEGO, y sin él el
    # banco enseñaba a todos los bichos del mismo tamaño que al héroe.
    npcs = {}
    for tipo, f in FICHAS.items():
        glb = LAB / f"{f['base']}.glb"
        if not glb.exists():
            continue
        joints = LAB / f"{f['base']}.joints.json"
        npcs[tipo] = {
            "glb": f"/glb/{f['base']}.glb?v={mtime(glb)}",
            "joints": json.loads(joints.read_text()) if joints.exists() else None,
            "escala": round(f["alto"] / 0.60, 3),
            "ataque": f["ataque"],      # sin esto, Marioneta.update peta en 'ritmo'
            "variantes": {"pelo": f["pelo"]},
        }
    return cuerpos, items_npcs, npcs


def pagina() -> bytes:
    cuerpos, items, npcs = manifiestos()
    html = (LAB / "anim.tpl.html").read_text(encoding="utf-8")
    # Los tres huecos de la plantilla; el banco offline mete data-URI aquí.
    html = html.replace("__CUERPOS__", json.dumps(cuerpos, ensure_ascii=False))
    html = html.replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
    html = html.replace("__NPC__", json.dumps(npcs, ensure_ascii=False))
    html = html.replace("__SERVIDOR__", "true")
    # el editor de poses solo tiene sentido con servidor (necesita guardar)
    html = html.replace("</body>", '<script src="/mani.js"></script></body>')
    return html.encode("utf-8")


class Estado:
    """Versión global: la sube el vigilante cuando algo cambia en disco."""

    def __init__(self) -> None:
        self.version = 0
        self.cerrojo = threading.Lock()

    def avisar(self) -> None:
        with self.cerrojo:
            self.version += 1

    def leer(self) -> int:
        with self.cerrojo:
            return self.version


ESTADO = Estado()


def vigilar() -> None:
    """Poll de mtimes: simple y portable, y aquí sobra precisión."""
    vistos: dict[str, int] = {}
    while True:
        for patron in VIGILAR:
            for f in LAB.glob(patron):
                clave = str(f)
                m = mtime(f)
                if clave in vistos and vistos[clave] != m:
                    ESTADO.avisar()
                    print(f"  cambió {f.name} → recarga")
                vistos[clave] = m
            for g in ITEMS:
                for f in (LAB / "items" / g).glob(patron):
                    clave = str(f)
                    m = mtime(f)
                    if clave in vistos and vistos[clave] != m:
                        ESTADO.avisar()
                        print(f"  cambió {g}/{f.name} → recarga")
                    vistos[clave] = m
        time.sleep(0.6)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # silencio: el ruido del log no aporta
        pass

    def _bytes(self, datos: bytes, tipo: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self) -> None:  # noqa: N802
        """Guardar una pose. El banco NO escribe en el juego: solo en poses.json
        del laboratorio, y de ahí se exporta a mano. Nada entra sin permiso."""
        if self.path.split("?")[0] != "/poses":
            return self._bytes(b"no", "text/plain", 404)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            nuevo = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._bytes(b"json malo", "text/plain", 400)
        f = LAB / "poses.json"
        lista = json.loads(f.read_text()) if f.is_file() else []
        nombre = str(nuevo.get("nombre") or "pose")
        lista = [x for x in lista if x.get("nombre") != nombre]
        lista.append({"nombre": nombre, "pose": nuevo.get("pose") or {}})
        f.write_text(json.dumps(lista, indent=1, ensure_ascii=False))
        print(f"  pose guardada: {nombre} ({len(nuevo.get('pose') or {})} canales)")
        return self._bytes(b'{"ok":true}', "application/json")

    def do_GET(self) -> None:  # noqa: N802
        ruta = self.path.split("?")[0]

        if ruta in ("/", "/index.html"):
            return self._bytes(pagina(), "text/html; charset=utf-8")
        if ruta == "/mani.js":
            f = LAB / "mani.js"
            if not f.is_file():
                return self._bytes(b"no", "text/plain", 404)
            return self._bytes(f.read_bytes(), "text/javascript; charset=utf-8")
        if ruta == "/poses.json":
            f = LAB / "poses.json"
            datos = f.read_bytes() if f.is_file() else b"[]"
            return self._bytes(datos, "application/json; charset=utf-8")
        if ruta == "/eventos":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            ultimo = ESTADO.leer()
            try:
                while True:
                    actual = ESTADO.leer()
                    if actual != ultimo:
                        self.wfile.write(f"data: {actual}\n\n".encode())
                        self.wfile.flush()
                        ultimo = actual
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                return
        if ruta.startswith("/glb/"):
            destino = (LAB / ruta[5:]).resolve()
            if LAB not in destino.parents or not destino.is_file():
                return self._bytes(b"no", "text/plain", 404)
            tipo = mimetypes.guess_type(destino.name)[0] or "application/octet-stream"
            return self._bytes(destino.read_bytes(), tipo)
        return self._bytes(b"no", "text/plain", 404)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8801)
    args = ap.parse_args()
    threading.Thread(target=vigilar, daemon=True).start()
    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Handler)
    print(f"banco en vivo: http://localhost:{args.puerto}  (Ctrl-C para parar)")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
