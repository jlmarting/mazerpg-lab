#!/usr/bin/env python3
"""Test de la biblioteca de piezas (`agente/biblioteca.py`).

Comprueba que aprobar copia fuente, GLB y vista a `piezas/`, que el índice se
actualiza sin duplicar y que sin fuente no hay aprobación. Todo en `tempfile`.

Uso:
    python3 scripts/test_biblioteca.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

from agente import biblioteca  # noqa: E402

FALLOS: list[str] = []

TUERCA = 'units("mm")\ntuerca = cyl(7.505, 6.5, segs=6) | cut(cyl(4, 8, segs=48)) | group("g/tuerca")\n'


def run_falso(base: pathlib.Path) -> pathlib.Path:
    run = base / "run"
    run.mkdir(parents=True, exist_ok=True)
    (run / "fuente.forma").write_text(TUERCA)
    (run / "pieza.glb").write_bytes(b"glTF" + b"\0" * 64)
    (run / "front.png").write_bytes(b"\x89PNG" + b"\0" * 64)
    (run / "informe.json").write_text(json.dumps({
        "medidas": {"tuerca": {"volumen": 614.4, "size": [15.01, 13.0, 6.5],
                               "genus": 1, "watertight": True, "verts": 120}},
    }))
    return run


def test_aprobar_copia(tmp: pathlib.Path) -> None:
    run = run_falso(tmp)
    raiz = tmp / "piezas-copia"
    r = biblioteca.aprobar(run, "Tuerca Hexagonal M8", "tuerca M8", "falso:1b", raiz=raiz)
    assert r["ok"] is True and r["pieza"] == "tuerca-hexagonal-m8", r
    assert (raiz / "tuerca-hexagonal-m8.forma").read_text() == TUERCA
    assert (raiz / "tuerca-hexagonal-m8.glb").read_bytes()[:4] == b"glTF"
    assert (raiz / "tuerca-hexagonal-m8-front.png").is_file()
    indice = json.loads((raiz / "index.json").read_text())
    assert len(indice) == 1, indice
    entrada = indice[0]
    assert entrada["nombre"] == "tuerca-hexagonal-m8", entrada
    assert entrada["peticion"] == "tuerca M8" and entrada["modelo"] == "falso:1b", entrada
    assert entrada["watertight"] is True and entrada["genus"] == 1, entrada


def test_reaprobar_reemplaza(tmp: pathlib.Path) -> None:
    run = run_falso(tmp)
    raiz = tmp / "piezas-reaprobar"
    biblioteca.aprobar(run, "tuerca", "primera", "falso:1b", raiz=raiz)
    biblioteca.aprobar(run, "tuerca", "segunda", "falso:1b", raiz=raiz)
    indice = json.loads((raiz / "index.json").read_text())
    assert len(indice) == 1, indice
    assert indice[0]["peticion"] == "segunda", indice[0]


def test_sin_fuente(tmp: pathlib.Path) -> None:
    vacio = tmp / "vacio"
    vacio.mkdir()
    try:
        biblioteca.aprobar(vacio, "tuerca", "x", "falso:1b", raiz=tmp / "piezas")
    except ValueError as exc:
        assert "fuente" in str(exc), exc
    else:
        raise AssertionError("aprobó sin fuente.forma")


def test_resumen_elige_la_pieza(tmp: pathlib.Path) -> None:
    run = run_falso(tmp)
    (run / "informe.json").write_text(json.dumps({"medidas": {
        "corte": {"volumen": 999.0, "size": [1, 1, 1], "genus": 0,
                  "watertight": True, "verts": 1},
        "tuerca": {"volumen": 10.0, "size": [1, 1, 1], "genus": 1,
                   "watertight": True, "verts": 1},
    }}))
    raiz = tmp / "piezas-resumen"
    biblioteca.aprobar(run, "tuerca", "x", "falso:1b", raiz=raiz)
    entrada = json.loads((raiz / "index.json").read_text())[0]
    assert entrada["genus"] == 1 and entrada["watertight"] is True, entrada


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
                fn(tmp)
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — biblioteca verificada")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
