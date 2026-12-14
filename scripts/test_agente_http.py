#!/usr/bin/env python3
"""Test de las rutas del bucle en la app (`/api/agente`, `/modelado`).

Arranca el servidor real en un puerto efímero con un motor falso: rápido y sin
red. Comprueba arrancar, consultar, 409 con una corrida en curso, aprobar a una
biblioteca temporal y que un motor que falla deja `estado: error`.

Uso:
    python3 scripts/test_agente_http.py
"""
from __future__ import annotations

import http.server
import json
import pathlib
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import servir  # noqa: E402
from agente.trabajo import Trabajo  # noqa: E402

FALLOS: list[str] = []
MEDIDAS = {"tuerca": {"volumen": 614.4, "size": [15.01, 13.0, 6.5], "genus": 1,
                      "watertight": True, "verts": 120}}


def motor_que_entrega(bloqueo: threading.Event | None = None):
    def correr(peticion, *, modelo=None, run=None, **kw):
        if bloqueo is not None:
            bloqueo.wait(5)
        run = pathlib.Path(run)
        run.mkdir(parents=True, exist_ok=True)
        (run / "fuente.forma").write_text('units("mm")\ntuerca = cyl(7.505, 6.5, segs=6)\n')
        (run / "pieza.glb").write_bytes(b"glTF" + b"\0" * 32)
        (run / "front.png").write_bytes(b"\x89PNG" + b"\0" * 32)
        (run / "traza.json").write_text(json.dumps([
            {"n": 1, "tokens": 100, "ok": True, "error": None, "entrega": "tuerca",
             "medidas": MEDIDAS}]))
        (run / "informe.json").write_text(json.dumps({
            "estado": "entregado", "nombre": "tuerca", "codigo": "units...",
            "medidas": MEDIDAS, "vistas": {"front": str(run / "front.png")}}))
        (run / "estado.json").write_text(json.dumps(
            {"estado": "entregado", "motivo": None, "tokens": 100, "segundos": 0.2}))
    return correr


def motor_que_falla():
    def correr(peticion, **_kw):
        raise RuntimeError("sin clave para la nube")
    return correr


class Servidor:
    def __init__(self, tmp: pathlib.Path, motor) -> None:
        servir.AGENTE = Trabajo(correr=motor, raiz_aprobacion=tmp / "piezas")
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), servir.Handler)
        self.puerto = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.puerto}"

    def get(self, ruta: str):
        try:
            with urllib.request.urlopen(self.base + ruta, timeout=30) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type"), e.read()

    def post(self, ruta: str, cuerpo: dict):
        req = urllib.request.Request(self.base + ruta, data=json.dumps(cuerpo).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def esperar_estado(self, objetivo: set[str], tope: float = 5.0) -> dict:
        fin = time.monotonic() + tope
        datos = {}
        while time.monotonic() < fin:
            _, _, cuerpo = self.get("/api/agente")
            datos = json.loads(cuerpo)
            if datos.get("estado") in objetivo:
                return datos
            time.sleep(0.05)
        raise AssertionError(f"no llegó a {objetivo}: {datos}")

    def parar(self) -> None:
        self.httpd.shutdown()


def test_vacio(tmp: pathlib.Path) -> None:
    s = Servidor(tmp, motor_que_entrega())
    try:
        estado, tipo, cuerpo = s.get("/api/agente")
        assert estado == 200 and "json" in tipo, (estado, tipo)
        assert json.loads(cuerpo)["estado"] == "vacio", cuerpo
    finally:
        s.parar()


def test_pagina(tmp: pathlib.Path) -> None:
    s = Servidor(tmp, motor_que_entrega())
    try:
        estado, tipo, cuerpo = s.get("/modelado")
        assert estado == 200 and "text/html" in tipo, (estado, tipo)
        assert b'mdl-peticion' in cuerpo and b'mdl-guardar' in cuerpo
    finally:
        s.parar()


def test_corrida_y_aprobacion(tmp: pathlib.Path) -> None:
    s = Servidor(tmp, motor_que_entrega())
    try:
        estado, datos = s.post("/api/agente", {"peticion": "tuerca hexagonal M8"})
        assert estado == 202 and datos.get("id"), (estado, datos)
        listo = s.esperar_estado({"entregado"})
        assert listo["medidas"]["tuerca"]["watertight"] is True, listo
        assert listo["glb"].endswith("/pieza.glb"), listo
        estado, datos = s.post("/api/agente/aprobar", {})
        assert estado == 200 and datos["pieza"] == "tuerca", (estado, datos)
        assert (tmp / "piezas" / "tuerca.forma").is_file()
        # el artefacto se sirve por la ruta de preview
        estado, tipo, imagen = s.get(listo["vistas"]["front"])
        assert estado == 200 and tipo == "image/png" and imagen.startswith(b"\x89PNG"), (estado, tipo)
    finally:
        s.parar()


def test_ocupado(tmp: pathlib.Path) -> None:
    bloqueo = threading.Event()
    s = Servidor(tmp, motor_que_entrega(bloqueo))
    try:
        estado, _ = s.post("/api/agente", {"peticion": "tuerca"})
        assert estado == 202, estado
        time.sleep(0.1)
        estado, datos = s.post("/api/agente", {"peticion": "otra"})
        assert estado == 409 and "curso" in datos["error"], (estado, datos)
        _, _, cuerpo = s.get("/api/agente")
        assert json.loads(cuerpo)["estado"] == "corriendo", cuerpo
        estado, datos = s.post("/api/agente/aprobar", {})
        assert estado == 409, (estado, datos)
        bloqueo.set()
        s.esperar_estado({"entregado"})
    finally:
        bloqueo.set()
        s.parar()


def test_aprobar_sin_entrega(tmp: pathlib.Path) -> None:
    s = Servidor(tmp, motor_que_falla())
    try:
        estado, _ = s.post("/api/agente", {"peticion": "tuerca"})
        assert estado == 202, estado
        datos = s.esperar_estado({"error"})
        assert "sin clave" in (datos["motivo"] or ""), datos
        estado, datos = s.post("/api/agente/aprobar", {})
        assert estado == 400, (estado, datos)
    finally:
        s.parar()


def test_peticion_vacia(tmp: pathlib.Path) -> None:
    s = Servidor(tmp, motor_que_entrega())
    try:
        estado, datos = s.post("/api/agente", {"peticion": "   "})
        assert estado == 400, (estado, datos)
    finally:
        s.parar()


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        base = pathlib.Path(td)
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            destino = base / nombre
            destino.mkdir()
            try:
                fn(destino)
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — rutas del bucle verificadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
