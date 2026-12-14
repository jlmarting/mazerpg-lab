#!/usr/bin/env python3
"""servir.py — app del taller en vivo, sin dependencias.

    python3 servir.py            # http://localhost:8801
    python3 servir.py --puerto 9000

Una sola entrada: `/` (app), `/banco` (autoría y objetos), `/demo/` (bundle),
`/demo/runtime.html` (runtime), `/api/contract` y `/glb/`.
El banco conserva su recarga por SSE cuando cambia un `.glb`, `.joints.json`
o la plantilla.
"""
import argparse
import base64
import json
import math
import mimetypes
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from banco import FICHAS, ALTO_CUERPO
from agente.trabajo import Ocupado, Trabajo

LAB = Path(__file__).resolve().parent
VIGILAR = ("*.glb", "*.joints.json", "*.tpl.html")
ITEMS = ("m", "f")
# Parches de vértices del banco: patches/<genero>/<pieza>.json. Viven SOLO en el
# laboratorio; nada de esto entra en el juego.
PARCHES = LAB / "patches"
TOPE_CUERPO = 512 * 1024          # bytes de cuerpo: 5000 desplazamientos caben de sobra
TOPE_DESPLAZAMIENTOS = 5000
TOPE_PASO = 5.0                   # unidades del GLB (m): más que la pieza entera
PIEZA_OK = re.compile(r"^[a-z0-9_]{1,40}$")
# Preview del editor de parámetros: artefactos de trabajo, fuera de git.
PREVIEW = LAB / ".preview"
AGENTE = Trabajo()


def _data_uri(png: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(png.read_bytes()).decode()


def _params_cuerpo(vals: dict, r: dict, modelo: str = "hm") -> dict:
    """Respuesta común del editor: modelo, campos, valores, medidas y vistas."""
    import parametros

    modelos = [{"id": k, "etiqueta": v["etiqueta"], "articulo": v["articulo"],
                "archivo": v["archivo"]} for k, v in parametros.MODELOS.items()]
    modelos += [{"id": k, "etiqueta": v["etiqueta"], "articulo": v["articulo"],
                 "archivo": f"npc/{k}.json"} for k, v in parametros.ESPECIES.items()]
    return {
        "modelo": modelo,
        "modelos": modelos,
        "referencia": parametros.referencia_modelo(modelo),
        "campos": parametros.campos(modelo),
        "valores": vals,
        "medidas": r["medidas"],
        "watertight": r["watertight"],
        "vistas": {k: _data_uri(Path(v)) for k, v in r["vistas"].items()},
        "modelo3d": "/preview/params.glb" if r.get("glb") else None,
    }


def _cocinar(modelo: str, vals: dict) -> dict:
    """Regenera el `.forma`/`.glb` de trabajo del modelo con los valores dados."""
    import parametros

    if modelo in parametros.MODELOS:
        base = LAB / parametros.MODELOS[modelo]["base"]
    else:
        base = LAB / f"npc_{modelo}"
    r = parametros.regenerar_modelo(modelo, vals, base, glb=True)
    (LAB / f"{base.name}.spec.json").unlink(missing_ok=True)
    (LAB / f"{base.name}.ov.json").unlink(missing_ok=True)
    return r

# App unificada (F4.1): una sola entrada sirve banco/objetos, runtime, bundle y
# contrato. El estudio es la vista principal; `/banco?modo=objetos` abre el
# banco en modo objetos para editar una pieza suelta.
APP = LAB / "app"
BUNDLE_DIR = LAB / "dist" / "personajes"
RUNTIME_DIR = LAB / "runtime" / "dist"
NODE_MODULES = LAB / "node_modules"

# Mapa de módulos del banco en vivo: three y el runtime salen del repo, sin red.
IMPORTMAP = {
    "three": "/node_modules/three/build/three.module.js",
    "three/addons/": "/node_modules/three/examples/jsm/",
    "personajes-runtime": "/runtime/dist/personajes-runtime.js",
    "banco/proto": "/banco/proto.js",
    "banco/poses": "/banco/poses.js",
}


def bundle_actual() -> Path:
    versiones = sorted(p for p in BUNDLE_DIR.glob("*") if (p / "personajes.json").is_file())
    if not versiones:
        raise SystemExit("falta el bundle; ejecuta `python3 taller.py export`")
    return versiones[-1]


def _estatico(base: Path, rel: str) -> tuple[bytes, str] | None:
    """Lee un fichero bajo `base` sin permitir escapar del directorio."""
    destino = (base / rel).resolve()
    if base.resolve() not in destino.parents or not destino.is_file():
        return None
    tipo = mimetypes.guess_type(destino.name)[0] or "application/octet-stream"
    return destino.read_bytes(), tipo


def mtime(p: Path) -> int:
    """Versión de un fichero: cambia sola cuando se reexporta."""
    try:
        return int(p.stat().st_mtime * 1000)
    except OSError:
        return 0


def _item(ident: str, ranura: str, g: str, piezas: int = 0) -> dict:
    """Una pieza suelta del catálogo. El objeto NO tiene joints: la plantilla lo
    carga por su cuenta, sin Marioneta. Se emite lo que hace falta para el
    selector (género, ranura, nombre legible) y el tamaño del GLB en disco."""
    ruta = LAB / "items" / g / f"{ident}.glb"
    try:
        bytes_ = ruta.stat().st_size
    except OSError:
        bytes_ = 0
    return {"genero": g, "ranura": ranura, "nombre": ident.replace("_", " "),
            "piezas": piezas, "bytes": bytes_,
            "glb": f"/glb/items/{g}/{ident}.glb?v={mtime(ruta)}"}


def manifiestos() -> tuple[dict, dict, dict]:
    """Lo que la plantilla espera: CUERPOS, ITEMS y NPC, con URLs."""
    cuerpos, items_npcs = {}, {}
    for g in ITEMS:
        cuerpo = LAB / f"cuerpo_{g}.glb"
        joints = LAB / f"cuerpo_{g}.joints.json"
        if not cuerpo.exists():
            continue
        alto = ALTO_CUERPO[g]
        cuerpos[g] = {
            "glb": f"/glb/cuerpo_{g}.glb?v={mtime(cuerpo)}",
            "joints": json.loads(joints.read_text()) if joints.exists() else None,
            # el banco escala por alto real / 0,60 como hacía banco.py
            "escala": round(alto / 0.60, 3),
        }
        manifiesto = LAB / "items" / g / "items.json"
        tabla = {}
        if manifiesto.exists():
            for ident, datos in json.loads(manifiesto.read_text(encoding="utf-8")).items():
                tabla[ident] = _item(ident, datos["ranura"], g, datos.get("piezas", 0))
        items_npcs[g] = tabla

    # Las mismas fichas que banco.py: altura de visor del perfil de demo.
    npcs = {}
    for tipo, f in FICHAS.items():
        glb = LAB / f"{f['base']}.glb"
        if not glb.exists():
            continue
        joints = LAB / f"{f['base']}.joints.json"
        npcs[tipo] = {
            "glb": f"/glb/{f['base']}.glb?v={mtime(glb)}",
            "joints": json.loads(joints.read_text()) if joints.exists() else None,
            "escala": round(f["alto"] / 0.60, 3),
            "ataque": f["ataque"],      # sin esto, Marioneta.update peta en 'ritmo'
            "variantes": {"pelo": f["pelo"]},
        }
    return cuerpos, items_npcs, npcs


def pagina() -> bytes:
    cuerpos, items, npcs = manifiestos()
    html = (LAB / "anim.tpl.html").read_text(encoding="utf-8")
    # Los tres huecos de la plantilla; el banco offline mete data-URI aquí.
    html = html.replace("__CUERPOS__", json.dumps(cuerpos, ensure_ascii=False))
    html = html.replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
    html = html.replace("__NPC__", json.dumps(npcs, ensure_ascii=False))
    html = html.replace("__SERVIDOR__", "true")
    # Las URLs llevan versión: sin ella el navegador puede servir módulos
    # cacheados de una sesión anterior y el banco arranca con código viejo.
    mapa = dict(IMPORTMAP)
    for clave, ruta in (
        ("personajes-runtime", RUNTIME_DIR / "personajes-runtime.js"),
        ("banco/proto", LAB / "banco" / "proto.js"),
        ("banco/poses", LAB / "banco" / "poses.js"),
    ):
        mapa[clave] = f"{mapa[clave]}?v={mtime(ruta)}"
    html = html.replace("__IMPORTMAP__",
                        json.dumps({"imports": mapa}, ensure_ascii=False))
    # el editor de poses solo tiene sentido con servidor (necesita guardar);
    # clip.js es el interpolador de claves y va antes (script clásico: se
    # ejecuta antes que el módulo diferido de la plantilla)
    html = html.replace("</body>", '<script src="/clip.js"></script><script src="/valida.js"></script>'
                                  '<script src="/mani.js"></script></body>')
    return html.encode("utf-8")


def _entero(v, lo: int, hi: int):
    """Entero de verdad (ni float 3.0 ni '3'): el índice se escribe tal cual."""
    if isinstance(v, bool) or not isinstance(v, int):
        return None
    return v if lo <= v <= hi else None


def _paso(v, tope: float = TOPE_PASO):
    """Desplazamiento en unidades del GLB, finito y acotado."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    if not math.isfinite(v) or abs(v) > tope:
        return None
    return round(v, 6)


def validar_parche(d) -> tuple[dict | None, str]:
    """Valida y normaliza un parche de vértices. Devuelve (parche, motivo).

    Es la misma puerta que poses.json: nada entra en disco sin forma conocida.
    Un parche se aplica por ÍNDICES, así que además del rango se guarda el
    número de vértices de cada malla: al cargar se compara y si el modelo cambió
    no se aplica (un índice desplazado deforma la pieza de forma impredecible).
    """
    if not isinstance(d, dict):
        return None, "parche no es un objeto"
    mallas = d.get("mallas")
    if not isinstance(mallas, list) or not 0 < len(mallas) <= 256:
        return None, "mallas: lista de 1..256"
    limpio_mallas, vistos = [], set()
    for m in mallas:
        if not isinstance(m, dict):
            return None, "malla no es objeto"
        idx = _entero(m.get("malla"), 0, 255)
        nv = _entero(m.get("vertices"), 1, 500000)
        if idx is None or nv is None or idx in vistos:
            return None, f"malla inválida (malla={m.get('malla')!r}, vertices={m.get('vertices')!r})"
        vistos.add(idx)
        nombre = str(m.get("nombre") or "")[:60]
        limpio_mallas.append({"malla": idx, "nombre": nombre, "vertices": nv})
    desp = d.get("desplazamientos")
    if not isinstance(desp, list) or len(desp) > TOPE_DESPLAZAMIENTOS:
        return None, f"desplazamientos: lista de 0..{TOPE_DESPLAZAMIENTOS}"
    limpio_desp = []
    for x in desp:
        if not isinstance(x, dict):
            return None, "desplazamiento no es objeto"
        idx = _entero(x.get("malla"), 0, 255)
        iv = _entero(x.get("vertice"), 0, 500000)
        dx, dy, dz = (_paso(x.get(k)) for k in ("dx", "dy", "dz"))
        if idx is None or iv is None or dx is None or dy is None or dz is None:
            return None, f"desplazamiento inválido: {x!r}"[:160]
        if idx not in vistos:
            return None, f"desplazamiento en malla {idx} sin entrada en mallas"
        ent = next(m for m in limpio_mallas if m["malla"] == idx)
        if iv >= ent["vertices"]:
            return None, f"vértice {iv} fuera de la malla {idx} ({ent['vertices']} vértices)"
        limpio_desp.append({"malla": idx, "vertice": iv, "dx": dx, "dy": dy, "dz": dz})
    if not limpio_desp:
        return None, "parche sin desplazamientos (para borrar, DELETE)"
    caja = d.get("caja") if isinstance(d.get("caja"), dict) else {}
    limpio = {
        "version": 1,
        "genero": None,                      # lo pone quien guarda
        "pieza": None,
        "unidades": "glb",
        "fecha": str(d.get("fecha") or "")[:40],
        "mallas": limpio_mallas,
        "caja": {k: _paso(caja.get(k), 100.0) for k in ("x", "y", "z")},
        "desplazamientos": limpio_desp,
    }
    if any(v is None for v in limpio["caja"].values()):
        limpio["caja"] = {}
    return limpio, ""


def ruta_parche(genero: str, pieza: str) -> Path:
    return PARCHES / genero / f"{pieza}.json"


class Estado:
    """Versión global: la sube el vigilante cuando algo cambia en disco."""

    def __init__(self) -> None:
        self.version = 0
        self.cerrojo = threading.Lock()

    def avisar(self) -> None:
        with self.cerrojo:
            self.version += 1

    def leer(self) -> int:
        with self.cerrojo:
            return self.version


ESTADO = Estado()


def vigilar() -> None:
    """Poll de mtimes: simple y portable, y aquí sobra precisión."""
    vistos: dict[str, int] = {}
    while True:
        for patron in VIGILAR:
            for f in LAB.glob(patron):
                clave = str(f)
                m = mtime(f)
                if clave in vistos and vistos[clave] != m:
                    ESTADO.avisar()
                    print(f"  cambió {f.name} → recarga")
                vistos[clave] = m
            for g in ITEMS:
                for f in (LAB / "items" / g).glob(patron):
                    clave = str(f)
                    m = mtime(f)
                    if clave in vistos and vistos[clave] != m:
                        ESTADO.avisar()
                        print(f"  cambió {g}/{f.name} → recarga")
                    vistos[clave] = m
        time.sleep(0.6)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # silencio: el ruido del log no aporta
        pass

    def _bytes(self, datos: bytes, tipo: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self) -> None:  # noqa: N802
        """Guardar pose o parche de vértices. El banco NO escribe en el juego:
        solo en poses.json / patches/ del laboratorio, y de ahí se exporta a
        mano. Nada entra sin permiso ni sin validar."""
        ruta = self.path.split("?")[0]
        if ruta not in ("/poses", "/parche", "/api/params", "/api/agente",
                        "/api/agente/aprobar"):
            return self._bytes(b"no", "text/plain", 404)
        n = int(self.headers.get("Content-Length") or 0)
        if n > TOPE_CUERPO:
            return self._bytes(b'{"error":"cuerpo demasiado grande"}', "application/json", 413)
        try:
            nuevo = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._bytes(b"json malo", "text/plain", 400)
        if not isinstance(nuevo, dict):
            return self._bytes(b"json malo", "text/plain", 400)
        if re.fullmatch(r"/preview/params(-[a-z]+)?\.(glb|png)", ruta):
            f = PREVIEW / ruta.split("/")[-1]
            if not f.is_file():
                return self._bytes(b"no", "text/plain", 404)
            tipo = "model/gltf-binary" if f.suffix == ".glb" else "image/png"
            return self._bytes(f.read_bytes(), tipo)
        if ruta == "/api/agente":
            try:
                ident = AGENTE.arrancar(
                    str(nuevo.get("peticion") or ""), modelo=nuevo.get("modelo"),
                    turnos=_entero(nuevo.get("turnos"), 1, 50),
                    tokens=_entero(nuevo.get("tokens"), 1000, 500_000),
                    segundos=_entero(nuevo.get("segundos"), 10, 3600))
            except Ocupado as exc:
                return self._bytes(json.dumps({"error": str(exc)}).encode(),
                                   "application/json", 409)
            except ValueError as exc:
                return self._bytes(json.dumps({"error": str(exc)}).encode(),
                                   "application/json", 400)
            print(f"  agente: arranca {ident}")
            return self._bytes(json.dumps({"id": ident}).encode(), "application/json", 202)
        if ruta == "/api/agente/aprobar":
            try:
                res = AGENTE.aprobar(nuevo.get("nombre") or None)
            except Ocupado as exc:
                return self._bytes(json.dumps({"error": str(exc)}).encode(),
                                   "application/json", 409)
            except ValueError as exc:
                return self._bytes(json.dumps({"error": str(exc)}).encode(),
                                   "application/json", 400)
            print(f"  agente: guardada {res['pieza']} en la biblioteca")
            return self._bytes(json.dumps(res, ensure_ascii=False).encode(),
                               "application/json")
        if ruta == "/api/params":
            import parametros

            modelo = str(nuevo.get("modelo") or "hm")
            if modelo not in parametros.MODELOS and modelo not in parametros.ESPECIES:
                return self._bytes(b'{"errores":["modelo desconocido"]}', "application/json", 400)
            vals = nuevo.get("valores") or {}
            errores = parametros.validar_valores(modelo, vals)
            if errores:
                return self._bytes(json.dumps({"errores": errores}, ensure_ascii=False).encode(),
                                   "application/json", 400)
            guardar = bool(nuevo.get("guardar"))
            if guardar:
                parametros.guardar_modelo(modelo, vals)
                r = _cocinar(modelo, vals)
                print(f"  guardado {modelo}: forma y glb regenerados")
            else:
                PREVIEW.mkdir(exist_ok=True)
                r = parametros.regenerar_modelo(modelo, vals, PREVIEW / "params", glb=True)
            cuerpo = {"ok": True, "guardado": guardar, **_params_cuerpo(vals, r, modelo)}
            return self._bytes(json.dumps(cuerpo, ensure_ascii=False).encode(), "application/json")
        if ruta == "/parche":
            genero = str(nuevo.get("genero") or "")
            pieza = str(nuevo.get("pieza") or "")
            if genero not in ITEMS or not PIEZA_OK.match(pieza):
                return self._bytes(b'{"error":"genero o pieza invalidos"}', "application/json", 400)
            limpio, motivo = validar_parche(nuevo.get("parche"))
            if limpio is None:
                print(f"  parche RECHAZADO {genero}/{pieza}: {motivo}")
                return self._bytes(json.dumps({"error": motivo}).encode(),
                                   "application/json", 400)
            limpio["genero"] = genero
            limpio["pieza"] = pieza
            if not limpio["fecha"]:
                limpio["fecha"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            destino = ruta_parche(genero, pieza)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(json.dumps(limpio, indent=1, ensure_ascii=False))
            print(f"  parche guardado: {genero}/{pieza} "
                  f"({len(limpio['desplazamientos'])} desplazamientos, {len(limpio['mallas'])} mallas)")
            return self._bytes(json.dumps({"ok": True, "guardado": True,
                                           "desplazamientos": len(limpio["desplazamientos"]),
                                           "bytes": destino.stat().st_size}).encode(),
                               "application/json")
        f = LAB / "poses.json"
        lista = json.loads(f.read_text()) if f.is_file() else []
        nombre = str(nuevo.get("nombre") or "pose")
        lista = [x for x in lista if x.get("nombre") != nombre]
        lista.append({"nombre": nombre, "pose": nuevo.get("pose") or {}})
        f.write_text(json.dumps(lista, indent=1, ensure_ascii=False))
        print(f"  pose guardada: {nombre} ({len(nuevo.get('pose') or {})} canales)")
        return self._bytes(b'{"ok":true}', "application/json")

    def do_DELETE(self) -> None:  # noqa: N802
        """Borrar el parche de una pieza (volver al GLB original al recargar)."""
        from urllib.parse import parse_qs, urlparse
        u = urlparse(self.path)
        if u.path != "/parche":
            return self._bytes(b"no", "text/plain", 404)
        q = parse_qs(u.query)
        genero = (q.get("g") or [""])[0]
        pieza = (q.get("pieza") or [""])[0]
        if genero not in ITEMS or not PIEZA_OK.match(pieza):
            return self._bytes(b'{"error":"genero o pieza invalidos"}', "application/json", 400)
        destino = ruta_parche(genero, pieza)
        habia = destino.is_file()
        if habia:
            destino.unlink()
            print(f"  parche borrado: {genero}/{pieza}")
        return self._bytes(json.dumps({"ok": True, "borrado": habia}).encode(), "application/json")

    def do_GET(self) -> None:  # noqa: N802
        ruta = self.path.split("?")[0]

        if ruta in ("/", "/index.html"):
            estatico = _estatico(APP, "index.html")
            if not estatico:
                return self._bytes(b"falta app/index.html", "text/plain", 500)
            return self._bytes(*estatico)
        if ruta in ("/banco", "/banco/"):
            return self._bytes(pagina(), "text/html; charset=utf-8")
        if ruta in ("/contrato", "/contrato/"):
            estatico = _estatico(APP, "contract.html")
            if not estatico:
                return self._bytes(b"falta app/contract.html", "text/plain", 500)
            return self._bytes(*estatico)
        if ruta in ("/modelado", "/modelado/"):
            estatico = _estatico(APP, "modelado.html")
            if not estatico:
                return self._bytes(b"falta app/modelado.html", "text/plain", 500)
            return self._bytes(*estatico)
        if ruta in ("/demo", "/demo/"):
            estatico = _estatico(LAB / "demo", "index.html")
            if not estatico:
                return self._bytes(b"falta demo/index.html", "text/plain", 500)
            return self._bytes(*estatico)
        if re.fullmatch(r"/preview/params(-[a-z]+)?\.(glb|png)", ruta):
            f = PREVIEW / ruta.split("/")[-1]
            if not f.is_file():
                return self._bytes(b"no", "text/plain", 404)
            tipo = "model/gltf-binary" if f.suffix == ".glb" else "image/png"
            return self._bytes(f.read_bytes(), tipo)
        if ruta == "/api/params":
            import parametros
            from urllib.parse import parse_qs, urlparse

            q = parse_qs(urlparse(self.path).query)
            modelo = (q.get("modelo") or ["hm"])[0]
            if modelo not in parametros.MODELOS and modelo not in parametros.ESPECIES:
                modelo = "hm"
            vals = parametros.valores(modelo)
            PREVIEW.mkdir(exist_ok=True)
            r = parametros.regenerar_modelo(modelo, vals, PREVIEW / "params", glb=True)
            return self._bytes(json.dumps(_params_cuerpo(vals, r, modelo), ensure_ascii=False).encode(),
                               "application/json; charset=utf-8")
        if ruta == "/api/contract":
            f = bundle_actual() / "personajes.json"
            if not f.is_file():
                return self._bytes(b"no", "text/plain", 404)
            return self._bytes(f.read_bytes(), "application/json; charset=utf-8")
        if ruta == "/api/agente":
            return self._bytes(json.dumps(AGENTE.estado(), ensure_ascii=False).encode(),
                               "application/json; charset=utf-8")
        artefacto = re.fullmatch(
            r"/preview/agente/([a-z0-9-]+)/([A-Za-z0-9._-]+\.(?:png|glb))", ruta)
        if artefacto:
            destino = (PREVIEW / "agente" / artefacto.group(1) / artefacto.group(2)).resolve()
            if not destino.is_file() or PREVIEW.resolve() not in destino.parents:
                return self._bytes(b"no", "text/plain", 404)
            tipo = "model/gltf-binary" if destino.suffix == ".glb" else "image/png"
            return self._bytes(destino.read_bytes(), tipo)
        if ruta.startswith("/demo/"):
            estatico = _estatico(LAB / "demo", ruta[6:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta.startswith("/dist/"):
            estatico = _estatico(LAB / "dist", ruta[6:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta.startswith("/runtime/dist/"):
            estatico = _estatico(RUNTIME_DIR, ruta[14:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta.startswith("/node_modules/"):
            estatico = _estatico(NODE_MODULES, ruta[14:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta.startswith("/app/"):
            estatico = _estatico(APP, ruta[5:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta.startswith("/banco/"):
            estatico = _estatico(LAB / "banco", ruta[7:])
            return self._bytes(*estatico) if estatico else self._bytes(b"no", "text/plain", 404)
        if ruta in ("/mani.js", "/clip.js", "/valida.js"):
            f = LAB / ruta.lstrip("/")
            if not f.is_file():
                return self._bytes(b"no", "text/plain", 404)
            return self._bytes(f.read_bytes(), "text/javascript; charset=utf-8")
        if ruta == "/poses.json":
            f = LAB / "poses.json"
            datos = f.read_bytes() if f.is_file() else b"[]"
            return self._bytes(datos, "application/json; charset=utf-8")
        if ruta == "/parche":
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            genero = (q.get("g") or [""])[0]
            pieza = (q.get("pieza") or [""])[0]
            if genero not in ITEMS or not PIEZA_OK.match(pieza):
                return self._bytes(b'{"error":"genero o pieza invalidos"}', "application/json", 400)
            f = ruta_parche(genero, pieza)
            if not f.is_file():
                return self._bytes(b'{"error":"sin parche"}', "application/json", 404)
            return self._bytes(f.read_bytes(), "application/json; charset=utf-8")
        if ruta == "/eventos":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            ultimo = ESTADO.leer()
            try:
                while True:
                    actual = ESTADO.leer()
                    if actual != ultimo:
                        self.wfile.write(f"data: {actual}\n\n".encode())
                        self.wfile.flush()
                        ultimo = actual
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                return
        if ruta.startswith("/glb/"):
            destino = (LAB / ruta[5:]).resolve()
            if LAB not in destino.parents or not destino.is_file():
                return self._bytes(b"no", "text/plain", 404)
            tipo = mimetypes.guess_type(destino.name)[0] or "application/octet-stream"
            return self._bytes(destino.read_bytes(), tipo)
        return self._bytes(b"no", "text/plain", 404)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8801)
    args = ap.parse_args()
    threading.Thread(target=vigilar, daemon=True).start()
    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Handler)
    print(f"taller en vivo: http://localhost:{args.puerto}  (Ctrl-C para parar)")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
