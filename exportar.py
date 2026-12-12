#!/usr/bin/env python3
"""Exporta el bundle del taller (F2).

    python3 exportar.py --out dist/personajes/0.1.0
    python3 exportar.py --out /tmp/bundle --no-transform

El bundle es lo único que cruza al consumidor:
  personajes.json
  modelos/*.glb
  items/<g>/*.glb + items.json + items/items.json (combinado)
  SHA256SUMS

Valida cada GLB con `gltf-validator` y, salvo `--no-transform`, aplica
`gltf-transform prune + dedup` a la copia del bundle. El taller no escribe
en el repo del consumidor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

import contrato

LAB = pathlib.Path(__file__).resolve().parent
BIN = LAB / "node_modules" / ".bin" / "gltf-transform"
VALIDAR = LAB / "scripts" / "validar_glb.mjs"


def sha256(ruta: pathlib.Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def transformar(origen: pathlib.Path, destino: pathlib.Path) -> None:
    """prune + dedup deterministas; no toca la fuente del taller."""
    if not BIN.exists():
        raise SystemExit(f"falta {BIN}; ejecuta `npm install` en el taller")
    temporal = destino.with_suffix(".prune.glb")
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(BIN), "prune", str(origen), str(temporal)], check=True,
                   capture_output=True, text=True)
    subprocess.run([str(BIN), "dedup", str(temporal), str(destino)], check=True,
                   capture_output=True, text=True)
    temporal.unlink(missing_ok=True)


def validar(bundle: pathlib.Path) -> None:
    subprocess.run(["node", str(VALIDAR), "--dir", str(bundle)], check=True,
                   cwd=LAB)


def combinado_items(bundle: pathlib.Path) -> None:
    """Manifiesto combinado para el visor de items (24 entradas, no 20)."""
    tablas = {}
    for g in ("m", "f"):
        ruta = LAB / "items" / g / "items.json"
        tablas[g] = json.loads(ruta.read_text(encoding="utf-8"))
    ids = sorted(set(tablas["m"]) | set(tablas["f"]))
    combinado = {}
    for ident in ids:
        datos = tablas["m"].get(ident) or tablas["f"][ident]
        combinado[ident] = {
            "genero": datos.get("genero", "m"),
            "glb": f"items/m/{ident}.glb",
            "piezas": datos.get("piezas", 0),
            "ranura": datos["ranura"],
        }
    destino = bundle / "items" / "items.json"
    destino.write_text(json.dumps(combinado, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8")


def escribir_checksums(bundle: pathlib.Path) -> None:
    lineas = []
    for ruta in sorted(p for p in bundle.rglob("*") if p.is_file() and p.name != "SHA256SUMS"):
        lineas.append(f"{sha256(ruta)}  {ruta.relative_to(bundle).as_posix()}")
    (bundle / "SHA256SUMS").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def exportar(destino: pathlib.Path, transformar_glb: bool, validar_glb: bool) -> None:
    if destino.exists():
        shutil.rmtree(destino)
    (destino / "modelos").mkdir(parents=True)
    (destino / "items").mkdir(parents=True)

    c = contrato.generar()
    (destino / "personajes.json").write_text(
        json.dumps(c, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for base_id, base in sorted(c["bases"].items()):
        origen = LAB / f"{base_id}.glb"
        if not origen.exists():
            raise SystemExit(f"falta {origen}")
        destino_glb = destino / base["glb"]
        if transformar_glb:
            transformar(origen, destino_glb)
        else:
            destino_glb.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origen, destino_glb)

    for g in ("m", "f"):
        carpeta = destino / "items" / g
        carpeta.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LAB / "items" / g / "items.json", carpeta / "items.json")
        for nombre in sorted((LAB / "items" / g).glob("*.glb")):
            destino_glb = carpeta / nombre.name
            if transformar_glb:
                transformar(nombre, destino_glb)
            else:
                shutil.copy2(nombre, destino_glb)

    combinado_items(destino)
    if validar_glb:
        validar(destino)
    escribir_checksums(destino)
    print(f"{destino}: {len(c['bases'])} bases, {len(c['items'])} items, "
          f"{sum(1 for _ in destino.rglob('*.glb'))} GLB")


def main() -> int:
    ap = argparse.ArgumentParser(description="Exporta el bundle de personajes del taller.")
    ap.add_argument("--out", default=str(LAB / "dist" / "personajes" / contrato.VERSION))
    ap.add_argument("--no-transform", action="store_true", help="copia sin gltf-transform")
    ap.add_argument("--no-validate", action="store_true", help="no ejecuta gltf-validator")
    args = ap.parse_args()
    exportar(pathlib.Path(args.out), not args.no_transform, not args.no_validate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
