#!/usr/bin/env python3
"""Test del contrato del taller (F1a).

Comprueba que `personajes.json` es genérico, está en inglés y coincide con
las fuentes de la forja (`.joints.json`, manifiestos de items). No importa
nada del consumidor: el taller debe pasar este test sin el repo del juego.

Uso:
    python3 scripts/test_contrato.py
"""
from __future__ import annotations

import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

try:
    import contrato
except Exception as exc:  # noqa: BLE001
    print(f"[contrato] FALLA: no se puede importar contrato.py: {exc}")
    raise SystemExit(1)

BASES_ESPERADAS = {
    "cuerpo_m", "cuerpo_f", "hm", "hf",
    "npc_goblin", "npc_esqueleto", "npc_orco", "npc_minotauro", "npc_balrog",
}
CLASES_DEL_CONSUMIDOR = {"guerrero", "guerrero_f", "explorador", "explorador_f", "mago", "mago_f"}
MATERIALES = set(contrato.MATERIALS.values())
SLOTS = set(contrato.SLOTS.values())

fallos: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        fallos.append(msg)


def ruta_glb(rel: str) -> pathlib.Path:
    # El contrato usa rutas del bundle (`modelos/...`); en el taller viven en la raíz.
    return LAB / rel.removeprefix("modelos/")


def main() -> int:
    c = contrato.generar()

    check(c.get("schema") == 1, "schema debe ser 1")
    check(c.get("format") == "glTF-2.0", "format debe ser glTF-2.0")
    check(c.get("units") == "forja", "units debe ser forja")
    check(isinstance(c.get("version"), str) and c["version"], "version ausente")
    check(set(c.get("bases", {})) == BASES_ESPERADAS, f"bases: {sorted(c.get('bases', {}))}")

    for base_id, base in sorted(c.get("bases", {}).items()):
        source = LAB / f"{base_id}.joints.json"
        check(source.exists(), f"{base_id}: falta {source.name}")
        if not source.exists():
            continue
        raw = json.loads(source.read_text(encoding="utf-8"))
        z = raw.get("z", {})
        for es, en in contrato.JOINTS.items():
            if es == "torso_rot":
                continue
            check(en in base["joints"], f"{base_id}: falta joint {en}")
            if en in base["joints"]:
                check(base["joints"][en] == z.get(es), f"{base_id}: {en} != {es} ({base['joints'][en]} != {z.get(es)})")
        check(base.get("shoulder_x") == raw.get("hombro_x"), f"{base_id}: shoulder_x")
        check(base.get("hip_x") == raw.get("cadera_x"), f"{base_id}: hip_x")
        if "genero" in raw:
            check(base.get("gender") == raw["genero"], f"{base_id}: gender")
        check(ruta_glb(base["glb"]).exists(), f"{base_id}: falta {base['glb']}")
        for es, en in (("pelo", "hair"), ("nariz", "nose"), ("boca", "mouth")):
            if es in raw:
                check(base.get("variants", {}).get(en) == raw[es], f"{base_id}: variante {en}")

    items = c.get("items", {})
    check(len(items) == 24, f"items: {len(items)} != 24")
    for item_id, item in sorted(items.items()):
        check(item.get("slot") in SLOTS, f"{item_id}: slot {item.get('slot')!r}")
        check(item.get("material") in MATERIALES, f"{item_id}: material {item.get('material')!r}")
        for g in ("m", "f"):
            rel = item.get("glb", {}).get(g)
            check(bool(rel) and ruta_glb(rel).exists(), f"{item_id}: falta glb {g}")
            manifiesto = json.loads((LAB / "items" / g / "items.json").read_text(encoding="utf-8"))
            check(item_id in manifiesto, f"{item_id}: no está en el manifiesto {g}")

    # Determinismo: dos generaciones seguidas, mismo JSON.
    a = json.dumps(contrato.generar(), sort_keys=True)
    b = json.dumps(contrato.generar(), sort_keys=True)
    check(a == b, "el contrato no es determinista")

    # Independencia: ningún nombre de clase del consumidor.
    texto = json.dumps(c, ensure_ascii=False)
    for clase in CLASES_DEL_CONSUMIDOR:
        check(f'"{clase}"' not in texto, f"aparece la clase del consumidor {clase}")

    # Perfil de demostración: usa bases del contrato y no clases del consumidor.
    demo_path = LAB / "demo" / "perfil-demo.json"
    check(demo_path.exists(), "falta demo/perfil-demo.json")
    if demo_path.exists():
        demo = json.loads(demo_path.read_text(encoding="utf-8"))
        for nombre, ficha in demo.get("characters", {}).items():
            check(ficha.get("base") in c["bases"], f"demo {nombre}: base {ficha.get('base')!r}")
            for clase in CLASES_DEL_CONSUMIDOR:
                check(clase not in json.dumps(ficha, ensure_ascii=False), f"demo {nombre}: clase {clase}")
        for g in ("m", "f"):
            check(g in demo.get("bodies", {}), f"demo: falta cuerpo {g}")

    if fallos:
        print(f"[contrato] FALLAN {len(fallos)} comprobaciones:")
        for f in fallos[:20]:
            print("  -", f)
        if len(fallos) > 20:
            print(f"  ... y {len(fallos) - 20} más")
        return 1

    print(f"[contrato] OK: {len(c['bases'])} bases, {len(c['items'])} items, "
          f"{len(c.get('poses', {}))} poses; demo válida")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
