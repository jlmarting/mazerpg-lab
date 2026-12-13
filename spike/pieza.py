"""Spike «parámetros vs Sculta-Pipe»: arnés de medida de una pieza `.forma`.

Mide un candidato contra el torso de referencia con las mismas cifras para
las tres vías (parámetros, Pipe a mano, Pipe con GBNF + MCP).

Decisiones de medida (rulings del plan, `20261213b`):

1. El render **autoencuadra** por bbox, así que la IoU se calcula sobre
   siluetas normalizadas por altura: mide *forma*, no escala. La escala la
   miden `volumen` y `size`.
2. El PNG de `forma render` es RGB sin alpha y con fondo en gradiente: la
   silueta sale por umbral contra el fondo de cada fila.
3. Las unidades son «forja» (`contrato.py`: `UNITS = "forja"`); no se pasa
   `--unit` a nada.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

from PIL import Image

SPIKE = pathlib.Path(__file__).resolve().parent
LAB = SPIKE.parent
REF = SPIKE / "ref" / "torso.forma"

# Suma |ΔR|+|ΔG|+|ΔB| (máx. 765) frente al fondo de la fila.
UMBRAL = 18
VISTAS = ("front", "top")
TAM = 512

if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

import compilador  # noqa: E402  (resuelve SCULTA_BIN/FORMA_BIN/sculta/forma)


def _correr(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        compilador.comando(*args), capture_output=True, text=True, check=False
    )


def eval_json(ruta: str | pathlib.Path) -> dict:
    """`forma eval --json --strict`: por pieza, volumen, bbox, agua y genus."""
    p = _correr("eval", "--json", "--strict", str(ruta))
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        cola = (p.stderr or p.stdout or "").strip()[-400:]
        return {"ok": False, "parts": {}, "warnings": [cola], "exit": p.returncode}


def medir(ruta: str | pathlib.Path, pieza: str | None = None) -> dict:
    """Cifras de una fuente `.forma` completa o de una pieza suya."""
    ruta = pathlib.Path(ruta)
    d = eval_json(ruta)
    parts = d.get("parts") or {}
    nombres = list(parts)
    if not parts:
        return {
            "fuente": str(ruta), "piezas": [], "pieza": pieza, "volumen": None,
            "size": None, "bbox_min": None, "bbox_max": None, "watertight": False,
            "genus": None, "verts": 0, "ok_strict": False,
            "error": (d.get("warnings") or ["sin partes"])[0],
        }
    if pieza is not None:
        if pieza not in parts:
            raise KeyError(f"{ruta.name}: no hay pieza {pieza!r} (hay {nombres})")
        elegidas = [parts[pieza]]
    else:
        elegidas = [parts[n] for n in nombres]
    bmin = [min(p["bbox_min"][i] for p in elegidas) for i in range(3)]
    bmax = [max(p["bbox_max"][i] for p in elegidas) for i in range(3)]
    return {
        "fuente": str(ruta),
        "piezas": nombres,
        "pieza": pieza,
        "volumen": sum(p["signed_volume"] for p in elegidas),
        "size": [bmax[i] - bmin[i] for i in range(3)],
        "bbox_min": bmin,
        "bbox_max": bmax,
        "watertight": all(p["watertight"] for p in elegidas),
        "genus": sum(p["genus"] for p in elegidas),
        "verts": sum(p["verts"] for p in elegidas),
        "ok_strict": bool(d.get("ok")) and not d.get("warnings"),
    }


def render(
    ruta: str | pathlib.Path,
    out: str | pathlib.Path,
    view: str = "front",
    tam: int = TAM,
) -> pathlib.Path:
    """Renderiza una vista a PNG (RGB, autoencuadrado) y devuelve la ruta."""
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    p = _correr("render", "--view", view, "--size", str(tam), "--out", str(out), str(ruta))
    if not out.exists():
        raise RuntimeError(f"render falló ({p.returncode}): {(p.stderr or p.stdout)[-300:]}")
    return out


def _fondo(px, y: int, w: int) -> tuple[int, int, int]:
    """Color de fondo de la fila `y`, muestreado en los bordes."""
    muestras = [px[x, y] for x in (0, 1, 2, w - 3, w - 2, w - 1)]
    return tuple(sorted(m[i] for m in muestras)[len(muestras) // 2] for i in range(3))


def mascara(png: str | pathlib.Path) -> Image.Image:
    """Silueta en L (255 = pieza) por umbral contra el fondo de cada fila."""
    im = Image.open(png).convert("RGB")
    px = im.load()
    w, h = im.size
    m = Image.new("L", (w, h), 0)
    mp = m.load()
    for y in range(h):
        r0, g0, b0 = _fondo(px, y, w)
        for x in range(w):
            r, g, b = px[x, y]
            if abs(r - r0) + abs(g - g0) + abs(b - b0) > UMBRAL:
                mp[x, y] = 255
    return m


def iou(png_a: str | pathlib.Path, png_b: str | pathlib.Path) -> float:
    """IoU de siluetas: escala uniforme por altura y centro alineado."""
    ca = _recorte(mascara(png_a))
    cb = _recorte(mascara(png_b))
    if ca is None or cb is None:
        return 0.0
    s = ca.height / cb.height
    cb = cb.resize((max(1, round(cb.width * s)), ca.height), Image.NEAREST)
    ancho, alto = max(ca.width, cb.width), ca.height
    ia = Image.new("L", (ancho, alto), 0)
    ia.paste(ca, ((ancho - ca.width) // 2, 0))
    ib = Image.new("L", (ancho, alto), 0)
    ib.paste(cb, ((ancho - cb.width) // 2, 0))
    inter = union = 0
    for pa, pb in zip(ia.getdata(), ib.getdata()):
        a, b = pa > 127, pb > 127
        if a and b:
            inter += 1
        if a or b:
            union += 1
    return inter / union if union else 0.0


def _recorte(m: Image.Image) -> Image.Image | None:
    caja = m.getbbox()
    return m.crop(caja) if caja else None


def extraer(nombre: str, fuente: str | pathlib.Path | None = None) -> str:
    """Extrae una línea de pieza (`nombre = …`) de una fuente `.forma`."""
    fuente = pathlib.Path(fuente) if fuente else LAB / "hm.forma"
    m = re.search(rf"^{re.escape(nombre)}\s*=\s*(.+)$", fuente.read_text(), re.M)
    if not m:
        raise KeyError(f"{fuente.name}: no hay línea {nombre} = …")
    return f"{nombre} = {m.group(1).strip()}\n"


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Mide una pieza .forma contra el torso de referencia.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("medir", help="cifras de una fuente o de una pieza suya")
    p.add_argument("ruta")
    p.add_argument("--pieza", default=None)
    p.add_argument("--json", action="store_true")
    sub.add_parser("ref", help="regenera spike/ref/torso.forma desde hm.forma")
    args = ap.parse_args(argv)

    if args.cmd == "ref":
        REF.parent.mkdir(parents=True, exist_ok=True)
        REF.write_text(extraer("torso"))
        print(f"escrito {REF.relative_to(LAB)}")
        return 0

    m = medir(args.ruta, args.pieza)
    if args.json:
        print(json.dumps(m, ensure_ascii=False))
    else:
        vol = m["volumen"]
        print(f"{pathlib.Path(m['fuente']).name}: piezas={m['piezas']}")
        print(f"  vol={vol} wt={m['watertight']} genus={m['genus']} verts={m['verts']}")
        print(f"  bbox={m['bbox_min']}..{m['bbox_max']} size={m['size']}")
    return 0 if m["ok_strict"] else 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
