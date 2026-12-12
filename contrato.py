#!/usr/bin/env python3
"""Genera `personajes.json`: el contrato genérico del taller (F1).

El taller no conoce clases, celdas ni ranuras del consumidor. Este script lee
las fuentes de la forja (`.joints.json` y manifiestos de items) y emite un
contrato en inglés, con las articulaciones y los items normalizados.

Uso:
    python3 contrato.py --out contrato/personajes.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent

SCHEMA = 1
VERSION = "0.1.0"
FORMAT = "glTF-2.0"
UNITS = "forja"

# Claves de la forja (español) → claves canónicas del contrato (inglés).
JOINTS = {
    "suelo": "ground",
    "tobillo": "ankle",
    "rodilla": "knee",
    "cadera": "hip",
    "espina": "spine",
    "cintura": "waist",
    "pecho": "chest",
    "hombro": "shoulder",
    "cuello": "neck",
    "barbilla": "chin",
    "boca": "mouth",
    "nariz": "nose",
    "ojos": "eyes",
    "sien": "temple",
    "coronilla": "crown",
    "muneca": "wrist",
    "codo": "elbow",
    "torso_rot": "torso_rotation",
}

# Ranuras de la forja (español) → slots genéricos (inglés).
SLOTS = {
    "cabeza": "head",
    "cuello": "neck",
    "torso": "torso",
    "espalda": "back",
    "hombros": "shoulders",
    "brazos": "arms",
    "manos": "hands",
    "cintura": "waist",
    "cadera": "hip",
    "muslo": "thigh",
    "rodilla": "knee",
    "espinilla": "shin",
    "pies": "feet",
    "arma": "weapon",
    "escudo": "shield",
}

# Sufijo del id del item → material.
MATERIALS = {
    "acero": "steel",
    "hierro": "iron",
    "oro": "gold",
    "cuero": "leather",
    "tela": "cloth",
    "madera": "wood",
}

# Bases que el contrato declara. `guerrero` (legacy) y `bal` quedan fuera.
BASES = [
    "cuerpo_m", "cuerpo_f",
    "hm", "hf",
    "npc_goblin", "npc_esqueleto", "npc_orco", "npc_minotauro", "npc_balrog",
]

# Bases con el equipo horneado en el GLB (el juego no las usa para items).
EQUIPO_HORNEADO = {"hm", "hf", "npc_goblin", "npc_esqueleto", "npc_orco", "npc_minotauro", "npc_balrog"}


def _git() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=LAB,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _compilador() -> str:
    try:
        out = subprocess.run(["forma", "--version"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip().splitlines()[0] if out.stdout.strip() else "unknown"
    except Exception:
        return "unknown"


def _material(item_id: str) -> str:
    for sufijo, material in MATERIALS.items():
        if item_id.endswith(f"_{sufijo}"):
            return material
    raise ValueError(f"item sin material conocido: {item_id}")


def _base(base_id: str) -> dict:
    raw = json.loads((LAB / f"{base_id}.joints.json").read_text(encoding="utf-8"))
    z = raw.get("z", {})
    joints = {}
    for es, en in JOINTS.items():
        if es == "torso_rot":
            continue
        if es in z:
            joints[en] = z[es]
    variants = {}
    for es, en in (("pelo", "hair"), ("nariz", "nose"), ("boca", "mouth")):
        if es in raw:
            variants[en] = raw[es]
    parameters = {}
    if "torso_rot" in z:
        parameters["torso_rotation"] = z["torso_rot"]
    if "escala" in raw:
        parameters["scale"] = raw["escala"]
    if "arma" in raw:
        parameters["weapon"] = raw["arma"]
    return {
        "gender": raw.get("genero"),
        "glb": f"modelos/{base_id}.glb",
        "shoulder_x": raw.get("hombro_x"),
        "hip_x": raw.get("cadera_x"),
        "joints": joints,
        "parameters": parameters,
        "variants": variants,
        "embedded_equipment": base_id in EQUIPO_HORNEADO,
    }


def _items() -> dict:
    por_genero = {}
    for g in ("m", "f"):
        manifiesto = LAB / "items" / g / "items.json"
        por_genero[g] = json.loads(manifiesto.read_text(encoding="utf-8"))
    ids = sorted(set(por_genero["m"]) | set(por_genero["f"]))
    items = {}
    for item_id in ids:
        datos = por_genero["m"].get(item_id) or por_genero["f"][item_id]
        ranura = datos.get("ranura")
        if ranura not in SLOTS:
            raise ValueError(f"item {item_id}: ranura desconocida {ranura!r}")
        items[item_id] = {
            "slot": SLOTS[ranura],
            "material": _material(item_id),
            "pieces": datos.get("piezas", 0),
            "glb": {
                "m": f"items/m/{item_id}.glb",
                "f": f"items/f/{item_id}.glb",
            },
        }
    return items


def generar() -> dict:
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "format": FORMAT,
        "units": UNITS,
        "forge": {
            "git": _git(),
            "compiler": _compilador(),
        },
        "joints": {es: en for es, en in JOINTS.items()},
        "bases": {base_id: _base(base_id) for base_id in BASES},
        "items": _items(),
        "poses": {},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera el contrato genérico del taller.")
    ap.add_argument("--out", default=str(LAB / "contrato" / "personajes.json"))
    args = ap.parse_args()
    destino = pathlib.Path(args.out)
    destino.parent.mkdir(parents=True, exist_ok=True)
    contrato = generar()
    destino.write_text(json.dumps(contrato, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    print(f"{destino}: {len(contrato['bases'])} bases, {len(contrato['items'])} items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
