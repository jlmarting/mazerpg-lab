#!/usr/bin/env python3
"""Test del esquema de perillas y del preview (`parametros.py`).

Comprueba que el esquema cubre las 14 claves de `params.json`, que las tres
perillas inertes están marcadas como tales, que la validación rechaza valores
fuera de rango y que regenerar produce una malla watertight con sus 3 vistas.

Uso:
    python3 scripts/test_parametros.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import parametros  # noqa: E402

FALLOS: list[str] = []


def test_esquema_cubre_las_14() -> None:
    p = parametros.esquema()
    assert len(p) == 14, len(p)
    claves = {x["clave"] for x in p}
    esperadas = {f"cuerpo.{k}" for k in ("hombros", "cadera", "cintura", "pecho", "cuello",
                                         "mandibula", "cabeza", "talle")}
    esperadas |= {f"estilo.{k}" for k in ("rotula", "tapa", "cabeza", "cuello", "muslo", "brazo")}
    assert claves == esperadas, claves ^ esperadas


def test_inertes_marcadas() -> None:
    inertes = {x["clave"] for x in parametros.esquema() if not x["activo"]}
    assert inertes == {"cuerpo.talle", "estilo.muslo", "estilo.brazo"}, inertes


def test_rango_contiene_el_defecto() -> None:
    for p in parametros.esquema():
        lo, hi = p["rango"]
        assert lo <= p["defecto"] <= hi, (p["clave"], p["rango"], p["defecto"])


def test_validar_rechaza_fuera_de_rango() -> None:
    datos = parametros.leer()
    datos["cuerpo"]["hombros"] = 999
    errores = parametros.validar(datos)
    assert any("cuerpo.hombros" in e for e in errores), errores


def test_validar_rechaza_no_numerico_y_faltantes() -> None:
    datos = parametros.leer()
    datos["estilo"]["rotula"] = "grande"
    del datos["cuerpo"]["talle"]
    errores = parametros.validar(datos)
    assert any("estilo.rotula" in e for e in errores), errores
    assert any("cuerpo.talle" in e for e in errores), errores


def test_leer_y_guardar_ida_y_vuelta(tmp: pathlib.Path) -> None:
    ruta = tmp / "params.json"
    ruta.write_text(json.dumps({
        "genero": "m",
        "cuerpo": {p["nombre"]: p["defecto"] for p in parametros.esquema() if p["grupo"] == "cuerpo"},
        "estilo": {p["nombre"]: p["defecto"] for p in parametros.esquema() if p["grupo"] == "estilo"},
        "cara": {"pelo": "largo", "nariz": "recta", "boca": "neutra", "ojos": "marron"},
    }))
    datos = parametros.leer("hm", ruta)
    datos["cuerpo"]["hombros"] = 4.10
    parametros.guardar(datos, "hm", ruta)
    de_vuelta = parametros.leer("hm", ruta)
    assert de_vuelta["cuerpo"]["hombros"] == 4.10
    assert json.loads(ruta.read_text())["cara"]["pelo"] == "largo", "guardar no debe pisar cara"


def test_modelos_y_su_referencia(tmp: pathlib.Path) -> None:
    """Héroe y heroína: mismos 14 parámetros, distinto fichero y distinta referencia."""
    assert set(parametros.MODELOS) == {"hm", "hf"}
    hm, hf = parametros.leer("hm"), parametros.leer("hf")
    assert hm["cuerpo"]["hombros"] != hf["cuerpo"]["hombros"], "los perfiles deben diferir"
    r_hm, r_hf = parametros.referencia("hm"), parametros.referencia("hf")
    assert r_hm["volumen"] != r_hf["volumen"], (r_hm, r_hf)
    assert parametros.MODELOS["hf"]["genero"] == "f"


def test_particularidades_de_especie(tmp: pathlib.Path) -> None:
    """El goblin tiene campos que no tienen los demás, con su tipo correcto."""
    c = parametros.campos("goblin")
    por_clave = {x["clave"]: x for x in c}
    assert "colmillos" in por_clave and por_clave["colmillos"]["tipo"] == "rango"
    assert por_clave["sin_labios"]["tipo"] == "bool"
    assert por_clave["colmillos"]["grupo"] == "particularidades"
    assert "colmillos" not in {x["clave"] for x in parametros.campos("esqueleto")}, "el esqueleto no tiene colmillos"
    vals = parametros.valores("goblin")
    malo = dict(vals, sin_labios="sí")
    assert any("sin_labios" in e for e in parametros.validar_valores("goblin", malo))
    assert parametros.valores("balrog")["ojo_emis"].startswith("#")


def test_regenerar_mide_y_pinta(tmp: pathlib.Path) -> None:
    r = parametros.regenerar(parametros.leer(), tmp / "pv")
    assert "torso" in r["medidas"], list(r["medidas"])[:5]
    torso = r["medidas"]["torso"]
    assert torso["watertight"] is True and torso["genus"] == 0, torso
    assert 150 < torso["volumen"] < 260, torso["volumen"]
    assert set(r["vistas"]) == {"front", "top", "left"}, r["vistas"]
    for ruta in r["vistas"].values():
        assert pathlib.Path(ruta).exists(), ruta


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
                if fn.__code__.co_argcount:
                    fn(tmp)
                else:
                    fn()
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — parámetros verificados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
