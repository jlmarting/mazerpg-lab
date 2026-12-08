# banco de pruebas · personaje modular 3D

Port a 3D de los personajes de mazerpg. **No toca el repo**: todo vive en `~/mazerpg-lab/`.

```
brave-browser ~/mazerpg-lab/lab.html
```

## Qué hay

| fichero | qué es |
|---|---|
| `forja.py` | **la fuente**. Genera el personaje desde parámetros (género, proporciones) y emite `.forma` + `.joints.json` |
| `hm.forma` / `hf.forma` | hombre y mujer generados (49 piezas, 6.336 tris con todas las variantes) |
| `hm.glb` / `hf.glb` | export para three.js |
| `lab.html` | banco: género, rostro, equipo, estados, cámara, A/B contra el sprite |
| `guerrero.forma` | versión anterior (caja con yelmo). Se conserva como referencia |

## La idea: una sola máquina para todo

```
perfil (género, proporciones) ──forja.py──► .forma ──forma eval──► .glb + joints.json
                                   │
                                   └─ variantes de rostro y equipo salen en el MISMO glb
```

- **Género** = un perfil de proporciones (hombros, cintura, cadera, pecho, cuello, mandíbula). Mismo molde, otras medidas.
- **Rostro personalizable** = variantes como nodos: 5 pelos, 3 narices, 3 bocas, 4 colores de ojo. El juego enciende la que toque; no se reexporta.
- **Color de ojos** = tinte del material, no geometría nueva.
- **Equipo** = ranuras (casco, peto, espada, escudo) que se muestran u ocultan.
- **Articulaciones** salen del mismo generador (`joints.json`): nunca se desincronizan al cambiar proporciones.

## Medidas

| | valor |
|---|---|
| piezas por GLB | 49 (cuerpo 16 + cabeza 9 + variantes 10 + equipo 14) |
| triángulos por GLB | 6.336 (todas las variantes incluidas) |
| malla visible en juego | ≈ 3.300 tris |
| draw calls por personaje | ≈ 10 (con pasada de sombra) |
| altura de la figura | 0,60 celdas (billboard real: 0,58) |

## Reglas de capa

- Casco puesto → se oculta el pelo (si no, atraviesa el yelmo).
- Peto con holgura sobre el torso (+0,2 a +0,3 de radio); si va pegado, el cuerpo asoma y parpadea.

## Trampas encontradas

- **El exportador glTF saca METROS.** El script está en mm: hay que escalar el modelo ×1000 al cargar.
- **GLTFLoader deduplica nombres**: `cresta` y `cresta_1`. Emparejar quitando el sufijo `_\d+`.
- **`rot()` gira sobre el origen del mundo**, no sobre la pieza: las orejas salían volando por eso. Se construye en local, se rota, se traslada.
- **Una pieza sin asignar a variable desaparece**: `forma eval --scene` nombra los nodos por el nombre de variable; las expresiones sueltas caen en `result` y solo sobrevive la última.
- **`alphaTest` sin mipmaps se come el sprite** a distancia.
- **La cámara no puede estar dentro de un muro**: a y < 0.85 hay que quedarse dentro del pasillo o no se ve nada.

## NPCs (5 tipos, mismo esqueleto)

```
python3 forja.py --npc goblin    --salida npc_goblin
python3 forja.py --npc esqueleto --salida npc_esqueleto
python3 forja.py --npc orco      --salida npc_orco
python3 forja.py --npc minotauro --salida npc_minotauro
python3 forja.py --npc balrog    --salida npc_balrog
```

| tipo | tris | escala | rasgos |
|---|---|---|---|
| goblin | 3.752 | ×0,82 | orejas grandes, colmillos, cresta, daga |
| esqueleto | 3.792 | ×0,95 | sin orejas, cuencas negras, 4 costillas, columna, espada oxidada |
| orco | 3.752 | ×1,12 | hombros 5,05, mandíbula 1,24, colmillos, hacha |
| minotauro | 3.776 | ×1,28 | cuernos en 2 tramos, hocico, pezuñas, cola, hacha grande |
| balrog | 3.604 | ×1,50 | cuernos grandes, alas de membrana, ojos emisivos, hoja de fuego |

Lo que cambia entre tipos: perfil de proporciones, color de piel, rasgos
(`orejas`, `ojo_r`, `ceja_g`, `grosor`) y el arma. La Z de las articulaciones
NO cambia: los cinco comparten rig, así que la animación es la misma.

## Trampas de los sprites de NPC (aprendidas a golpes)

- El sheet `npcs.png` **sí tiene alfa**, pero cada celda trae además un fondo
  negro opaco: en el juego se dibuja con **blending aditivo** (el negro suma
  cero). Con blending normal salen cajas negras.
- Las celdas de NPC son de **15×15 px**, la mitad que el jugador (32×32): en
  pantalla van muy ampliadas y de ahí el aspecto de pegatina.
- Recortar un frame con `texture.repeat/offset` sobre el sheet no respetó el
  alfa; pintar el frame en un `canvas` y usar `CanvasTexture` sí.

## Movimientos (banco `anim.html`)

Cinco estados × cinco tipos, **sin clips horneados**: el estado manda y las
articulaciones se resuelven por código. Añadir un estado es escribir código,
no hornear un GLB.

| estado | qué hace |
|---|---|
| quieto | respiración y balanceo, ritmo por tipo |
| andar | ciclo de piernas + contrabalanceo de brazos, amplitud por tipo |
| atacar | armado / golpe / vuelta, con estilo propio |
| defender | escudo arriba, peso atrás |
| caer | colapso con giro en el suelo |

Estilos de ataque por tipo (en `ATAQUES`):

| tipo | ataque | ritmo |
|---|---|---|
| goblin | estocada | rápido (1,15) |
| esqueleto | tajo vertical | normal (0,95) |
| orco | hachazo lateral | pesado (0,85) |
| minotauro | mazazo a dos manos | lento (0,70) |
| balrog | barrido amplio | muy lento (0,62) |

13 articulaciones por personaje: cadera/rodilla/tobillo y hombro/codo/muñeca
por lado, más cuello y torso. Todos los tipos comparten la Z de las
articulaciones, así que el mismo código anima a los cinco.

### Equipo

Cada NPC tiene ya las piezas de equipo como nodos independientes: casco (5
piezas), peto, escudo y arma. Se encienden y apagan por separado. El arma es
propia de cada tipo (daga, espada oxidada, hacha, hacha grande, hoja de fuego).

Ojo con el yelmo: el del jugador le queda grande a un NPC. En el banco se
escala 0,94 y aun así tapa la cara; por eso el visor arranca con el equipo
apagado.
