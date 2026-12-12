"""medir.py — lo que se puede medir de un personaje, en números.

No dice "se ve mejor": mide proporciones, simetría, validez y encaje del equipo
sobre las mismas piezas que exporta la forja, y devuelve un JSON comparable
entre iteraciones.

    python3 medir.py                 # todos los personajes del banco
    python3 medir.py --quien hf      # uno
    python3 medir.py --items f       # encaje del equipo sobre el cuerpo f

El formato `.forma` lo evalúa forma-3d, que ya devuelve por pieza: vértices,
bbox, volumen, watertight y genus. Aquí solo se derivan ratios.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
# `forma` 0.4.6 (Sculta) es el compilador fijado; `npx forma-3d` queda como
# respaldo si no está instalado. El taller no debe depender de una versión
# flotante: FORMA_BIN permite fijarla.
FORMA_BIN = os.environ.get("FORMA_BIN") or shutil.which("forma")
FORMA3D = ([FORMA_BIN] if FORMA_BIN else ["npx", "-y", "forma-3d"]) + ["eval", "--scene", "--json"]

# alto de referencia del rig en mm (coronilla): sirve para ratios adimensionales
ALTO_RIG = 26.7


def evaluar(ruta: Path) -> dict:
    """Piezas del .forma con su bbox y su validez."""
    if not ruta.exists():
        return {}
    # sin --out solo mide: no escribe ficheros (con /dev/null rechaza la extensión)
    r = subprocess.run(FORMA3D + [str(ruta)],
                       capture_output=True, text=True, cwd=str(LAB))
    try:
        datos = json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"_error": (r.stdout or r.stderr)[:200]}
    return datos.get("parts", {})


def caja(p: dict):
    if not p or "bbox_min" not in p:
        return None
    return p["bbox_min"], p["bbox_max"]


def alto_de(piezas: dict) -> float:
    altos = [p["bbox_max"][2] - p["bbox_min"][2] for p in piezas.values()
             if "bbox_min" in p]
    return max(altos) if altos else 0.0


def resumen(piezas: dict) -> dict:
    """Ratios del cuerpo: cuántas cabezas mide, qué ancho tienen hombros y
    cadera, y si izquierda y derecha son gemelas."""
    if not piezas:
        return {}
    craneo = caja(piezas.get("craneo"))
    alto = max((p["bbox_max"][2] for p in piezas.values() if "bbox_min" in p), default=0)
    suelo = min((p["bbox_min"][2] for p in piezas.values() if "bbox_min" in p), default=0)
    alto_cuerpo = alto - suelo
    alto_cabeza = (craneo[1][2] - craneo[0][2]) if craneo else 0

    # Envergadura: de la punta de un brazo a la otra, y de cadera a cadera.
    # Las piezas de miembro son uparm_l/r, thigh_l/r, shin_l/r, foot_l/r.
    def envergadura(patron: str) -> float:
        l, r = piezas.get(patron + "_l"), piezas.get(patron + "_r")
        if not l or not r or "bbox_min" not in l or "bbox_min" not in r:
            return 0.0
        return r["bbox_max"][0] - l["bbox_min"][0]

    hombros_ancho = envergadura("uparm")
    cadera_ancho = envergadura("thigh")
    # piernas y brazos, en fracción del alto: lo que de verdad define la silueta
    brazo_mm = 0.0
    codo = piezas.get("forearm_l")
    hombro = piezas.get("uparm_l")
    if codo and hombro and "bbox_min" in codo and "bbox_min" in hombro:
        brazo_mm = hombro["bbox_max"][2] - codo["bbox_min"][2]
    pierna_mm = 0.0
    muslo = piezas.get("thigh_l")
    if muslo and "bbox_min" in muslo:
        pierna_mm = muslo["bbox_max"][2] - min(
            [q["bbox_min"][2] for n, q in piezas.items() if n.startswith("foot")] or [0])

    # simetría: cada pieza _l debe tener su _r con el mismo tamaño
    asimetrias = []
    for nombre, p in piezas.items():
        if not nombre.endswith("_l"):
            continue
        gemela = piezas.get(nombre[:-2] + "_r")
        if not gemela:
            asimetrias.append([nombre, "sin gemela"])
            continue
        a, b = caja(p), caja(gemela)
        if not a or not b:
            continue
        da = [round(a[1][i] - a[0][i], 2) for i in range(3)]
        db = [round(b[1][i] - b[0][i], 2) for i in range(3)]
        if any(abs(x - y) > 0.05 for x, y in zip(da, db)):
            asimetrias.append([nombre, da, db])

    # ¿La cabeza flota? Hueco entre lo alto del cuello y la barbilla, y entre
    # el cráneo y el pelo. Positivo = hay aire donde no debe haberlo.
    def alto_de_pieza(prefijo):
        zs = [(p["bbox_min"][2], p["bbox_max"][2]) for n, p in piezas.items()
              if n.startswith(prefijo) and "bbox_min" in p]
        return (min(z[0] for z in zs), max(z[1] for z in zs)) if zs else (0, 0)

    cuello_z = alto_de_pieza("cuello")
    craneo_z = alto_de_pieza("craneo")
    pelo_z = alto_de_pieza("pelo")
    hueco_cuello = round(craneo_z[0] - cuello_z[1], 2) if cuello_z[1] else None
    hueco_pelo = round(pelo_z[0] - craneo_z[1], 2) if pelo_z[1] and craneo_z[1] else None

    invalidas = [n for n, p in piezas.items() if p.get("watertight") is False]
    no_manifiestas = [n for n, p in piezas.items() if p.get("non_manifold_edges", 0) > 0]

    return {
        "alto_mm": round(alto_cuerpo, 1),
        "alto_cabeza_mm": round(alto_cabeza, 1),
        "cabezas": round(alto_cuerpo / alto_cabeza, 2) if alto_cabeza else 0,
        "hombros_mm": round(hombros_ancho, 1),
        "hombros_en_cabezas": round(hombros_ancho / alto_cabeza, 2) if alto_cabeza else 0,
        "cadera_mm": round(cadera_ancho, 1),
        "brazo_pct": round(100 * brazo_mm / alto_cuerpo, 1) if alto_cuerpo else 0,
        "pierna_pct": round(100 * pierna_mm / alto_cuerpo, 1) if alto_cuerpo else 0,
        "asimetrias": asimetrias[:8],
        "piezas_sin_sellar": invalidas,
        "piezas_no_manifiestas": no_manifiestas,
        "cuello_cabezas": (round((cuello_z[1] - cuello_z[0]) / (craneo_z[1] - craneo_z[0]), 2)
                           if cuello_z[1] and craneo_z[1] > craneo_z[0] else None),
        "piernas_pct": round(100 * 13.9 / alto_cuerpo, 1) if alto_cuerpo else 0,
        "hueco_cuello": hueco_cuello,
        "hueco_pelo": hueco_pelo,
        "piezas": len(piezas),
    }


def encaje(glb_body: str, genero: str) -> dict:
    """Encaje de cada item sobre el cuerpo: distancia mínima de la pieza a la
    superficie del cuerpo, medida en bbox (aproximación honesta: dice si flota
    o si está enterrada, no la penetración exacta)."""
    cuerpo = evaluar(LAB / f"{glb_body}.forma")
    carpeta = LAB / "items" / genero
    manifiesto = carpeta / "items.json"
    if not manifiesto.exists():
        return {}
    salida = {}
    for ident in json.loads(manifiesto.read_text(encoding="utf-8")):
        piezas = evaluar(carpeta / f"{ident}.forma")
        if not piezas:
            continue
        c_item = [caja(p) for p in piezas.values() if caja(p)]
        if not c_item:
            continue
        lo = [min(c[0][i] for c in c_item) for i in range(3)]
        hi = [max(c[1][i] for c in c_item) for i in range(3)]
        # hueco vertical y lateral hasta la caja del cuerpo
        c_lo = [min(p["bbox_min"][i] for p in cuerpo.values() if "bbox_min" in p) for i in range(3)]
        c_hi = [max(p["bbox_max"][i] for p in cuerpo.values() if "bbox_max" in p) for i in range(3)]
        hueco = [round(max(0.0, c_lo[i] - hi[i], lo[i] - c_hi[i]), 2) for i in range(3)]
        dentro = all(c_lo[i] <= lo[i] and hi[i] <= c_hi[i] for i in range(3))
        salida[ident] = {
            "bbox": [round(v, 1) for v in lo + hi],
            "hueco_xyz": hueco,
            "flota": sum(hueco),
            "dentro": dentro,
            "cuello_cabezas": (round((cuello_z[1] - cuello_z[0]) / (craneo_z[1] - craneo_z[0]), 2)
                           if cuello_z[1] and craneo_z[1] > craneo_z[0] else None),
        "piernas_pct": round(100 * 13.9 / alto_cuerpo, 1) if alto_cuerpo else 0,
        "hueco_cuello": hueco_cuello,
        "hueco_pelo": hueco_pelo,
        "piezas": len(piezas),
            "sin_sellar": [n for n, p in piezas.items() if p.get("watertight") is False],
        }
    return salida


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quien", default=None, help="hm, hf, gob, esq, orc, min, bal")
    ap.add_argument("--items", default=None, help="mide el encaje del equipo en m o f")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    quiene = [args.quien] if args.quien else [
        "hm", "hf", "npc_goblin", "npc_esqueleto", "npc_orco", "npc_minotauro", "npc_balrog"]
    salida = {}
    for q in quiene:
        piezas = evaluar(LAB / f"{q}.forma")
        if not piezas:
            continue
        salida[q] = resumen(piezas)
    if args.items:
        salida["encaje_" + args.items] = encaje("cuerpo_f" if args.items == "f" else "cuerpo_m", args.items)

    texto = json.dumps(salida, ensure_ascii=False, indent=1)
    if args.json:
        print(texto)
    else:
        for q, m in salida.items():
            if q.startswith("encaje_"):
                print(f"\n== encaje {q} ==")
                for ident, d in m.items():
                    marca = " FLOTA" if d["flota"] > 0.0 else (" ENTERRADA" if d["dentro"] else "")
                    print(f"  {ident:18} flota={d['flota']:6.2f} hueco={d['hueco_xyz']}{marca}")
                continue
            print(f"{q:4} alto={m.get('alto_mm')} cab={m.get('alto_cabeza_mm')} "
                  f"brazo={m.get('brazo_pct')}% pierna={m.get('pierna_pct')}% "
                  f"cabezas={m.get('cabezas')} hombros={m.get('hombros_mm')} "
                  f"({m.get('hombros_en_cabezas')} cab) cadera={m.get('cadera_mm')} "
                  f"asimetrias={len(m.get('asimetrias', []))} "
                  f"sin_sellar={len(m.get('piezas_sin_sellar', []))} "
                  f"cuello={m.get('cuello_cabezas')}cab hueco_cuello={m.get('hueco_cuello')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
