"""Puerta de aprobación: de `.preview/agente/<run>/` a la biblioteca `piezas/`.

El bucle nunca escribe aquí: solo el humano, al aprobar, mueve la fuente, el
GLB y una vista del borrador a la biblioteca, y deja la entrada en
`piezas/index.json` con su petición, modelo, fecha y medidas.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import time

from agente.herramientas import slug

LAB = pathlib.Path(__file__).resolve().parent.parent
PIEZAS = LAB / "piezas"


def _resumen(medidas: dict | None, nombre: str) -> dict:
    """La pieza entregada manda: su genus y su agua, no la suma de los cortes."""
    piezas = medidas or {}
    pieza = piezas.get(nombre)
    if pieza is None and piezas:
        pieza = max(piezas.values(), key=lambda p: p.get("volumen") or 0)
    return {
        "watertight": bool(pieza and pieza.get("watertight")),
        "genus": int(pieza.get("genus") or 0) if pieza else 0,
    }


def aprobar(run: str | pathlib.Path, nombre: str, peticion: str, modelo: str,
            raiz: str | pathlib.Path | None = None) -> dict:
    """Guarda la pieza del borrador en la biblioteca. Reaprobar reemplaza."""
    run = pathlib.Path(run)
    raiz = pathlib.Path(raiz) if raiz else PIEZAS
    fuente = run / "fuente.forma"
    if not fuente.is_file():
        raise ValueError(f"{run}: no hay fuente.forma que aprobar")
    nombre_pieza = slug(nombre)
    raiz.mkdir(parents=True, exist_ok=True)
    forma = raiz / f"{nombre_pieza}.forma"
    forma.write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")

    glb = raiz / f"{nombre_pieza}.glb"
    if (run / "pieza.glb").is_file():
        shutil.copyfile(run / "pieza.glb", glb)
    vista = raiz / f"{nombre_pieza}-front.png"
    if (run / "front.png").is_file():
        shutil.copyfile(run / "front.png", vista)

    informe = {}
    if (run / "informe.json").is_file():
        informe = json.loads((run / "informe.json").read_text(encoding="utf-8"))
    medidas = informe.get("medidas")
    entrada = {
        "nombre": nombre_pieza,
        "peticion": peticion,
        "modelo": informe.get("modelo") or modelo,
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "medidas": medidas,
        **_resumen(medidas, nombre_pieza),
    }
    indice = raiz / "index.json"
    lista = json.loads(indice.read_text(encoding="utf-8")) if indice.is_file() else []
    lista = [x for x in lista if x.get("nombre") != nombre_pieza] + [entrada]
    indice.write_text(json.dumps(sorted(lista, key=lambda x: x["nombre"]),
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "pieza": nombre_pieza, "forma": str(forma), "glb": str(glb),
            "vista": str(vista) if vista.is_file() else None}
