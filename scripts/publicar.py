#!/usr/bin/env python3
"""Construye `docs/`, el sitio estático que publica GitHub Pages.

`docs/` es un artefacto generado: no se edita a mano. Fuentes de verdad:

  demo/                      visor del bundle y demo del runtime
  dist/personajes/           bundle versionado (versionado en git)
  runtime/dist/              runtime compilado
  contrato/personajes.json   contrato del bundle
  app/contract.html          página de contrato (lee el JSON)
  anim.html                  banco autocontenido (lo genera banco.py)
  scripts/sitio-index.tpl.html  portada

Lo único que se reescribe al copiar es el importmap de las páginas de `demo/`:
en local usa `node_modules/three`, publicado usa el CDN de unpkg con la misma
versión fijada (0.160.0), como ya hacen las plantillas del banco y de NPCs.

Uso:
    python3 scripts/publicar.py              # construye docs/
    python3 scripts/publicar.py --comprobar  # construye y sirve el sitio para verificar rutas
"""
from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import pathlib
import shutil
import sys
import threading
import urllib.request

LAB = pathlib.Path(__file__).resolve().parent.parent
DESTINO = LAB / 'docs'
BUNDLE = LAB / 'dist' / 'personajes'
CONTRATO = LAB / 'contrato' / 'personajes.json'
ANIM = LAB / 'anim.html'
PORTADA = LAB / 'scripts' / 'sitio-index.tpl.html'
RUNTIME = LAB / 'runtime' / 'dist' / 'personajes-runtime.js'

# Misma versión que fijan banco.tpl y npcs.tpl: un solo three en todo el taller.
UNPKG = 'https://unpkg.com/three@0.160.0/'
LOCAL_A_REMOTO = {
    'three': '../node_modules/three/build/three.module.js',
    'three/addons/': '../node_modules/three/examples/jsm/',
}


class Falta(Exception):
    """Falta una fuente imprescindible para publicar."""


def _exigir(ruta: pathlib.Path, pista: str = '') -> pathlib.Path:
    if not ruta.exists():
        raise Falta(f'falta {ruta.relative_to(LAB)}' + (f' — {pista}' if pista else ''))
    return ruta


def _escribir(ruta: pathlib.Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding='utf-8')


def _copiar(origen: pathlib.Path, destino: pathlib.Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origen, destino)


def _copiar_arbol(origen: pathlib.Path, destino: pathlib.Path) -> int:
    """Copia ficheros en orden estable: el resultado no depende del sistema."""
    n = 0
    for f in sorted(origen.rglob('*')):
        if f.is_file():
            _copiar(f, destino / f.relative_to(origen))
            n += 1
    return n


def _importmap_remoto(texto: str) -> str:
    """node_modules → unpkg, sin tocar el resto de la página."""
    for nombre, local in LOCAL_A_REMOTO.items():
        remoto = UNPKG + ('build/three.module.js' if nombre == 'three'
                          else 'examples/jsm/')
        texto = texto.replace(f'"{nombre}":"{local}"', f'"{nombre}":"{remoto}"')
    return texto


def _contrato() -> dict:
    datos = json.loads(CONTRATO.read_text(encoding='utf-8'))
    return {
        'json': datos,
        'version': str(datos.get('version') or datos.get('bundleVersion') or '0.1.0'),
        'bases': len(datos.get('bases') or {}),
        'items': len(datos.get('items') or {}),
    }


def construir() -> dict:
    for ruta, pista in (
        (BUNDLE, 'ejecuta `python3 taller.py export`'),
        (CONTRATO, 'ejecuta `python3 taller.py contract`'),
        (RUNTIME, 'ejecuta `npm run runtime:build`'),
        (ANIM, 'ejecuta `python3 banco.py`'),
        (PORTADA, ''),
        (LAB / 'app' / 'contract.html', ''),
        (LAB / 'demo' / 'index.html', ''),
        (LAB / 'demo' / 'runtime.html', ''),
    ):
        _exigir(ruta, pista)

    contrato = _contrato()

    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    DESTINO.mkdir()

    # Bundle: los mismos bytes que consume el juego (git los deduplica).
    n_bundle = _copiar_arbol(BUNDLE, DESTINO / 'dist' / 'personajes')

    # Runtime compilado, en la misma ruta relativa que espera demo/runtime.html.
    _copiar(RUNTIME, DESTINO / 'runtime' / 'dist' / RUNTIME.name)

    # Demo del bundle y demo del runtime: solo cambia el origen de three.
    for pagina in ('index.html', 'runtime.html'):
        texto = (LAB / 'demo' / pagina).read_text(encoding='utf-8')
        _escribir(DESTINO / 'demo' / pagina, _importmap_remoto(texto))
    _copiar(LAB / 'demo' / 'perfil-demo.json', DESTINO / 'demo' / 'perfil-demo.json')

    # Contrato: la página pedía el endpoint del servidor; publicado lee el JSON vecino.
    contract = (LAB / 'app' / 'contract.html').read_text(encoding='utf-8')
    if "fetch('/api/contract')" not in contract:
        raise Falta("app/contract.html ya no pide '/api/contract': revisa el reemplazo")
    contract = contract.replace("fetch('/api/contract')", "fetch('personajes.json')")
    _escribir(DESTINO / 'contrato' / 'index.html', contract)
    _copiar(CONTRATO, DESTINO / 'contrato' / 'personajes.json')

    # El banco autocontenido: el mismo anim.html que se revisa en local.
    _copiar(ANIM, DESTINO / 'anim.html')

    # Portada.
    hub = (PORTADA).read_text(encoding='utf-8')
    hub = (hub.replace('__VERSION__', contrato['version'])
              .replace('__BASES__', str(contrato['bases']))
              .replace('__ITEMS__', str(contrato['items'])))
    _escribir(DESTINO / 'index.html', hub)

    # Sin Jekyll: los ficheros se sirven tal cual.
    (DESTINO / '.nojekyll').write_bytes(b'')

    return {'contrato': contrato, 'bundle': n_bundle}


def inventario() -> dict:
    ficheros = sorted(p for p in DESTINO.rglob('*') if p.is_file())
    total = sum(p.stat().st_size for p in ficheros)
    clave = {
        'index.html': DESTINO / 'index.html',
        'anim.html': DESTINO / 'anim.html',
        'contrato/index.html': DESTINO / 'contrato' / 'index.html',
        'demo/index.html': DESTINO / 'demo' / 'index.html',
    }
    huellas = {k: hashlib.sha256(v.read_bytes()).hexdigest()[:16] for k, v in clave.items()}
    return {'ficheros': len(ficheros), 'bytes': total, 'huellas': huellas}


def rutas(contrato: dict) -> list[str]:
    v = contrato['version']
    return [
        '/',
        '/anim.html',
        '/demo/',
        '/demo/runtime.html',
        '/demo/perfil-demo.json',
        f'/dist/personajes/{v}/personajes.json',
        f'/dist/personajes/{v}/SHA256SUMS',
        '/runtime/dist/personajes-runtime.js',
        '/contrato/',
        '/contrato/personajes.json',
    ]


class _Silencioso(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(DESTINO), **k)

    def log_message(self, *a, **k):  # sin ruido: solo importan las líneas del informe
        pass


def comprobar(contrato: dict, puerto: int = 8899) -> bool:
    """Sirve docs/ y pide cada ruta: 200 y cuerpo no vacío."""
    servidor = http.server.ThreadingHTTPServer(('127.0.0.1', puerto), _Silencioso)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    ok = True
    try:
        for ruta in rutas(contrato):
            url = f'http://127.0.0.1:{puerto}{ruta}'
            try:
                with urllib.request.urlopen(url, timeout=10) as r:
                    cuerpo = r.read()
                bien = r.status == 200 and len(cuerpo) > 0
                print(f'{"OK " if bien else "MAL"} {r.status} {len(cuerpo):>9,} B  {ruta}')
                ok = ok and bien
            except Exception as e:  # noqa: BLE001
                print(f'MAL  ---         {ruta}: {e}')
                ok = False
    finally:
        servidor.shutdown()
        servidor.server_close()
    return ok


def main() -> int:
    p = argparse.ArgumentParser(description='Construye docs/ para GitHub Pages')
    p.add_argument('--comprobar', action='store_true', help='sirve docs/ y verifica las rutas')
    args = p.parse_args()

    try:
        datos = construir()
    except Falta as e:
        print(f'no se puede publicar: {e}', file=sys.stderr)
        return 1

    inv = inventario()
    c = datos['contrato']
    print(f'docs/ · {inv["ficheros"]} ficheros · {inv["bytes"] / 1e6:.1f} MB · '
          f'bundle {c["version"]} ({c["bases"]} bases, {c["items"]} items, '
          f'{datos["bundle"]} ficheros copiados)')
    for k, v in inv['huellas'].items():
        print(f'  {v}  {k}')

    if args.comprobar:
        print('\n-- rutas servidas desde docs/')
        if not comprobar(c):
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
