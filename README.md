# Taller de personajes 3D — herramienta independiente

Forja personajes modulares desde parámetros, los prueba y mide en el banco, y exporta un **bundle versionado** que cualquier consumidor puede importar. El taller **no conoce** el juego que lo consume: mazerpg es uno de sus consumidores, no una dependencia.

```
forja.py ──► .forma/.joints ──► forma ──► .glb
   │                                      │
   ├──► medir.py (proporciones, encaje)   │
   ├──► banco / servir.py (autoría) ◄─────┘
   └──► contrato.py + exportar.py ──► dist/personajes/<versión>/
                                          │
                                    runtime/ (Rig, poses, equipo)
```

## Arranque

Requisitos: Python 3.10+, Node 18+, `npm install` y el compilador **Sculta** 0.4.6 (binario `forma` en esa release; upstream lo renombra a `sculta` y el taller acepta ambos). Instalación, licencia y migración: [`TOOLCHAIN.md`](TOOLCHAIN.md).

```bash
cd ~/mazerpg-lab
npm install                 # gltf-validator, gltf-transform, typescript, three
npm run runtime:build       # runtime/dist/personajes-runtime.js + .d.ts
python3 taller.py forge     # .forma -> .glb (cuerpo, NPCs e items)
python3 taller.py contract  # contrato/personajes.json
python3 taller.py export    # dist/personajes/0.1.0/ + SHA256SUMS
python3 taller.py test      # contrato + JS + runtime
```

**App** (una sola entrada):

```bash
python3 taller.py serve     # http://localhost:8801
```

Pestañas: **Estudio** (`/banco`), **Objetos** (`/banco?modo=objetos`: pieza suelta e inspección/edición de vértices como herramienta de autoría; la dirección de producto es editar **parámetros de forja**), **Runtime** (`/demo/runtime.html`) y **Contrato** (`/contrato`: JSON legible, no el crudo del navegador). `python3 taller.py demo` abre la misma app en Runtime (`:8802/?tab=runtime`).

**Publicado:** <https://jlmarting.github.io/mazerpg-lab/> — banco, demo del bundle, runtime y contrato, en solo lectura. Ver [`Publicación`](#publicación-github-pages).

## `taller.py`

| Comando | Qué hace |
|---|---|
| `forge` | compila los `.forma` con `forma` a los `.glb` de trabajo |
| `contract` | genera `contrato/personajes.json` (genérico, en inglés) |
| `export` | construye el bundle, valida cada GLB y calcula `SHA256SUMS` |
| `validate` | valida con `gltf-validator` los GLB de un bundle |
| `measure` | mide proporciones y encaje con `medir.py` |
| `test` | contrato + tests JS + tests del runtime |
| `agente` | bucle de modelado: petición → pieza en Sculta-Pipe → aprobación |
| `serve` | app unificada (Estudio, Objetos, Parámetros, Modelado, Runtime, Contrato) |
| `demo` | atajo: la misma app en la pestaña Runtime |

## Qué hay

| Fichero | Qué es |
|---|---|
| `forja.py` | fuente paramétrica: perfil, proporciones, variantes y NPCs |
| `*.forma` / `*.joints.json` | fuentes declarativas y articulaciones (versionadas) |
| `*.glb` (raíz e `items/`) | salida de trabajo; se regenera con `forge` |
| `contrato.py` | genera el contrato genérico del taller |
| `contrato/personajes.json` | contrato: bases, items, joints, version |
| `demo/perfil-demo.json` | perfil de demostración del taller (sin clases del juego) |
| `medir.py` | medidas, simetría, validez y encaje del equipo |
| `banco.py` / `servir.py` / `anim.tpl.html` | banco de autoría (usa el runtime: proto, pose, equipo) |
| `banco/` | módulos del banco: `proto.js` (pegamento con el runtime) y `poses.js` (datos y curvas de pose) |
| `runtime/` | núcleo TypeScript compartido: `Rig`, poses, equipo, tinte, clips e inspección |
| `exportar.py` | bundle, validación, `gltf-transform`, checksums |
| `dist/personajes/0.1.0/` | bundle versionado (GLB + contrato + `SHA256SUMS`) |
| `demo/` | carga simple del bundle y demo con el runtime |
| `parametros.py` | esquema de los 14 parámetros del cuerpo (eje, rango, descripción con su línea de `forja.py`) y preview medido |
| `agente/` | bucle de modelado: cliente ollama, banco de trabajo, motor, biblioteca y trabajo en curso |
| `piezas/` | biblioteca de piezas modeladas (fuente + vista versionadas; GLB regenerable) e `index.json` |
| `app/` | app unificada: shell de pestañas (Estudio, Objetos, **Parámetros**, **Modelado**, Runtime, Contrato) |
| `scripts/publicar.py` + `docs/` | sitio estático para GitHub Pages (generado, no editar) |
| `GRUPOS.md` | mapeo GLB → rig (fuente canónica en `runtime/`) |
| `TOOLCHAIN.md` | `forma`, Node, licencias y versiones |

## Editor de parámetros

`python3 taller.py serve` → pestaña **Parámetros** (`/banco?modo=parametros`).

Elige **modelo** —héroe, heroína o cualquiera de los cinco NPCs— y mueve los 14 parámetros de la forja: a cada cambio **regenera la pieza, la mide y actualiza la vista 3D**. El preview enseña el **cuerpo sin equipo** (con el equipo puesto el torso queda tapado); guardar cuece el personaje vestido
(`forja.py` tarda 64 ms; el compilador ~90 ms). Enseña las tres orto vistas del
compilador (`front`, `top`, `left`) y compara volumen y caja contra la referencia
del torso. **Guardar** escribe `params.json` y cuece `hm.forma` + `hm.glb`; el 3D
del Estudio lo recoge al recargar.

Cada parámetro lleva escrito **qué eje mueve** (`hombros`: radio X; `pecho`: radio Y,
profundidad). Eso no es adorno: medido con un modelo en la nube, sin ese mapa el
bucle de medida repite la misma respuesta; con él, acierta la pieza exacta en una
corrección (`spike/informe-nube.md`). Cada especie enseña además sus **particularidades** (colmillos, ceja, mano, ancho de boca/ojo/cuello, sin labios, emisivo del balrog) y su aspecto (piel/ojos en color; pelo, nariz, boca, orejas y arma como variantes). Los bloques son plegables. Los tres parámetros inertes (`talle`, `muslo`,
`brazo`) salen deshabilitados y marcados: la forja los acepta y no los usa.

Cada modelo tiene su fichero (`params.json` héroe, `params_hf.json` heroína, `npc/<tipo>.json` las especies) y su propia referencia: la tabla compara contra el torso por defecto de ese modelo, no contra otro. Rutas: `GET /api/params?modelo=hm|hf` (modelos, esquema, valores, referencia, medidas y vistas) y `POST /api/params` (con `modelo`)
(preview; con `guardar: true`, escribe y cuece). Tests: `scripts/test_parametros.py`,
`scripts/test_parametros_http.py` y `scripts/test_parametros_ui.mjs`, todos dentro de
`python3 taller.py test`.

## Modelado agéntico

`python3 taller.py agente --peticion "tuerca hexagonal M8, acero, unidades mm"` —o la pestaña **Modelado** de la app— pone un LLM a escribir la pieza en Sculta-Pipe: cada turno compila con `eval --json --strict`, recibe el informe medido o el error exacto con la línea, y corrige. Cuando escribe `ENTREGAR <nombre>` fuera del bloque y esa compilación es válida, el bucle cierra y **espera tu aprobación** para guardar en `piezas/`.

- **Geometría nueva, no perillas.** Una pieza que no existe (una tuerca, un soporte) no tiene receta de la forja: el agente la escribe. Los humanoides siguen por parámetros en el editor.
- **Protocolo de texto, no tool calling.** Medido: el modelo en la nube devolvía `tool_calls` 2 de cada 4 veces y con argumentos inventados; con bloque de código y el error del compilador, la tuerca salió en 3 turnos. El razonamiento (`thinking`) cuenta en el presupuesto: `num_predict=8192`.
- **Guardas:** el último candidato válido no se pierde, no se entrega una malla inválida, tres respuestas sin bloque paran el bucle, y el presupuesto (10 turnos · 60.000 tokens · 600 s) manda.
- **Aprobación humana:** el bucle escribe solo en `.preview/agente/<run>/`; `piezas/<nombre>.forma` y su entrada en `piezas/index.json` solo nacen al guardar. Los pasos intermedios van en variables `_` y no ensucian la escena.
- **Modelo:** nube por defecto (`deepseek-v4.1-flash`, clave de OpenCode o `OLLAMA_API_KEY`); local con `AGENTE_BACKEND=local` (por defecto `qwen3:4b`). `AGENTE_MODELO` lo cambia.

Corrida de referencia (2026-12-14): 3 turnos, 1.307 tokens → `piezas/tuerca-m8.forma`, 616,27 mm³, 15,01 × 13,0 × 6,5 mm, watertight, genus 1. Tests: `scripts/test_agente_llm.py`, `test_herramientas.py`, `test_agente.py`, `test_biblioteca.py`, `test_agente_http.py` y `test_modelado_ui.mjs`, todos dentro de `python3 taller.py test`.

## Contrato, bundle y consumidor

El contrato **no contiene clases, celdas, ranuras ni zonas de ningún juego**. Un consumidor aporta su **perfil** (clases, alturas en su unidad, equipo, tintes) y mapea sus nombres a los IDs del taller.

El bundle es lo único que cruza:

```
personajes-v0.1.0/
├── personajes.json
├── SHA256SUMS
├── modelos/*.glb
└── items/<g>/*.glb + items.json
```

- `gltf-validator` valida cada GLB; un error aborta el export.
- `gltf-transform prune + dedup` es determinista; `weld`/`quantize` esperan validación visual.
- Dos exports del mismo commit producen los mismos `SHA256SUMS`.
- El consumidor verifica los checksums y copia los assets con su propio script.
- El bundle es **cocinado**: el cliente recibe el GLB final. Los parches de vértices son autoría/diagnóstico; la dirección de producto es editar **parámetros de forja** y regenerar, no exportar modelo + parche.

## Runtime

`runtime/` es el núcleo de producción compartido:

- `Rig`, poses, clips de ataque, equipo visible y tinte.
- `fusionarModelo` recibe la función de fusión del host; no arrastra el cargador GLB.
- No importa `IEntidadRPG`, `RanuraEquipo`, `EQUIPO_*`, DOM ni rutas del bundle.
- Build determinista: `npm run runtime:build`; el consumidor vendoriza `runtime/dist/`.

**F3b cerrada (2026-12-13):** el banco ya no tiene esqueleto propio. `banco/proto.js` construye el `Proto` con el runtime, el host pinta con `Rig.setPose`, `clip.js` muestrea con `muestrearClaves` y el HUD avisa de piezas sin grupo (`inspeccionarPiezas`). `GRUPOS.md` apunta a `grupoDeNodo()`.

## Invariantes

1. `Z`/`joints` del contrato y del rig deben coincidir; el goblin tiene su propia `Z`.
2. Toda pieza nueva necesita grupo y pivote; si falta, desaparece sin avisar.
3. El taller no escribe en el repo del consumidor ni asume rutas suyas.
4. Sculta (`forma`/`sculta`) está fijado en 0.4.6; sin él no se regeneran los `.glb`.
5. Los `.glb` del bundle se versionan; los de trabajo no.

## Publicación (GitHub Pages)

<https://jlmarting.github.io/mazerpg-lab/> sirve el sitio estático de `docs/`: el banco autocontenido (`anim.html`), la demo del bundle, la demo del runtime y el contrato. Publicado es **solo lectura**: forja, medición y guardado de parches viven en local (`taller.py serve`).

`docs/` es un artefacto **generado** —no se edita a mano— y Pages sirve `master` → `/docs`:

```bash
python3 scripts/publicar.py --comprobar   # construye docs/ y verifica las rutas
git add docs && git commit -m "docs(sitio): publica el lab" && git push
```

- Fuentes: `demo/`, `dist/personajes/`, `runtime/dist/`, `contrato/`, `app/contract.html`, `anim.html` y `scripts/sitio-index.tpl.html`.
- Si falta una fuente (bundle, runtime, `anim.html`), el script falla y dice cómo generarla.
- Lo único que cambia `demo/` al publicar es el importmap: en local usa `node_modules/three`; publicado, unpkg con la misma versión (0.160.0).
- Sin Jekyll (`.nojekyll`); dos builds producen el mismo árbol.
- La página de contrato pedía `/api/contract`; publicado lee `personajes.json` de su propio directorio.

## Licencia

Sin licencia de reutilización: código, modelos y arte del taller son de su autor y quedan con **todos los derechos reservados**. La app publicada es una demo; el bundle que consume un juego se entrega por separado.

## Documentación

- [`TRASPASO.md`](TRASPASO.md) — qué se pidió, qué se descartó, invariantes y pendientes.
- [`RONDAS.md`](RONDAS.md) — registro generado con `python3 rondas.py`.
- [`DESCARTES.md`](DESCARTES.md) — lo revertido y los fallos conocidos.
- [`GRUPOS.md`](GRUPOS.md) — mapeo de grupos.
- [`TOOLCHAIN.md`](TOOLCHAIN.md) — compilador y dependencias.
- [`runtime/README.md`](runtime/README.md) — API del núcleo.
