"""Esquema de las perillas de la forja y regeneración medida de una pieza.

Es la base del editor de parámetros (`/banco?modo=parametros`): qué perillas
existen, qué eje mueve cada una, hasta dónde se pueden mover y qué se mide al
regenerar.

Decisiones que están aquí y no en la UI:

- **La forja se ejecuta en subproceso.** `forja.py` actualiza `ESTILO` a nivel
  de módulo (`ESTILO.update(spec['estilo'])`) y no lo resetea; importarlo en el
  servidor haría que un preview contaminara el siguiente. Un subproceso por
  preview cuesta ~60 ms y quita el problema de raíz.
- **`talle`, `muslo` y `brazo` están inertes.** Se aceptan (están en
  `params.json` y en `BASE`/`ESTILO`) pero `forja.py` no los lee: se marcan
  `activo: False` para que el formulario no los venda como perillas vivas.
- **Las vistas son las del compilador.** `forma render` no tiene `side`: la
  vista lateral del editor es `left`.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent
PARAMS = LAB / "params.json"
PY = sys.executable

if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

import compilador  # noqa: E402

VISTAS = ("front", "top", "left")

# nombre → (grupo, eje, defecto, descripción, fuente, activo)
# Las descripciones se derivan del uso real en `forja.py`; la fuente es la línea.
ESQUEMA: tuple[dict, ...] = (
    # --- cuerpo: silueta del torso (loft de 8 anillos de 16 puntos) ---
    dict(nombre="hombros", grupo="cuerpo", eje="radio X", defecto=3.62,
         descripcion="Ancho de hombros: semieje X del anillo 6 del torso (el más ancho). También coloca el arranque de los brazos.",
         fuente="forja.py:416, forja.py:471", activo=True),
    dict(nombre="cadera", grupo="cuerpo", eje="radio X", defecto=3.12,
         descripcion="Ancho de cadera: semieje X del anillo inferior del torso.",
         fuente="forja.py:411", activo=True),
    dict(nombre="cintura", grupo="cuerpo", eje="radio X", defecto=3.05,
         descripcion="Ancho de cintura: semieje X de los anillos centrales del torso.",
         fuente="forja.py:412-413", activo=True),
    dict(nombre="pecho", grupo="cuerpo", eje="radio Y", defecto=2.46,
         descripcion="Profundidad (adelante-atrás) del torso: semieje Y de todos los anillos. El cuerpo es más plano que ancho.",
         fuente="forja.py:411-418", activo=True),
    dict(nombre="cuello", grupo="cuerpo", eje="radio X", defecto=1.40,
         descripcion="Radio del cuello: cierra el anillo superior del torso (×1,55 en X, ×1,35 en Y) y fija dónde apoya la barbilla.",
         fuente="forja.py:418, forja.py:109", activo=True),
    dict(nombre="mandibula", grupo="cuerpo", eje="multiplicador", defecto=1.06,
         descripcion="Ancho de la mandíbula en la cara.",
         fuente="forja.py:162", activo=True),
    dict(nombre="cabeza", grupo="cuerpo", eje="multiplicador", defecto=1.00,
         descripcion="Tamaño del cráneo (se multiplica con `estilo.cabeza`).",
         fuente="forja.py:154", activo=True),
    dict(nombre="talle", grupo="cuerpo", eje="multiplicador", defecto=1.00,
         descripcion="Sin efecto: `forja.py` lo acepta pero no lo lee.",
         fuente="forja.py:19 (solo el valor por defecto)", activo=False),
    # --- estilo: acabado de las articulaciones y la cabeza ---
    dict(nombre="rotula", grupo="estilo", eje="multiplicador", defecto=1.03,
         descripcion="Cuánto sobresale la esfera de la articulación sobre el hueso (1,03 = continuo; sube, y la rodilla se abomba).",
         fuente="forja.py:41, forja.py:517-521", activo=True),
    dict(nombre="tapa", grupo="estilo", eje="multiplicador", defecto=1.00,
         descripcion="Afilado del extremo del miembro dentro de la rótula (1,0 = sin escalón).",
         fuente="forja.py:42, forja.py:458-474", activo=True),
    dict(nombre="cabeza", grupo="estilo", eje="multiplicador", defecto=1.00,
         descripcion="Multiplica el cráneo sobre el tamaño de cuerpo (1,10 = cabeza de anime).",
         fuente="forja.py:43, forja.py:154", activo=True),
    dict(nombre="cuello", grupo="estilo", eje="multiplicador", defecto=0.78,
         descripcion="Grosor del cuello por separado del torso (0,78 = cuello fino).",
         fuente="forja.py:44, forja.py:450-451", activo=True),
    dict(nombre="muslo", grupo="estilo", eje="multiplicador", defecto=0.82,
         descripcion="Sin efecto: `forja.py` lo acepta pero no lo lee.",
         fuente="params.json (no aparece en forja.py)", activo=False),
    dict(nombre="brazo", grupo="estilo", eje="multiplicador", defecto=1.00,
         descripcion="Sin efecto: `forja.py` lo acepta pero no lo lee.",
         fuente="params.json (no aparece en forja.py)", activo=False),
)

# Envolvente de los perfiles conocidos (BASE, m, f) con ±20 % de margen.
_RANGOS = {
    ("cuerpo", "hombros"): (2.95, 4.15),
    ("cuerpo", "cadera"): (3.12, 3.85),
    ("cuerpo", "cintura"): (2.10, 3.05),
    ("cuerpo", "pecho"): (2.02, 2.46),
    ("cuerpo", "cuello"): (1.12, 1.40),
    ("cuerpo", "mandibula"): (0.90, 1.06),
    ("cuerpo", "cabeza"): (0.97, 1.00),
    ("cuerpo", "talle"): (1.00, 1.00),
    ("estilo", "rotula"): (1.03, 1.03),
    ("estilo", "tapa"): (1.00, 1.00),
    ("estilo", "cabeza"): (1.00, 1.00),
    ("estilo", "cuello"): (0.78, 0.78),
    ("estilo", "muslo"): (0.82, 0.82),
    ("estilo", "brazo"): (1.00, 1.00),
}
MARGEN = 0.20


def esquema() -> list[dict]:
    """Las 14 perillas con eje, defecto, rango (±20 % de los perfiles) y estado."""
    salida = []
    for p in ESQUEMA:
        lo, hi = _RANGOS[(p["grupo"], p["nombre"])]
        salida.append(
            {
                **copy.deepcopy(p),
                "clave": f"{p['grupo']}.{p['nombre']}",
                "defecto": p["defecto"],
                "rango": [round(lo * (1 - MARGEN), 3), round(hi * (1 + MARGEN), 3)],
            }
        )
    return salida


def leer(ruta: str | pathlib.Path | None = None) -> dict:
    """Las 14 perillas de `params.json`, con `cuerpo` y `estilo` normalizados."""
    datos = json.loads(pathlib.Path(ruta or PARAMS).read_text())
    return {
        "cuerpo": {p["nombre"]: float(datos.get("cuerpo", {}).get(p["nombre"], p["defecto"]))
                   for p in ESQUEMA if p["grupo"] == "cuerpo"},
        "estilo": {p["nombre"]: float(datos.get("estilo", {}).get(p["nombre"], p["defecto"]))
                   for p in ESQUEMA if p["grupo"] == "estilo"},
    }


def validar(datos: dict) -> list[str]:
    """Errores de un borrador completo; vacío si se puede guardar."""
    errores: list[str] = []
    for p in esquema():
        grupo = datos.get(p["grupo"])
        if not isinstance(grupo, dict):
            errores.append(f"falta el grupo {p['grupo']}")
            break
        if p["nombre"] not in grupo:
            errores.append(f"falta {p['clave']}")
            continue
        try:
            v = float(grupo[p["nombre"]])
        except (TypeError, ValueError):
            errores.append(f"{p['clave']} no es un número: {grupo[p['nombre']]!r}")
            continue
        lo, hi = p["rango"]
        if not lo <= v <= hi:
            errores.append(f"{p['clave']}={v} fuera de rango [{lo}, {hi}]")
    return errores


def guardar(datos: dict, ruta: str | pathlib.Path | None = None) -> pathlib.Path:
    """Escribe `params.json` de forma atómica, conservando las claves de cara."""
    errores = validar(datos)
    if errores:
        raise ValueError("; ".join(errores))
    ruta = pathlib.Path(ruta or PARAMS)
    actual = json.loads(ruta.read_text()) if ruta.exists() else {}
    actual["genero"] = actual.get("genero", "m")
    actual["cuerpo"] = {**actual.get("cuerpo", {}), **datos["cuerpo"]}
    actual["estilo"] = {**actual.get("estilo", {}), **datos["estilo"]}
    actual.setdefault("cara", {"pelo": "corto", "nariz": "recta", "boca": "neutra", "ojos": "marron"})
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(actual, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, ruta)
    return ruta


def regenerar(datos: dict, destino: str | pathlib.Path, genero: str = "m") -> dict:
    """Forja en subproceso, mide con `forma eval --strict` y pinta las 3 vistas."""
    destino = pathlib.Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    spec = destino.with_suffix(".spec.json")
    spec.write_text(json.dumps({"genero": genero, **datos}))
    r = subprocess.run(
        [PY, "forja.py", "--genero", genero, "--spec", str(spec), "--salida", str(destino)],
        cwd=str(LAB), capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"la forja falló: {(r.stderr or r.stdout).strip()[-400:]}")
    forma = destino.with_suffix(".forma")
    ev = subprocess.run(
        compilador.comando("eval", "--json", "--strict", str(forma)),
        capture_output=True, text=True,
    )
    try:
        d = json.loads(ev.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"eval sin JSON: {(ev.stderr or ev.stdout).strip()[-400:]}")
    medidas = {
        nombre: {
            "volumen": round(p["signed_volume"], 3),
            "size": [round(x, 3) for x in p["size"]],
            "watertight": p["watertight"],
            "genus": p["genus"],
            "verts": p["verts"],
        }
        for nombre, p in (d.get("parts") or {}).items()
    }
    vistas = {}
    for v in VISTAS:
        out = destino.with_name(f"{destino.name}-{v}.png")
        subprocess.run(
            compilador.comando("render", "--view", v, "--size", "512", "--out", str(out), str(forma)),
            capture_output=True, text=True,
        )
        if out.exists():
            vistas[v] = str(out)
    return {
        "forma": str(forma),
        "medidas": medidas,
        "vistas": vistas,
        "watertight": all(m["watertight"] for m in medidas.values()) if medidas else False,
    }


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Esquema y preview de las perillas de la forja.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("esquema", help="las 14 perillas con eje, rango y estado")
    p = sub.add_parser("preview", help="regenera con los valores actuales y mide")
    p.add_argument("--destino", default=None)
    args = ap.parse_args(argv)

    if args.cmd == "esquema":
        print(json.dumps(esquema(), ensure_ascii=False, indent=1))
        return 0
    destino = args.destino or str(pathlib.Path(tempfile.mkdtemp()) / "preview")
    print(json.dumps(regenerar(leer(), destino), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
