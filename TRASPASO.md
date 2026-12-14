# Traspaso — mazerpg, personajes 3D y banco de pruebas

Documento para **retomar el trabajo en frío** (otro agente, otra sesión, OpenCode).
No repite lo que ya está en los commits: recoge lo que git no guarda —qué se pidió,
qué se descartó, qué invariantes no se pueden romper y qué quedó abierto.

Compañeros: `RONDAS.md` (tabla generada desde git, `python3 rondas.py`) y
`DESCARTES.md` (lo revocado y los fallos conocidos).

## Dónde está todo

| qué | dónde |
|---|---|
| Taller | `/home/jl/mazerpg-lab` (repo propio, `git@github.com:jlmarting/mazerpg-lab.git`, público desde 2026-12-13; sitio en https://jlmarting.github.io/mazerpg-lab/). Aquí se forja, mide y exporta. |
| Consumidor actual | `/home/jl/Proyectos/html/mazerpg`, rama **`experimental/personajes-3d`** (archivada en `origin`; `main` sigue en 2D). |
| Contrato | `contrato/personajes.json` (genérico, inglés); el perfil de clases vive en el consumidor. |
| Bundle | `dist/personajes/0.1.0/` (GLB + contrato + `SHA256SUMS`). |
| App unificada | `python3 taller.py serve` → http://localhost:8801 (`/banco`, `/banco?modo=objetos`, `/banco?modo=parametros`, `/modelado`, `/demo/runtime.html`, `/contrato`) |
| Atajo demo | `python3 taller.py demo` → misma app en `:8802/?tab=runtime` |
| Generador | `python3 taller.py forge` → `.forma` → `.glb` + `.joints.json` |
| Compilador | **Sculta 0.4.6**, binario `forma` en esa release; upstream lo renombra a `sculta` y el taller acepta ambos (`SCULTA_BIN`/`FORMA_BIN`). Ver `TOOLCHAIN.md`. |
| Runtime | `runtime/dist/personajes-runtime.js` + `.d.ts`; el consumidor vendoriza. |

## Invariantes: lo que rompe el modelo si se toca mal

1. **`Z` de `forja.py` y los `joints` del contrato/runtime tienen que coincidir.** Si no, cada pieza se separa de su hueso al montar. El goblin tiene su propia tabla (`espina 12,5`).
2. **Toda pieza nueva necesita tres entradas**: `grupoDeNodo()` (runtime, fuente canónica), `destino()` (banco, hasta F3b) y un `case` en `pivoteDe()` (runtime). Si falta una, **la pieza desaparece en silencio**; si falta el pivote, aparece desplazada la altura de su nodo.
3. **El tronco pivota en `Z['espina'] = 14,2`** (línea de la cadera), NO en `Z['cintura'] = 16,9`. `cintura` se queda para cinturón, vaina y pliegues. Mover uno sin el otro desplaza el tronco 2,7 unidades.
4. **La pelvis se monta**: `montar(this.pelvis, 'pelvis')` en el rig. Sin esa línea el grupo existe vacío y el cuerpo sale partido por la cadera.
5. **En el banco, `orig[d]` y `grupos[d]` necesitan guardia**: una pieza sin pivote no puede tumbar la escena (`orig[d] = [0,0,0]` + aviso, `(grupos[d] = grupos[d] || []).push(g)`).
6. **La consola del banco expone el objeto DIBUJADO**: `__anim.marioneta`. `gente[0]` es el dato; ocultar cosas ahí no cambia nada en pantalla.
7. **`servir.py` muere con quien lo lanza.** Arráncalo en la sesión principal, no desde un subagente.
8. **Puertas antes de commitear**: juego `npm test` (75/75), `npx tsc --noEmit`, `npm run build`; taller `python3 taller.py test`.
9. **Se mide, no se mira.** La cifra va en el mensaje del commit.

## Las rondas

Petición (palabras del usuario) → qué se hizo → medida que lo prueba.

| # | pidió | se hizo | medida |
|---|---|---|---|
| 1 | «hay alguna herramienta para editar glb?» | Inventario real: nada instalado salvo Forma 0.4.6; gltf-transform vía `npx`; Blender solo para esculpir a mano. | — |
| 2 | «un documento … html … usa forma … abre el informe en brave» | Informe autocontenido: 4 figuras renderizadas con `forma-3d`, 2 SVG a mano, visor interactivo propio. | 123 KB, 0 recursos externos |
| 3 | «el modelo del punto 4 fuera interactivo … pinchar y mover un segmento» | Visor propio con proyección en perspectiva y cuaternión mínimo entre vectores. | rodilla `[−3.4,0,7.6] → [0.36,3.52,10.27]`, muñeca intacta |
| 4 | «en el banco … manipular la posición para probar poses … la espada mejor agarrada» | Editor que escribe **canales** de `POSE_BASE` (17), no transformaciones libres. | calibración px→canal medida en caliente |
| 5 | «vamos por la primera opción» | Guardado en `poses.json` del laboratorio y exportación a mano. **El banco no escribe en el juego.** | `POST /poses` → `{"ok":true}` |
| 6 | «ok» (seguir con pivotes 3D) | Intento de deducir pivotes del bbox → **revertido**: el centro de la caja de la cabeza es el cráneo, no la base del cuello. | 0 commits |
| 7 | «me cuesta ajustar el zoom … esqueleto en una sección aparte, moverlo y ver cómo se mueve el modelo … colorear hombros, cadera-cintura y extremidades» | Maniquí esquemático en panel propio, coloreado por cadena, drawn desde la tabla de articulaciones. | 6 colores, reenganche cada 600 ms |
| 8 | «el panel es muy pequeño … desplazarlo y estirarlo … el antebrazo es sumamente corto … no veo la conexión cadera» | Panel arrastrable + `resize:both`; hueso de pelvis; **`muneca 14,0 → 11,9`** en `forja.py` y `personajes3d.ts`. | antebrazo **2,30 → 4,40** (razón 0,43 → 0,81); dedos a media pierna |
| 9 | «el punto que denominas pecho debería estar más abajo, justo en la cintura» | El pecho no es articulación: fuera el nudo; el tronco es **un** hueso y gira en la cintura (hueco, no arrastrable). | tronco 5,0, `cintura [0,16.9,0]` |
| 10 | «no tiene precisión para escoger los puntos … la cintura no la puedo escoger» | Radio de agarre 15 → 24 px; nudos mayores; arreglado el lienzo que no se redimensionaba a lo alto. | — |
| 11 | «creo que el problema es que no tenemos una unión entre piernas y caderas» | **La pieza `pelvis` existía en el GLB y se descartaba**: no estaba en los dos mapas de nombres. | `strings npc_goblin.glb` la encuentra; los mapas no |
| 12 | «ok, 1» (grupo pelvis en el juego) | `GrupoRig` + `pivoteDe` + `grupoDeNodo` con pivote en `Z.cadera`. | 74/74, tsc, build |
| 13 | «no parece que se instancie la pelvis. Puedes iterar tú» | Faltaba `montar(this.pelvis,'pelvis')`; pelvis subida a `cintura−0,40`; rótula de cintura pasa a material de tela. De propina: gambeson de tela y falchion de acero. | pelvis **0 → 1 malla**; huecos **−3,85 / −3,23**; 0 px de agujero |
| 14 | «¿qué rayos es eso que me has marcado dentro de un círculo?» | **No era el casco: era la pelvis del banco en (0,0,0)** por falta de pivote en `orig`. Se arregló antes el banco para poder diagnosticar. | desviación **+13,3 → 0** |
| 15 | «otro punto en la cabeza … punta de los pies … punta de las manos, diferenciando muñeca de mano» | 5 asas nuevas + auditoría de canales. | cabeza `cuelloX` +0,900; resto de nudos 0,000 |
| 16 | «¿sería posible tener una vista en wireframe?» | Botón flotante que pone los 35 materiales en alambre, sin recargar. | 35 mallas |
| 17 | «sigo teniendo dificultades con el zoom de la rueda: o máximo o mínimo» | Factor fijo → **proporcional al `deltaY`**, tope 2 % por evento. | 8 eventos: 1,563 → 1,831 (17 %/muesca) |
| 18 | «sube el tamaño de letra del UI … y un slider para el zoom de la escena» | 15 px en toda la UI y 12,5 en el lienzo; slider que mueve **solo la distancia** de la cámara. | 11 → **15 px**; 1,713/2,29/3,063 sin cortes |
| 19 | «necesito ver con precisión los puntos de articulación al ver el wireframe» | Nudos 3D sobre el modelo, color por cadena, `depthTest:false`. | **22 marcadores / 22 grupos**, distancia **0,0** |
| 20 | «¿podríamos cargar objetos?» | Modo OBJETOS con los 24 GLB de items por género, encuadre por caja y medidas. | espada 1,5×11,42×2,2 · 352 v; casco 3,94 de ancho |
| 21 | «¿podríamos hacer pequeñas ediciones … estirar algunos vértices?» | Inspección de vértices e **edición con parche JSON** por pieza (gizmo, normales, salvaguarda). | 32 px → Δ0,93 u; recarga idéntica; 999 vértices → **no aplica** |

## Estado al cerrar esta tanda

- Rama `experimental/personajes-3d`, **árbol limpio** en los dos repos. Servidores 8801 y 5173 levantados.
- El parche de vértices vive en `patches/` del laboratorio y **no llega al juego**.
- Último commit del juego: `dcacc97`; del laboratorio: el de este documento.

## Estado 2026-12-12 (F0–F4)

- **F0:** repos con remoto privado, rama del consumidor y tags `personajes-3d-2026-12-08` y `lab-2026-12-10`; expediente `mazerpg-lab` en el vault; `forma` 0.4.6 fijado.
- **F1:** contrato genérico en inglés (`contrato/personajes.json`), perfil del consumidor, `Z` por base (goblin) y 352 comprobaciones de contrato.
- **F2:** bundle `0.1.0` validado (`gltf-validator`), determinista (mismo `SHA256SUMS`), sync del consumidor y 24 items en el visor.
- **F3a:** runtime de producción extraído a `runtime/`, vendorizado en el juego; demo `demo/runtime.html`; 6 tests de runtime y golden de matrices.
- **F4:** `taller.py`, README independiente y `rondas.py` sin ruta al consumidor.
- **F5:** rama del consumidor archivada en `origin` con tag `personajes-3d-2026-12-12`; `main` en 2D.
- **Pendiente F3b:** el banco (`Marioneta`/`anim.tpl.html`) aún no usa el runtime; no hay paridad visual medida con el banco.

## Cierre 2026-12-13

- Ronda `20261212a-personajes-3d` cerrada; **F3b aparcado** como deuda (`20261213c`).
- **Decisión de producto:** el cliente recibe **solo el GLB cocinado**; los parches de vértices son autoría/diagnóstico; la edición de producto será por **parámetros de forja** (`20261213b`).
- Loop agéntico (`20261213a`) y editor por parámetros con viewports: propuestas para otra ronda.
- App unificada: `python3 taller.py serve` → Estudio, Objetos, Runtime y Contrato.

## Medición 2026-12-13: ¿parámetros o Sculta-Pipe?

Dos experimentos seguidos, con artefactos y datos en `spike/` (no tocan bundle ni juego). Informes: `spike/informe.md` y `spike/informe-bucle.md`.

**1. Reproducir el `torso` por tres vías** (3 intentos cada una, `qwen3:4b` local):

| vía | válidos | coste medio | mejor IoU frontal |
|---|---:|---:|---:|
| perillas de `forja.py` | **3/3** | 6.411 tok · 101 s | 0,812 |
| Sculta-Pipe a mano | **0/3** | 8.192 tok (truncado) | — |
| Sculta-Pipe + gramática GBNF en el enunciado + `sculta-mcp` | **0/3** | 22.159 tok · 502 s | — |

**Decisión: la receta se queda en `forja.py`.** El modelo no domina el vocabulario del lenguaje (inventa `ellipse`, `translate`, `sample`, `circle`, `material`, ninguna en `forma spec`) y, con la gramática y el compilador a mano, falla en semántica (`revolve` circular para un torso elíptico, coordenadas ×1000). Único que compila: las perillas.

**2. ¿Cierra el bucle de medida lo que falló a ciegas?** Mismo brazo de perillas, 3 intentos × 3 turnos, devolviendo al modelo sus cifras medidas: **0/3 cumple el criterio** (IoU ≥ 0,95 y volumen ±5 %). Mejora un arranque malo (error 57,66 → 0,25) y **hunde uno bueno** (el turno 1 era el mejor; la realimentación devuelve al fallo alturas→radios, de forma determinista). Coste: 22.680 tok · 395 s por intento.

**Consecuencias para el taller:**

- `patches/` sigue fuera de la ruta de producto: el editor de `20261213b` es un **formulario de parámetros** con vista 3D, orto vistas y preview medido.
- **Vocabulario:** en la app y en la documentación viva se dice **parámetro** (y «guardar y actualizar el modelo»); «perilla» y «cocinar» solo sobreviven en los informes del spike como términos históricos.
- Un bucle agéntico (`20261213a`) necesita **memoria del mejor candidato, rechazo de regresiones y reintento del turno inválido**; reenviar la última medida no converge.
- El fallo «alturas `Z` como radios» es sistemático en modelos pequeños: la documentación de cada perilla en el formulario no es cosmética.
- Medir con `forma`: `eval --json --strict` da volumen, bbox, watertight y genus por pieza; `render` **autoencuadra y no tiene alpha** (la silueta se saca por umbral y la comparación se normaliza por bbox).

## Editor por parámetros (2026-12-13)

- `python3 taller.py serve` → pestaña **Parámetros** (`/banco?modo=parametros`): 14 parámetros con su eje, preview por regeneración, tres orto vistas y medidas contra la referencia. `Guardar` escribe `params.json` y cuece `hm.forma`/`hm.glb`.
- **Modelos:** humanos (`hm` → `params.json`, `hf` → `params_hf.json`, 14 parámetros) y las cinco **especies** (`npc/<tipo>.json`): proporciones, alturas, escala/grosor/cabeza y aspecto (piel, ojos, pelo, nariz, boca, orejas, arma). Cada modelo se mide contra **su** torso por defecto. `params_hf.json` reproduce `hf.forma` byte a byte.
- **Especies sin tocar el código:** `forja.py --npc <tipo>` lee `npc/<tipo>.json` (overrides) y `--sin-overrides` da la especie original; un test comprueba que los cinco `.forma` versionados se reproducen idénticos. Los extras de una sola especie (colmillos, ceja, mano, boca/ojo/cuello, sin labios, emisivo del balrog) **también se editan**: van en el bloque «Particularidades», con casilla para `sin_labios` y color para `ojo_emis`.
- `parametros.py` es la fuente del esquema: `eje`, `rango` (envolvente de `BASE`/`PERFILES`/`ESTILO`/`params.json`, ±20 % o ±50 % si solo hay una muestra), `descripcion` con la línea de `forja.py` que la justifica.
- **Tres parámetros inertes**: `talle`, `muslo` y `brazo` se aceptan pero no se leen. El editor los deshabilita en vez de fingirlos.
- **`params.json` estaba desalineado** (`hombros: 4.3`) con el `hm.forma` commiteado (3.62, perfil `m`). Corregido: ahora `params.json` reproduce el torso de referencia (190,137) y el formulario enseña la misma pieza que el Estudio.
- **Guardar y actualizar el modelo** parte del `params.json` completo (conserva `cara`: pelo, nariz, boca, ojos); el editor solo toca los 14 parámetros.
- La vista del editor tiene **3D orbitable** (GLB del preview, sin equipo), tres orto vistas y medidas contra la referencia; el Estudio recoge el modelo guardado al recargar.

## Modelado agéntico (2026-12-14)

- **Qué es:** pedir una pieza en lenguaje natural («tuerca hexagonal M8») y que un LLM la escriba en **Sculta-Pipe**, la compile, la mida y corrija hasta entregarla. Es geometría **nueva**: una pieza que no existe no tiene receta de parametros de la que tirar. Los humanoides siguen por el editor de parámetros.
- **Módulos:** `agente/llm.py` (ollama local/nube, `num_predict=8192`, `thinking` contado), `agente/herramientas.py` (especificación del binario, `eval --json --strict`, materialización GLB + 3 vistas, marcador `ENTREGAR`), `agente/motor.py` (bucle, guardas, presupuesto, traza), `agente/biblioteca.py` (aprobación a `piezas/`), `agente/trabajo.py` (hilo y estado para la app).
- **Protocolo:** bloque de código + informe/error del compilador. **No** tool calling: medido, el modelo nublado llamaba 2/4 veces y con argumentos inventados. El razonamiento agota el presupuesto si `num_predict` es corto (contenido vacío).
- **Guardas:** último candidato válido en `fuente.forma`, no se entrega malla inválida, tres respuestas sin bloque paran, presupuesto 10 turnos · 60.000 tokens · 600 s. Todo en `.preview/agente/<run>/` (traza, estado, informe, GLB, vistas).
- **Aprobación:** `piezas/<nombre>.forma` + `<nombre>-front.png` + entrada en `piezas/index.json` solo al guardar (CLI `--si` o botón de la app). `piezas/` **no** es `items/`: los items son equipo con ranura y posición sobre el cuerpo.
- **La lección de la primera corrida:** el modelo dejó los cuerpos intermedios como piezas de la escena; el render los enseñaba y el genus se sumaba. Se corrigió en el enunciado: los pasos intermedios van en variables `_` (Sculta las trata como locales y no las exporta). Segunda corrida: una sola pieza, genus 1.
- **Evidencia:** `piezas/tuerca-m8.forma` (3 turnos, 1.307 tokens) mide 616,27 mm³, 15,01 × 13,0 × 6,5 mm, watertight, genus 1, 132 vértices. `python3 taller.py test` verde con las seis suites nuevas.
- **El enunciado lleva un ejemplo que compila** (2026-12-14, tras la primera espada): la traza gastó 4 de 6 turnos en sintaxis inventada (`//`, cabecera `g/espada`, `group` sin lista, `ñ`). Con un ejemplo mínimo en el enunciado y cuatro reglas (ASCII, `#`, grupo en línea aparte, `bevel` sin `segs`), la misma petición pasó de **6 turnos y 1.711 tokens a 1 turno y 433 tokens**. `test_prompt_con_ejemplo_valido` compila el ejemplo del enunciado: si se queda obsoleto, se pone rojo.
- **Orientación y unidad** (2026-12-14, tras la primera espada): la 3D enseñó lo que las orto vistas no: la espada estaba tumbada (617 en Y) y con **3 sólidos separados**. El informe publica ahora `components` y el enunciado fija Z arriba (`extrude2d` extruye en Z: perfila en XY y `| rot(90,0,0)`); la app enseña la columna «sólidos». La unidad se exige **a la pieza que se entrega** (`ENTREGAR`): si esa tiene varios sólidos, la entrega se rechaza una vez y el modelo la une. El resto de partes queda como aviso y no frena el bucle: el coche tenía las 4 ruedas con 2 sólidos y pasó de **4 turnos y 7.609 tokens a 1 turno y 1.398**. Con la espada, de pie y unida: **285 tokens**; con el brief diciendo dónde va el mango, **517** y correcta. Lo que sigue siendo juicio humano es la colocación semántica de cada parte.
- **Visor 3D en la pestaña** (2026-12-14): el cuadrante que estaba vacío pinta el GLB de la corrida (three.js, `GLTFLoader`, `OrbitControls`, entorno de sala); normaliza por la dimensión mayor, lo apoya en la rejilla y empuja el entorno según el metalness para que el acero no salga negro.

## Pendiente, con la decisión que hace falta

| tema | qué falta | decisión abierta |
|---|---|---|
| Armadura rígida | Con el peto puesto, al inclinarse se ve la túnica entre peto y quijotes | ¿Pieza de cintura en el peto (articular la armadura) o dar el peto por bueno? |
| Parche al juego | El cliente recibe **solo el GLB cocinado** | Decidido 2026-12-13: se cuece en el GLB; el parche de vértices queda como diagnóstico, no como entrega. La edición de producto será por **parámetros de forja** |
| Vértices en cuerpos | Solo objetos (352-649 vértices, sin rig) | Herramienta de diagnóstico, no ruta de producto; mover un vértice del tronco puede abrir la costura con la pelvis |
| `torsoY` y `hoja` sin asa | Se animan pero no se pueden tocar | ¿Asa nueva en el maniquí? |
| Zoom a primer plano | El objetivo está en la cadera: el mínimo deja al personaje al 75 % | ¿Subir `controls.target` al pecho? Cambia la órbita |
| Esqueleto, minotauro, balrog | Regenerados con el eje 14,2, sin medir | — |
| Rodilla sin tope articular | 6 rad de un tirón al arrastrar | El resolutor nuevo ya tiene tope; falta aplicarlo |
| Bucle con modelo local | Solo hay corrida real con la nube; el 4B gasta ~20× tokens en el bucle de parámetros | ¿Vale el local para geometría o se queda como opción de laboratorio? |
| Pieza como equipo | `piezas/` es pieza suelta; `items/` pide ranura, posición sobre el cuerpo y manifiesto | ¿Ranura genérica para objetos o integración a mano de cada pieza? |
