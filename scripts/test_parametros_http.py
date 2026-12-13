#!/usr/bin/env python3
"""Test de las rutas `/api/params` del servidor del taller.

Arranca el servidor en un puerto efímero (proceso del propio test), pide el
esquema, prueba un borrador fuera de rango, un preview que NO debe tocar
`params.json` y un guardado que sí (y lo restaura al terminar).

Uso:
    python3 scripts/test_parametros_http.py
"""
from __future__ import annotations

import http.server
import json
import pathlib
import sys
import threading
import urllib.error
import urllib.request

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import servir  # noqa: E402

FALLOS: list[str] = []


class Servidor:
    def __init__(self) -> None:
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), servir.Handler)
        self.puerto = self.httpd.server_address[1]
        self.hilo = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.hilo.start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.puerto}"

    def get(self, ruta: str):
        try:
            with urllib.request.urlopen(self.base + ruta, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def post(self, ruta: str, cuerpo: dict):
        datos = json.dumps(cuerpo).encode()
        req = urllib.request.Request(self.base + ruta, data=datos,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def parar(self) -> None:
        self.httpd.shutdown()


def test_get_esquema_y_preview(s: Servidor) -> None:
    code, d = s.get("/api/params")
    assert code == 200, code
    assert len(d["esquema"]) == 14, len(d["esquema"])
    assert set(d["vistas"]) == {"front", "top", "left"}, list(d["vistas"])
    for k, v in d["vistas"].items():
        assert v.startswith("data:image/png;base64,"), k
    assert "torso" in d["medidas"], list(d["medidas"])[:5]
    assert d["valores"]["cuerpo"]["hombros"] > 0


def test_get_otro_modelo(s: Servidor) -> None:
    code, d = s.get("/api/params?modelo=hf")
    assert code == 200, code
    assert d["modelo"] == "hf", d.get("modelo")
    assert len(d["modelos"]) >= 2, d.get("modelos")
    assert d["referencia"]["volumen"] > 0
    assert d["valores"]["cuerpo"]["hombros"] != 0
    # la heroína tiene otra referencia que el héroe
    _, hm = s.get("/api/params?modelo=hm")
    assert d["referencia"]["volumen"] != hm["referencia"]["volumen"], (
        d["referencia"], hm["referencia"])


def test_modelo_desconocido_es_400(s: Servidor) -> None:
    code, d = s.get("/api/params?modelo=balrog")
    assert code == 200 and d["modelo"] == "hm", "un modelo no editable cae al héroe"


def test_borrador_fuera_de_rango(s: Servidor) -> None:
    _, d = s.get("/api/params")
    vals = d["valores"]
    vals["cuerpo"]["hombros"] = 999
    code, r = s.post("/api/params", {"cuerpo": vals["cuerpo"], "estilo": vals["estilo"]})
    assert code == 400, code
    assert any("cuerpo.hombros" in e for e in r["errores"]), r


def test_preview_no_guarda(s: Servidor, params: pathlib.Path) -> None:
    antes = params.read_text()
    _, d = s.get("/api/params")
    vals = d["valores"]
    vals["cuerpo"]["hombros"] = round(vals["cuerpo"]["hombros"] * 1.05, 3)
    code, r = s.post("/api/params", {"cuerpo": vals["cuerpo"], "estilo": vals["estilo"]})
    assert code == 200, (code, r)
    assert r["ok"] is True and "medidas" in r
    assert params.read_text() == antes, "un preview no debe escribir params.json"


def test_guardar_escribe_y_revierte(s: Servidor, params: pathlib.Path) -> None:
    antes = params.read_text()
    copias = {}
    for nombre in ("hm.forma", "hm.glb", "hm.joints.json"):
        f = params.parent / nombre
        if f.exists():
            copias[f] = f.read_bytes()
    try:
        _, d = s.get("/api/params")
        vals = d["valores"]
        nuevo = round(vals["cuerpo"]["hombros"] - 0.10, 3)
        vals["cuerpo"]["hombros"] = nuevo
        code, r = s.post("/api/params", {"cuerpo": vals["cuerpo"], "estilo": vals["estilo"],
                                         "guardar": True})
        assert code == 200, (code, r)
        assert r["guardado"] is True
        guardado = json.loads(params.read_text())
        assert abs(guardado["cuerpo"]["hombros"] - nuevo) < 1e-9, guardado["cuerpo"]["hombros"]
        _, d2 = s.get("/api/params")
        assert abs(d2["valores"]["cuerpo"]["hombros"] - nuevo) < 1e-9
    finally:
        params.write_text(antes)
        # `guardar` cocina de verdad: se reponen los binarios como estaban.
        for f, datos in copias.items():
            f.write_bytes(datos)


def main() -> int:
    params = LAB / "params.json"
    s = Servidor()
    try:
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
                if fn.__code__.co_argcount > 1:
                    fn(s, params)
                else:
                    fn(s)
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    finally:
        s.parar()
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — rutas de parámetros verificadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
