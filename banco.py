#!/usr/bin/env python3
"""Construye anim.html a partir de anim.tpl.html y de los GLB de la forja.

El banco carga los ficheros del taller (base64 dentro del HTML, para que
funcione desde file:// sin servidor). El perfil de demostración vive en
`demo/perfil-demo.json`; no se copian fichas ni alturas del consumidor.
"""
import base64, json, pathlib

LAB = pathlib.Path(__file__).resolve().parent

# Perfil de demostración del taller: alturas de visor, no celdas del juego.
# El perfil vive en demo/perfil-demo.json; el banco no copia FICHAS del juego.
PERFIL = json.loads((LAB / 'demo' / 'perfil-demo.json').read_text(encoding='utf-8'))
FICHAS = {
    nombre: {
        'base': ficha['base'],
        'alto': ficha['viewerHeight'],
        'ataque': ficha['attack'],
        'pelo': ficha.get('hair', 'calvo'),
    }
    for nombre, ficha in PERFIL['characters'].items()
}


def _b64(ruta: pathlib.Path) -> str:
    return base64.b64encode(ruta.read_bytes()).decode('ascii')


def _modulo_data(ruta: pathlib.Path) -> str:
    """Módulo ES como `data:`: el HTML autocontenido no tiene servidor que
    resuelva /runtime/dist ni /banco."""
    return 'data:text/javascript;base64,' + _b64(ruta)


def mapa_modulos() -> dict:
    """Mismo importmap que servir.py, con el runtime y el banco inlineados."""
    mapa = {
        'three': 'https://unpkg.com/three@0.160.0/build/three.module.js',
        'three/addons/': 'https://unpkg.com/three@0.160.0/examples/jsm/',
        'personajes-runtime': _modulo_data(LAB / 'runtime' / 'dist' / 'personajes-runtime.js'),
        'banco/proto': _modulo_data(LAB / 'banco' / 'proto.js'),
    }
    poses = LAB / 'banco' / 'poses.js'
    if poses.is_file():
        mapa['banco/poses'] = _modulo_data(poses)
    return mapa


# Altura de visor del taller (no celdas del juego).
ALTO_CUERPO = {g: PERFIL['bodies'][g]['viewerHeight'] for g in ('m', 'f')}


def cuerpos_e_items():
    """Cuerpos sin equipo y los 40 GLB de item, para probar combinaciones.
    Un item no es de ninguna clase: se pone donde diga su ranura."""
    cuerpos, items = {}, {}
    for g in ('m', 'f'):
        glb, jts = LAB / f'cuerpo_{g}.glb', LAB / f'cuerpo_{g}.joints.json'
        if not glb.exists() or not jts.exists():
            print(f'falta cuerpo_{g}.glb o sus joints: el banco no podrá combinar')
            continue
        cuerpos[g] = {
            'glb': _b64(glb),
            'joints': json.loads(jts.read_text(encoding='utf-8')),
            'escala': round(ALTO_CUERPO[g] / 0.60, 3),
        }
        items[g] = {}
        carpeta = LAB / 'items' / g
        manifiesto = carpeta / 'items.json'
        if not manifiesto.exists():
            print(f'falta {manifiesto}')
            continue
        for ident, datos in json.loads(manifiesto.read_text(encoding='utf-8')).items():
            ruta = carpeta / f'{ident}.glb'
            if ruta.exists():
                items[g][ident] = {'ranura': datos['ranura'], 'glb': _b64(ruta)}
            else:
                print(f'falta {ruta}')
    return cuerpos, items


def main() -> int:
    tpl = (LAB / 'anim.tpl.html').read_text(encoding='utf-8')
    datos = {}
    for tipo, f in FICHAS.items():
        glb = LAB / f'{f["base"]}.glb'
        jts = LAB / f'{f["base"]}.joints.json'
        if not glb.exists() or not jts.exists():
            print(f'falta {glb.name} o {jts.name}')
            return 1
        joints = json.loads(jts.read_text(encoding='utf-8'))
        datos[tipo] = {
            'glb': base64.b64encode(glb.read_bytes()).decode('ascii'),
            'joints': joints,
            'escala': round(f['alto'] / 0.60, 3),   # el alto real del juego
            'ataque': f['ataque'],
            'variantes': {'pelo': f['pelo']},
            'tris': 0,
        }
    cuerpos, items = cuerpos_e_items()
    html = tpl.replace('__NPC__', json.dumps(datos, ensure_ascii=False))
    html = html.replace('__CUERPOS__', json.dumps(cuerpos, ensure_ascii=False))
    html = html.replace('__ITEMS__', json.dumps(items, ensure_ascii=False))
    # sin servidor: nada de abrir el SSE ni de recargarse solo
    html = html.replace('__SERVIDOR__', 'false')
    html = html.replace('__IMPORTMAP__', json.dumps({'imports': mapa_modulos()}))
    # clip.js va INLINE en el HTML autocontenido: se abre desde file://, sin
    # servidor que sirva /clip.js. Script clásico al final del body, así que
    # corre antes que el módulo diferido de la plantilla.
    clip = (LAB / 'clip.js').read_text(encoding='utf-8')
    valida = (LAB / 'valida.js').read_text(encoding='utf-8')
    html = html.replace('</body>', '<script>\n' + clip + '\n' + valida + '\n</script></body>')
    salida = LAB / 'anim.html'
    salida.write_text(html, encoding='utf-8')
    print(f'{salida.name}: {len(html)/1024:.0f} KB, {len(datos)} personajes '
          f'({", ".join(datos)})')
    print(f'  combinaciones: {len(cuerpos)} cuerpos, '
          f'{len(items.get("m", {}))} items por género')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
