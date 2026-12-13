#!/usr/bin/env python3
"""Test de los overrides por especie (`forja.generar_npc`).

Comprueba que:
  · sin overrides, cada NPC se genera **idéntico** al `.forma` versionado;
  · un override cambia la malla y no muta el dict `NPC`;
  · `npc/<tipo>.json` se lee solo cuando no se pasan overrides.

Uso:
    python3 scripts/test_especie.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import forja  # noqa: E402

FALLOS: list[str] = []
ESPECIES = ("goblin", "esqueleto", "orco", "minotauro", "balrog")


def _generar(tipo: str, tmp: pathlib.Path, **kw) -> str:
    salida = tmp / f"{tipo}-{abs(hash(str(kw))) % 10000}"
    forja.generar_npc(tipo, str(salida), **kw)
    return (salida.with_suffix(".forma")).read_text()


def test_sin_overrides_es_identico(tmp: pathlib.Path) -> None:
    for tipo in ESPECIES:
        versionado = (LAB / f"npc_{tipo}.forma").read_text()
        assert _generar(tipo, tmp, overrides={}) == versionado, tipo


def test_override_cambia_y_no_muta(tmp: pathlib.Path) -> None:
    antes = dict(forja.NPC["goblin"]["perfil"])
    texto = _generar("goblin", tmp, overrides={"perfil": {"hombros": 3.2}})
    versionado = (LAB / "npc_goblin.forma").read_text()
    assert texto != versionado, "el override no cambió la malla"
    assert "3.200" in texto or "3.20" in texto, "el valor no aparece en la fuente"
    assert forja.NPC["goblin"]["perfil"] == antes, "el dict NPC se mutó"


def test_fichero_de_overrides(tmp: pathlib.Path) -> None:
    ruta = forja.NPC_DIR / "goblin.json"
    respaldo = ruta.read_text() if ruta.exists() else None
    try:
        ruta.parent.mkdir(exist_ok=True)
        ruta.write_text(json.dumps({"perfil": {"hombros": 3.3}}))
        con_fichero = _generar("goblin", tmp)          # overrides=None → lee
        assert "3.300" in con_fichero or "3.30" in con_fichero, "no leyó npc/goblin.json"
        assert _generar("goblin", tmp, overrides={}) != con_fichero, "{} no debe leer el fichero"
    finally:
        if respaldo is None:
            ruta.unlink(missing_ok=True)
        else:
            ruta.write_text(respaldo)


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
    print("\nOK — overrides de especie verificados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
