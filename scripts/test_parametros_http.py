#!/usr/bin/env python3
"""Test de las rutas `/api/params` (contrato de campos, humanos y especies).

Arranca el servidor en un puerto efímero y comprueba:
  · GET del héroe: campos, valores, referencia y las 3 vistas;
  · GET de una especie (goblin): incluye alturas y aspecto;
  · POST fuera de rango → 400; preview → no escribe; guardado → escribe y repone;
  · guardado de una especie → `npc/<tipo>.json` (y se borra al terminar).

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
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.puerto}"

    def get(self, ruta: str):
        try:
            with urllib.request.urlopen(self.base + ruta, timeout=120) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def post(self, ruta: str, cuerpo: dict):
        req = urllib.request.Request(self.base + ruta, data=json.dumps(cuerpo).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def parar(self) -> None:
        self.httpd.shutdown()


def test_get_heroe(s: Servidor) -> None:
    code, d = s.get("/api/params")
    assert code == 200, code
    assert d["modelo"] == "hm", d.get("modelo")
    assert len(d["campos"]) == 14, len(d["campos"])
    assert set(d["vistas"]) == {"front", "top", "left"}, list(d["vistas"])
    assert all(v.startswith("data:image/png;base64,") for v in d["vistas"].values())
    assert "torso" in d["medidas"], list(d["medidas"])[:5]
    assert d["referencia"]["volumen"] > 0
    assert {"id", "etiqueta", "archivo"} <= set(d["modelos"][0])
    ids = {m["id"] for m in d["modelos"]}
    assert {"hm", "hf", "goblin", "balrog"} <= ids, ids


def test_get_especie(s: Servidor) -> None:
    code, d = s.get("/api/params?modelo=goblin")
    assert code == 200, code
    assert d["modelo"] == "goblin"
    claves = {c["clave"] for c in d["campos"]}
    assert "perfil.hombros" in claves and "z.cadera" in claves, sorted(claves)[:8]
    tipos = {c["tipo"] for c in d["campos"]}
    assert tipos == {"rango", "color", "select", "bool"}, tipos
    arma = next(c for c in d["campos"] if c["clave"] == "arma")
    assert "daga" in arma["opciones"]
    _, hm = s.get("/api/params?modelo=hm")
    assert d["referencia"]["volumen"] != hm["referencia"]["volumen"], "las referencias deben diferir"


def test_modelo_desconocido_cae_a_heroe(s: Servidor) -> None:
    code, d = s.get("/api/params?modelo=caballo")
    assert code == 200 and d["modelo"] == "hm"


def test_borrador_fuera_de_rango(s: Servidor) -> None:
    _, d = s.get("/api/params")
    vals = dict(d["valores"])
    vals["cuerpo.hombros"] = 999
    code, r = s.post("/api/params", {"modelo": "hm", "valores": vals})
    assert code == 400, code
    assert any("cuerpo.hombros" in e for e in r["errores"]), r


def test_select_invalido(s: Servidor) -> None:
    _, d = s.get("/api/params?modelo=goblin")
    vals = dict(d["valores"])
    vals["arma"] = "ballesta"
    code, r = s.post("/api/params", {"modelo": "goblin", "valores": vals})
    assert code == 400 and any("arma" in e for e in r["errores"]), r


def test_preview_no_guarda(s: Servidor) -> None:
    params = LAB / "params.json"
    antes = params.read_text()
    _, d = s.get("/api/params")
    vals = dict(d["valores"])
    vals["cuerpo.hombros"] = round(vals["cuerpo.hombros"] * 1.04, 3)
    code, r = s.post("/api/params", {"modelo": "hm", "valores": vals})
    assert code == 200, (code, r)
    assert r["ok"] and "medidas" in r
    assert params.read_text() == antes, "un preview no debe escribir params.json"


def test_guardar_heroe_y_reponer(s: Servidor) -> None:
    params = LAB / "params.json"
    antes = params.read_text()
    copias = {n: (LAB / n).read_bytes() for n in ("hm.forma", "hm.glb", "hm.joints.json")
              if (LAB / n).exists()}
    try:
        _, d = s.get("/api/params")
        vals = dict(d["valores"])
        vals["cuerpo.hombros"] = round(vals["cuerpo.hombros"] - 0.10, 3)
        code, r = s.post("/api/params", {"modelo": "hm", "valores": vals, "guardar": True})
        assert code == 200, (code, r)
        assert r["guardado"] is True
        assert abs(json.loads(params.read_text())["cuerpo"]["hombros"] - vals["cuerpo.hombros"]) < 1e-9
        _, d2 = s.get("/api/params")
        assert abs(d2["valores"]["cuerpo.hombros"] - vals["cuerpo.hombros"]) < 1e-9
    finally:
        params.write_text(antes)
        for n, datos in copias.items():
            (LAB / n).write_bytes(datos)


def test_particularidades_en_la_api(s: Servidor) -> None:
    code, d = s.get("/api/params?modelo=goblin")
    assert code == 200
    por_clave = {c["clave"]: c for c in d["campos"]}
    assert por_clave["sin_labios"]["tipo"] == "bool", por_clave.get("sin_labios")
    vals = dict(d["valores"], sin_labios="quizá")
    code, r = s.post("/api/params", {"modelo": "goblin", "valores": vals})
    assert code == 400 and any("sin_labios" in e for e in r["errores"]), r


def test_guardar_especie_y_borrar(s: Servidor) -> None:
    ruta = LAB / "npc" / "goblin.json"
    respaldo = ruta.read_text() if ruta.exists() else None
    # guardar cuece de verdad: se reponen los binarios de trabajo de la especie
    copias = {n: (LAB / n).read_bytes() for n in
              ("npc_goblin.forma", "npc_goblin.glb", "npc_goblin.joints.json")
              if (LAB / n).exists()}
    try:
        _, d = s.get("/api/params?modelo=goblin")
        vals = dict(d["valores"])
        vals["perfil.hombros"] = round(vals["perfil.hombros"] * 1.05, 3)
        vals["colmillos"] = round(vals.get("colmillos", 1.35) * 1.2, 3)
        vals["sin_labios"] = False
        code, r = s.post("/api/params", {"modelo": "goblin", "valores": vals, "guardar": True})
        assert code == 200, (code, r)
        guardado = json.loads(ruta.read_text())
        assert abs(guardado["perfil"]["hombros"] - vals["perfil.hombros"]) < 1e-9, guardado
        assert abs(guardado["colmillos"] - vals["colmillos"]) < 1e-9, guardado
        assert guardado["sin_labios"] is False, guardado
        _, d2 = s.get("/api/params?modelo=goblin")
        assert abs(d2["valores"]["perfil.hombros"] - vals["perfil.hombros"]) < 1e-9
    finally:
        if respaldo is None:
            ruta.unlink(missing_ok=True)
        else:
            ruta.write_text(respaldo)
        for n, datos in copias.items():
            (LAB / n).write_bytes(datos)


def main() -> int:
    s = Servidor()
    try:
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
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
