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

# Modelos editables con este esquema (los 14 parámetros). Los NPCs usan otra
# tabla (alturas propias, piel, armas): van aparte, en `ESPECIES`.
MODELOS = {
    "hm": {"etiqueta": "Héroe", "articulo": "el", "genero": "m", "base": "hm", "archivo": "params.json"},
    "hf": {"etiqueta": "Heroína", "articulo": "la", "genero": "f", "base": "hf", "archivo": "params_hf.json"},
}
# Especies: esquema propio (alturas, perfil, aspecto). Los overrides se guardan
# en `npc/<tipo>.json` y `forja.py` los aplica encima de su dict `NPC`.
ESPECIES = {
    "goblin": {"etiqueta": "Goblin", "articulo": "el"},
    "esqueleto": {"etiqueta": "Esqueleto", "articulo": "el"},
    "orco": {"etiqueta": "Orco", "articulo": "el"},
    "minotauro": {"etiqueta": "Minotauro", "articulo": "el"},
    "balrog": {"etiqueta": "Balrog", "articulo": "el"},
}
ALTURAS = ("tobillo", "rodilla", "cadera", "cintura", "pecho", "hombro",
           "cuello", "codo", "muneca", "torso_rot")
PERFIL = ("hombros", "cadera", "cintura", "pecho", "cuello", "mandibula", "cabeza")
# Eje de cada radio del perfil (mismo criterio que los humanos).
EJE_PERFIL = {"hombros": "radio X", "cadera": "radio X", "cintura": "radio X",
              "pecho": "radio Y", "cuello": "radio X", "mandibula": "multiplicador",
              "cabeza": "multiplicador"}
# Campos que solo tiene una especie (o dos). Se editan igual que el resto:
# `tipo` decide el control; el resto son rangos alrededor del valor actual.
PARTICULARIDADES = {
    "mandibula_g": dict(etiqueta="mandíbula (gancho)", descripcion="Cuánto sobresale la mandíbula del bicho."),
    "colmillos": dict(etiqueta="colmillos", descripcion="Tamaño de los colmillos que asoman."),
    "mano": dict(etiqueta="mano", descripcion="Tamaño de la mano respecto a la humana."),
    "boca_ancho": dict(etiqueta="ancho de boca", descripcion="Cuánto se abre la boca."),
    "ojo_ancho": dict(etiqueta="ojo · ancho", descripcion="Ancho del globo ocular."),
    "ojo_alto": dict(etiqueta="ojo · alto", descripcion="Alto del globo ocular."),
    "ojo_sep": dict(etiqueta="ojo · separación", descripcion="Distancia entre ojos."),
    "ojo_iris": dict(etiqueta="iris", descripcion="Tamaño del iris."),
    "ceja": dict(etiqueta="ceja", descripcion="Grosor de la ceja."),
    "ceja_g": dict(etiqueta="ceja (gancho)", descripcion="Grosor de la ceja del bicho."),
    "cuello_ancho": dict(etiqueta="ancho de cuello", descripcion="Cuánto ensancha el cuello del bicho."),
    "sin_labios": dict(etiqueta="sin labios", tipo="bool", descripcion="Boca sin labios: solo la línea."),
    "ojo_emis": dict(etiqueta="brillo del ojo", tipo="color", descripcion="Emisivo de la cuenca: sin él, el balrog es una silueta negra."),
}
OPCIONES = {
    "pelo": ("corto", "largo", "coleta", "mohawk", "calvo"),
    "nariz": ("recta", "ganchuda", "respingona", "ancha"),
    "boca": ("neutra", "fina", "carnosa"),
    "orejas": ("normal", "punta", "ninguna"),
    "arma": ("daga", "espada", "hacha", "hacha_grande", "espada_llama", "ninguna"),
}
ESCALARES = {
    "escala": dict(minimo=0.4, maximo=1.8, paso=0.01, etiqueta="escala del personaje",
                   descripcion="Tamaño global con el que el juego lo coloca."),
    "grosor": dict(minimo=0.6, maximo=1.6, paso=0.01, etiqueta="grosor de extremidades",
                   descripcion="Multiplica brazos y piernas; 1,0 es el grosor humano."),
    "cabeza_escala": dict(minimo=0.6, maximo=2.2, paso=0.01, etiqueta="escala de cabeza",
                          descripcion="Cuántas cabezas mide el bicho (agrandarla no hunde el cuello)."),
    "ojo_r": dict(minimo=0.08, maximo=0.8, paso=0.01, etiqueta="radio del ojo",
                  descripcion="Tamaño del globo ocular."),
}
# El editor enseña la frontal grande; las otras dos acompañan.
TAM_VISTAS = {"front": 640, "top": 384, "left": 384}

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

def _valores_conocidos() -> dict[tuple[str, str], list[float]]:
    """Todas las cifras que el taller ya usa, por perilla.

    Fuentes: `forja.BASE`, cada perfil de `forja.PERFILES`, `forja.ESTILO` y el
    `params.json` en vigor. El rango del editor se calcula sobre esto: si solo
    hay una muestra, ±50 %; si hay envolvente, ±20 %.
    """
    import forja

    vals: dict[tuple[str, str], list[float]] = {}
    for nombre in ("hombros", "cadera", "cintura", "pecho", "cuello", "mandibula", "cabeza", "talle"):
        if nombre in forja.BASE:
            vals.setdefault(("cuerpo", nombre), []).append(float(forja.BASE[nombre]))
        for perfil in forja.PERFILES.values():
            if nombre in perfil:
                vals.setdefault(("cuerpo", nombre), []).append(float(perfil[nombre]))
    for nombre in ("rotula", "tapa", "cabeza", "cuello", "muslo", "brazo"):
        if nombre in forja.ESTILO:
            vals.setdefault(("estilo", nombre), []).append(float(forja.ESTILO[nombre]))
    if PARAMS.exists():
        actual = json.loads(PARAMS.read_text())
        for grupo in ("cuerpo", "estilo"):
            for nombre, v in (actual.get(grupo) or {}).items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.setdefault((grupo, nombre), []).append(float(v))
    return vals


def _rango(clave: tuple[str, str]) -> list[float]:
    vals = _valores_conocidos().get(clave) or [1.0]
    lo, hi = min(vals), max(vals)
    margen = 0.20 if hi > lo else 0.50
    return [round(lo * (1 - margen), 3), round(hi * (1 + margen), 3)]


def esquema() -> list[dict]:
    """Las 14 perillas con eje, defecto, rango (±20 % de los perfiles) y estado."""
    salida = []
    for p in ESQUEMA:
        salida.append(
            {
                **copy.deepcopy(p),
                "clave": f"{p['grupo']}.{p['nombre']}",
                "rango": _rango((p["grupo"], p["nombre"])),
            }
        )
    return salida


def _forja():
    import forja
    return forja


def completo(modelo: str = "hm") -> dict:
    """Spec completo del modelo (cuerpo con TODAS sus claves, estilo y cara).

    El editor toca 14 números; el resto (ojo_*, grosor, joroba, cara) se conserva.
    Si el modelo no tiene fichero todavía, se parte del perfil por defecto de la
    forja para ese género (comprobado: reproduce `hf.forma` byte a byte).
    """
    cfg = MODELOS[modelo]
    ruta = LAB / cfg["archivo"]
    if ruta.exists():
        return json.loads(ruta.read_text())
    f = _forja()
    cuerpo = dict(f.BASE)
    cuerpo.update(f.PERFILES[cfg["genero"]])
    return {
        "genero": cfg["genero"],
        "cuerpo": {k: float(v) for k, v in cuerpo.items() if not k.startswith("_")},
        "estilo": {k: float(v) for k, v in f.ESTILO.items()},
        "cara": {"pelo": "corto", "nariz": "recta", "boca": "neutra", "ojos": "marron"},
    }


def leer(modelo: str = "hm", ruta: str | pathlib.Path | None = None) -> dict:
    """Los 14 parámetros editables del modelo, con `cuerpo` y `estilo` normalizados."""
    datos = json.loads(pathlib.Path(ruta).read_text()) if ruta else completo(modelo)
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


def guardar(datos: dict, modelo: str = "hm", ruta: str | pathlib.Path | None = None) -> pathlib.Path:
    """Escribe el fichero del modelo de forma atómica, conservando el resto de claves."""
    errores = validar(datos)
    if errores:
        raise ValueError("; ".join(errores))
    ruta = pathlib.Path(ruta) if ruta else LAB / MODELOS[modelo]["archivo"]
    actual = completo(modelo) if not ruta.exists() else json.loads(ruta.read_text())
    actual["genero"] = MODELOS[modelo]["genero"]
    actual["genero"] = actual.get("genero", "m")
    actual["cuerpo"] = {**actual.get("cuerpo", {}), **datos["cuerpo"]}
    actual["estilo"] = {**actual.get("estilo", {}), **datos["estilo"]}
    actual.setdefault("cara", {"pelo": "corto", "nariz": "recta", "boca": "neutra", "ojos": "marron"})
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(actual, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, ruta)
    return ruta


def regenerar(datos: dict, destino: str | pathlib.Path, genero: str = "m",
              cuerpo_solo: bool = False, glb: bool = False) -> dict:
    """Forja en subproceso, mide con `forma eval --strict` y pinta las 3 vistas.

    `cuerpo_solo` sirve para el preview del editor: el equipo rígido tapa el
    torso y no deja ver el efecto de `pecho`, `hombros`, etc. Al guardar se
    cuece con equipo, que es lo que se entrega.
    """
    destino = pathlib.Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    spec = destino.with_suffix(".spec.json")
    spec.write_text(json.dumps({"genero": genero, **datos}))
    orden = [PY, "forja.py", "--genero", genero, "--spec", str(spec), "--salida", str(destino)]
    if cuerpo_solo:
        orden.append("--cuerpo-solo")
    r = subprocess.run(orden, cwd=str(LAB), capture_output=True, text=True)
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
        # `--scene`: sin él, `forma render` pinta SOLO la última pieza modificada
        # (el banco lo hace así para objetos sueltos). Aquí se quiere el
        # personaje entero, que es lo que se está editando.
        subprocess.run(
            compilador.comando("render", "--scene", "--view", v,
                               "--size", str(TAM_VISTAS.get(v, 512)),
                               "--out", str(out), str(forma)),
            capture_output=True, text=True,
        )
        if out.exists():
            vistas[v] = str(out)
    salida = {
        "forma": str(forma),
        "medidas": medidas,
        "vistas": vistas,
        "watertight": all(m["watertight"] for m in medidas.values()) if medidas else False,
    }
    if glb:
        destino_glb = destino.with_suffix(".glb")
        subprocess.run(
            compilador.comando("eval", "--scene", "--out", str(destino_glb), str(forma)),
            capture_output=True, text=True,
        )
        salida["glb"] = str(destino_glb) if destino_glb.exists() else None
    return salida


_REFS: dict[str, dict] = {}


def referencia(modelo: str = "hm") -> dict:
    """Medidas del torso por defecto de ese modelo (su punto de partida).

    Se calculan una vez por proceso: comparar la heroína contra el torso del
    héroe no significaría nada, cada modelo se mide contra sí mismo.
    """
    if modelo not in _REFS:
        out = LAB / ".preview" / f"ref-{modelo}"
        out.parent.mkdir(exist_ok=True)
        r = regenerar(completo(modelo), out, genero=MODELOS[modelo]["genero"], cuerpo_solo=True)
        t = r["medidas"]["torso"]
        _REFS[modelo] = {"volumen": round(t["volumen"], 3), "size": t["size"]}
    return _REFS[modelo]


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


# --------------------------------------------------------------- contrato único
# El servidor y la UI hablan un solo idioma: `campos(modelo)` describe los
# controles y `valores(modelo)` sus valores. Da igual que sea un humano (14
# parámetros) o un NPC (perfil + alturas + aspecto).

def _es_especie(modelo: str) -> bool:
    return modelo in ESPECIES


def _cfg_especie(tipo: str) -> dict:
    """Dict de la especie con sus overrides guardados ya aplicados."""
    f = _forja()
    base = f.NPC[tipo]
    ruta = LAB / "npc" / f"{tipo}.json"
    over = json.loads(ruta.read_text()) if ruta.exists() else {}
    return f._aplicar_overrides(base, over)


def _rangos_especie() -> dict[str, list[float]]:
    """Envolvente de todas las especies (±30 %) para perfil y escalares."""
    f = _forja()
    vals: dict[str, list[float]] = {}
    for tipo, cfg in f.NPC.items():
        for k, v in (cfg.get("perfil") or {}).items():
            vals.setdefault(f"perfil.{k}", []).append(float(v))
        for k in ESCALARES:
            if k in cfg:
                vals.setdefault(k, []).append(float(cfg[k]))
    rangos = {}
    for k, lista in vals.items():
        lo, hi = min(lista), max(lista)
        margen = 0.30 if hi > lo else 0.50
        rangos[k] = [round(lo * (1 - margen), 3), round(hi * (1 + margen), 3)]
    for k, spec in ESCALARES.items():
        rangos.setdefault(k, [spec["minimo"], spec["maximo"]])
    return rangos


def campos(modelo: str = "hm") -> list[dict]:
    """Controles que la UI tiene que pintar para este modelo."""
    if not _es_especie(modelo):
        salida = []
        for p in esquema():
            salida.append({"clave": f"{p['grupo']}.{p['nombre']}", "etiqueta": p["nombre"],
                           "grupo": p["grupo"], "nota": p["eje"], "tipo": "rango",
                           "min": p["rango"][0], "max": p["rango"][1], "step": 0.01,
                           "descripcion": p["descripcion"], "activo": p["activo"]})
        return salida

    cfg = _cfg_especie(modelo)
    rangos = _rangos_especie()
    salida = []
    for k in PERFIL:
        salida.append({"clave": f"perfil.{k}", "etiqueta": k, "grupo": "perfil",
                       "nota": EJE_PERFIL.get(k, ""), "tipo": "rango",
                       "min": rangos[f"perfil.{k}"][0], "max": rangos[f"perfil.{k}"][1],
                       "step": 0.01, "activo": True,
                       "descripcion": "Proporción de la especie (se calcula sobre todas)."})
    if cfg.get("z"):
        for k in ALTURAS:
            if k not in cfg["z"]:
                continue
            v = float(cfg["z"][k])
            salida.append({"clave": f"z.{k}", "etiqueta": k, "grupo": "alturas",
                           "nota": "altura Z", "tipo": "rango",
                           "min": round(max(0.1, v * 0.7), 2), "max": round(v * 1.3, 2),
                           "step": 0.05, "activo": True,
                           "descripcion": "Altura del hueso en unidades de forja."})
    for k, spec in ESCALARES.items():
        if k not in cfg:
            continue
        salida.append({"clave": k, "etiqueta": spec["etiqueta"], "grupo": "tamaño",
                       "nota": "×", "tipo": "rango",
                       "min": rangos[k][0], "max": rangos[k][1], "step": spec["paso"],
                       "activo": True, "descripcion": spec["descripcion"]})
    for k, spec in PARTICULARIDADES.items():
        if k not in cfg:
            continue
        tipo = spec.get("tipo", "rango")
        campo = {"clave": k, "etiqueta": spec["etiqueta"], "grupo": "particularidades",
                 "nota": {"bool": "sí/no", "color": "color"}.get(tipo, "×"),
                 "tipo": tipo, "activo": True, "descripcion": spec["descripcion"]}
        if tipo == "rango":
            v = float(cfg[k])
            campo.update(min=round(max(0.1, v * 0.4), 3), max=round(v * 1.6, 3), step=0.01)
        salida.append(campo)
    for k in ("piel", "ojos"):
        if k in cfg:
            salida.append({"clave": k, "etiqueta": k, "grupo": "aspecto", "nota": "color",
                           "tipo": "color", "activo": True,
                           "descripcion": "Color base del material."})
    for k, opciones in OPCIONES.items():
        if k in cfg:
            salida.append({"clave": k, "etiqueta": k, "grupo": "aspecto", "nota": "variante",
                           "tipo": "select", "opciones": list(opciones), "activo": True,
                           "descripcion": "Variante que sabe generar la forja."})
    return salida


def valores(modelo: str = "hm") -> dict:
    """Valor actual de cada campo, con las claves planas del contrato."""
    if not _es_especie(modelo):
        d = leer(modelo)
        salida = {}
        for grupo, sub in d.items():
            for k, v in sub.items():
                salida[f"{grupo}.{k}"] = v
        return salida
    cfg = _cfg_especie(modelo)
    salida = {}
    for k, v in (cfg.get("perfil") or {}).items():
        salida[f"perfil.{k}"] = float(v)
    for k, v in (cfg.get("z") or {}).items():
        salida[f"z.{k}"] = float(v)
    for k in ESCALARES:
        if k in cfg:
            salida[k] = float(cfg[k])
    for k in ("piel", "ojos", "ojo_emis"):
        if k in cfg:
            salida[k] = _hex(tuple(cfg[k]))
    for k, spec in PARTICULARIDADES.items():
        if k in cfg and spec.get("tipo", "rango") in ("bool", "rango"):
            salida[k] = bool(cfg[k]) if spec.get("tipo") == "bool" else float(cfg[k])
    for k in OPCIONES:
        if k in cfg:
            salida[k] = cfg[k]
    return salida


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in tuple(rgb)[:3])


def _rgb(texto: str) -> list[float]:
    t = str(texto).lstrip("#")
    if len(t) != 6:
        raise ValueError(f"color no válido: {texto!r}")
    return [round(int(t[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]


def validar_valores(modelo: str, vals: dict) -> list[str]:
    """Errores del borrador; vacío si se puede guardar."""
    errores = []
    for c in campos(modelo):
        clave = c["clave"]
        if clave not in vals:
            errores.append(f"falta {clave}")
            continue
        v = vals[clave]
        if c["tipo"] == "rango":
            try:
                n = float(v)
            except (TypeError, ValueError):
                errores.append(f"{clave} no es un número: {v!r}")
                continue
            if not c["min"] <= n <= c["max"]:
                errores.append(f"{clave}={n} fuera de rango [{c['min']}, {c['max']}]")
        elif c["tipo"] == "color":
            try:
                _rgb(v)
            except ValueError as exc:
                errores.append(str(exc))
        elif c["tipo"] == "select":
            if v not in c["opciones"]:
                errores.append(f"{clave}={v!r} no es una opción válida {c['opciones']}")
        elif c["tipo"] == "bool":
            if not isinstance(v, bool):
                errores.append(f"{clave} debe ser sí/no: {v!r}")
    extra = set(vals) - {c["clave"] for c in campos(modelo)}
    if extra:
        errores.append(f"campos desconocidos: {sorted(extra)}")
    return errores


def _overrides_de_valores(vals: dict) -> dict:
    over: dict = {"perfil": {}, "z": {}}
    for clave, v in vals.items():
        if clave.startswith("perfil."):
            over["perfil"][clave.split(".", 1)[1]] = float(v)
        elif clave.startswith("z."):
            over["z"][clave.split(".", 1)[1]] = float(v)
        elif clave in ("piel", "ojos", "ojo_emis"):
            over[clave] = _rgb(v)
        elif clave in PARTICULARIDADES:
            over[clave] = bool(v) if PARTICULARIDADES[clave].get("tipo") == "bool" else (
                v if PARTICULARIDADES[clave].get("tipo") == "color" else float(v))
        elif clave in OPCIONES:
            over[clave] = v
        elif clave in ESCALARES:
            over[clave] = float(v)
    if not over["perfil"]:
        over.pop("perfil")
    if not over["z"]:
        over.pop("z")
    return over


def _spec_humano(modelo: str, vals: dict) -> dict:
    spec = completo(modelo)
    for clave, v in vals.items():
        grupo, nombre = clave.split(".", 1)
        spec.setdefault(grupo, {})[nombre] = float(v)
    spec["genero"] = MODELOS[modelo]["genero"]
    return spec


def regenerar_modelo(modelo: str, vals: dict, destino: str | pathlib.Path, glb: bool = False) -> dict:
    """Regenera el modelo con estos valores (humano o especie) y lo mide."""
    destino = pathlib.Path(destino)
    if _es_especie(modelo):
        over = _overrides_de_valores(vals)
        ov = destino.with_suffix(".ov.json")
        ov.parent.mkdir(parents=True, exist_ok=True)
        ov.write_text(json.dumps(over))
        return _regenerar_npc(modelo, destino, glb=glb, ruta_overrides=ov)
    genero = MODELOS[modelo]["genero"]
    return regenerar(_spec_humano(modelo, vals), destino, genero=genero, cuerpo_solo=True, glb=glb)


def _regenerar_npc(tipo: str, destino: pathlib.Path, glb: bool, ruta_overrides: pathlib.Path | None) -> dict:
    destino.parent.mkdir(parents=True, exist_ok=True)
    orden = [PY, "forja.py", "--npc", tipo, "--salida", str(destino)]
    if ruta_overrides is None:
        orden.append("--sin-overrides")
    else:
        orden += ["--overrides", str(ruta_overrides)]
    r = subprocess.run(orden, cwd=str(LAB), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"la forja del NPC falló: {(r.stderr or r.stdout).strip()[-400:]}")
    forma = destino.with_suffix(".forma")
    ev = subprocess.run(compilador.comando("eval", "--json", "--strict", str(forma)),
                        capture_output=True, text=True)
    try:
        d = json.loads(ev.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"eval sin JSON: {(ev.stderr or ev.stdout).strip()[-400:]}")
    medidas = {n: {"volumen": round(p["signed_volume"], 3),
                   "size": [round(x, 3) for x in p["size"]],
                   "watertight": p["watertight"], "genus": p["genus"], "verts": p["verts"]}
               for n, p in (d.get("parts") or {}).items()}
    vistas = {}
    for v in VISTAS:
        out = destino.with_name(f"{destino.name}-{v}.png")
        subprocess.run(compilador.comando("render", "--scene", "--view", v,
                                          "--size", str(TAM_VISTAS.get(v, 512)),
                                          "--out", str(out), str(forma)),
                       capture_output=True, text=True)
        if out.exists():
            vistas[v] = str(out)
    salida = {"forma": str(forma), "medidas": medidas, "vistas": vistas,
              "watertight": all(m["watertight"] for m in medidas.values()) if medidas else False}
    if glb:
        destino_glb = destino.with_suffix(".glb")
        subprocess.run(compilador.comando("eval", "--scene", "--out", str(destino_glb), str(forma)),
                       capture_output=True, text=True)
        salida["glb"] = str(destino_glb) if destino_glb.exists() else None
    return salida


def guardar_modelo(modelo: str, vals: dict) -> pathlib.Path:
    """Escribe el fichero del modelo (params*.json o npc/<tipo>.json)."""
    errores = validar_valores(modelo, vals)
    if errores:
        raise ValueError("; ".join(errores))
    if _es_especie(modelo):
        ruta = LAB / "npc" / f"{modelo}.json"
        ruta.parent.mkdir(exist_ok=True)
        ruta.write_text(json.dumps(_overrides_de_valores(vals), indent=1, sort_keys=True))
        return ruta
    spec = _spec_humano(modelo, vals)
    ruta = LAB / MODELOS[modelo]["archivo"]
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, ruta)
    return ruta


_REFS_MODELO: dict[str, dict] = {}


def referencia_modelo(modelo: str) -> dict:
    """Medidas del torso por defecto del modelo (sin overrides en las especies)."""
    if modelo not in _REFS_MODELO:
        out = LAB / ".preview" / f"ref-{modelo}"
        out.parent.mkdir(exist_ok=True)
        if _es_especie(modelo):
            r = _regenerar_npc(modelo, out, glb=False, ruta_overrides=None)
        else:
            r = regenerar(completo(modelo), out, genero=MODELOS[modelo]["genero"], cuerpo_solo=True)
        t = r["medidas"]["torso"]
        _REFS_MODELO[modelo] = {"volumen": t["volumen"], "size": t["size"]}
    return _REFS_MODELO[modelo]
