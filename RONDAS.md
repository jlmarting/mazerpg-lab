# Registro de rondas — mazerpg 3D

Una fila por commit, en orden cronologico, mezclando **los dos repos** (juego y
laboratorio): cada ronda suele tocar los dos y mirandolos por separado se pierde
la mitad de la historia.

La ultima columna es la cifra medida, copiada del mensaje del commit. Vacia
significa que ese commit no llevo medida, y eso tambien es informacion.

**No se escribe a mano**: se regenera con `python3 rondas.py` (por defecto, los
ultimos 3 dias; `--dias N` para mas).

| cuando | repo | commit | que | cifra medida |
|---|---|---|---|---|
| 07 23:21 | juego | `191be37` | fix(modelos): la mano agarra por la empuñadura, pegada a la cruz | Medido sobre el modelo, no a ojo. El puño ocupa z 8,46-9,66: |
| 07 23:30 | juego | `e76e67c` | feat(render): escudo a la espalda cuando no hay combate | - Primero lo puse a z 12,60 (altura de cadera) y quedaba como un mandil; subido |
| 07 23:34 | juego | `2b3d531` | feat(modelos): escudo +70% de diametro, montado en el antebrazo | - Diametro 6,40 -> 10,88 (radio 3,20 -> 5,44, x1,70 exacto). El campo y el umbo |
| 07 23:41 | juego | `39f8ffd` | fix(render): la defensa con escudo cubre el torso de frente | movia de x -0,03 al barrer homLz de -0,28 a 2,00). |
| 07 23:57 | juego | `bcc7985` | feat(modelos): balrog flamigero - alas, cuernos, ojos y fuego | - Alas de murcielago: envergadura 8,2 -> 14,2 (+73%) y borde inferior |
| 07 23:59 | juego | `3e6e241` | revert(modelos): balrog como estaba | carnaval: fuera. Vuelve el balrog de antes (cuernos de 2,60+2,30, alas de 8,2, |
| 08 07:07 | juego | `a8168a7` | fix(render): los muertos caian de pie | - Renderer3D: si el cadaver no tiene arte de sprite, en vez de salir por el |
| 08 07:11 | juego | `a85080e` | fix(render): los efectos estaban congelados | -90 grados en X. |
| 08 07:15 | juego | `0f19f7d` | feat(render): el torbellino pega un golpe y gira 360 grados | vertical en 0,8 s (lo que dura el efecto). La vuelta entra y sale suave |
| 08 08:04 | juego | `8b68c16` | feat(modelos): armadura completa y mochila | Verificado en el juego: con peto, las 9 piezas de armadura aparecen y la mochila |
| 08 08:15 | juego | `3c4aa7b` | feat(modelos): armadura de placas completa (13 tipos, 38 mallas) | muslo mide 3,64 de ancho y la placa 2,35, o sea que dejaba el 35% del ancho y el |
| 08 08:25 | juego | `c9e750a` | fix(modelos): armadura cerrada - casco, cintura y pelo | Verificado en el juego: con casco el pelo se oculta y sin casco vuelve; los 14 |
| 08 08:26 | juego | `c3a2c28` | test(personajes3d): el pelo va a su propio grupo |  |
| 08 08:49 | juego | `13cfd80` | fix(render): luz que no salta, suelo sin agujeros y barra de vida propia | - ANTORCHAS: las 4 luces se reasignaban a las antorchas mas cercanas al cambiar |
| 08 08:52 | juego | `f5c281a` | refactor(render): fuera los desniveles del suelo | Las zonas de 12x12 celdas subian o bajaban hasta 28 cm y costaban mas de lo que |
| 08 09:00 | juego | `62c189a` | fix(render): la linterna vuelve a ir sobre el heroe | personaje, o sea con la del fotograma anterior. Medido andando: 1,3 celdas de |
| 08 09:07 | juego | `885f0e1` | fix(render): el suelo ya no se queda negro (base de la niebla compartida) | LA CAUSA: `fogable.base` era EL MISMO Float32Array que el atributo `color` de la |
| 08 09:22 | juego | `295f11b` | feat(modelos): heroína 3D con cara y silueta propias | Perfil `f` de la forja, más allá de la silueta que ya tenía (hombros 3,30 vs |
| 08 09:31 | juego | `3ce6773` | feat(heroina): proporciones pedidas (cintura, cadera, altura, brazos, ojos, pelo, hombros, pecho) | cintura   2,38 -> 2,10  (-12%) |
| 08 09:45 | juego | `46a30c2` | feat(equipo): items con ranura y material — la clase deja de estar en el modelo | CATÁLOGO (20 items, 15 ranuras) |
| 08 11:01 | juego | `8e99e4f` | fix(modelos): capirote, capucha, tunica, cinturon y baston no llegaban al rig | 74/74 specs, tsc limpio, build ok. |
| 08 11:11 | juego | `05011d3` | feat(equipo): banco en modo "vestir" + arco y carcaj como items | - la capucha envolvía la cabeza como un saco: bajada a 1,15x el cráneo. |
| 08 11:22 | juego | `3e11198` | feat(equipo): capucha grande de verdad, cubre el cráneo y abre la cara | cuello. Ahora va por fuera (radio 1,6x el cráneo) y el perfil de los anillos |
| 08 11:30 | juego | `a7d498a` | feat(arco): arco con tamaño y orientación correctos para el disparo | El arco medía 6 unidades (un palito) y tenía las puntas hacia delante, con la |
| 08 11:45 | juego | `5107f55` | feat(equipo): fuera "arquera" — es el explorador con cuerpo femenino | los avatares guardados sin `equipo3d`. |
| 08 11:52 | lab | `97941e9` | chore(banco): versionar las fuentes del laboratorio |  |
| 08 11:59 | lab | `8acee0c` | feat(arnes): medidor de encaje + guanteletes y cinturon visibles | medir.py mide proporciones, simetria y validez desde el .forma (forma-3d eval). |
| 08 11:59 | juego | `591a1e3` | fix(equipo): guanteletes y cinturon fuera de la ropa | Los guanteletes estaban dentro del brazal (5 px visibles) y el cinturon bajo el |
| 08 12:00 | lab | `3bcfc39` | chore(historial): linea base de proporciones de los 7 personajes | Todas las figuras son 4,59 cabezas con el rig actual: hombros de 1,82 cabezas |
| 08 15:06 | lab | `bf33bc6` | feat(forja): 6,5 cabezas + hombros del heroe a 3,62 |  |
| 08 15:06 | juego | `7b9ff90` | feat(cuerpo): proporcion 6,5 cabezas (antes 4,59) | La cabeza se encoge a 0,708 SOBRE LA CORONILLA, no sobre el cuello: así el alto |
| 08 15:18 | lab | `72988e6` | fix(forja): barbilla nueva para el cuello; regen con --cuerpo-solo; medir mide huecos |  |
| 08 15:18 | juego | `ae12961` | fix(rig): el pelo pivota con la cabeza y la cabeza se apoya en el cuello | JUEGO — `pivoteDe()` devolvía [0,0,0] para 14 grupos (pelo, mochila, guantes, |
| 08 15:25 | lab | `a876694` | feat(forja): esqueleto de 6,5 cabezas (Z nuevo) y capucha en espacio de cabeza |  |
| 08 15:25 | juego | `10781bc` | feat(rig): esqueleto de 6,5 cabezas de verdad, no una cabeza encogida | Encoger la cabeza y dejar el cuerpo de 4,6 cabezas no cambia las proporciones: |
| 08 15:37 | lab | `7d2f68e` | feat(banco): servidor en vivo con recarga automática | la pestaña se recarga sola. Se acaba el ?v=NNN y los 3,8 MB de base64 en cada |
| 08 15:54 | lab | `f8e4579` | feat(forja): cuello fino, cabeza por especie; servir.py usa las fichas; captura de errores en el banco |  |
| 08 15:54 | juego | `728197b` | feat(personajes): cuello fino y cabeza por especie | El cuello humano era una columna (radio 1,15x el del cuello declarado): ahora |
| 08 18:39 | lab | `d1e7206` | feat(forja): Z por especie, nariz ganchuda, orejas de punta, mandibula y colmillos en la cabeza |  |
| 08 18:39 | juego | `d9869e4` | feat(goblin): cuerpo de bicho y cara que no es humana | barbilla de destino sale del cuello de ESE cuerpo (`cuello + 1,15`), no de una |
| 08 18:48 | lab | `33eb180` | feat(forja): joroba por anillos, brazos hasta la rodilla, ojos y orejas grandes |  |
| 08 18:48 | juego | `961f6d6` | feat(goblin): espalda encorvada, brazos hasta la rodilla, ojos y orejas grandes | (`hunch(z)`), así que hombros y cuello quedan 2,2 por delante de la cadera. |
| 08 18:57 | lab | `d3c29b3` | feat(forja): goblin -20% alto, torso girado 20, cuello triple, boca sin labios |  |
| 08 18:57 | juego | `26a3c63` | feat(goblin): -20% de alto, torso girado 20°, cuello triple y boca sin labios | - Alto: escala 0,78 -> 0,624 y FICHAS del banco 0,767 -> 0,614 (el banco |
| 08 19:00 | lab | `5c25009` | fix(banco): el manifiesto del servidor no llevaba `ataque` |  |
| 08 19:32 | lab | `b779fec` | feat(banco): editor de poses - arrastrar articulaciones y guardar | - La ganancia px->canal se MIDE en caliente (se empuja cada canal +0,2 y se ve |
| 08 19:42 | lab | `36e1d76` | feat(banco): maniqui de posado aparte, coloreado por cadenas | - El panel se reengancha al personaje en curso cada 600 ms: cambiar de modelo ya |
| 08 19:53 | lab | `201b3a6` | fix(personajes): el antebrazo medía la mitad de lo que debía | Z tenía muneca a 14,0 con el codo a 16,3: antebrazo 2,3 frente a un brazo de |
| 08 19:53 | juego | `81fdad0` | fix(personajes): muneca 14,0 -> 11,9, el antebrazo medía la mitad |  |
| 08 19:57 | lab | `de7ab25` | fix(maniqui): fuera el nudo 'pecho'; el tronco gira en la CINTURA | cuello. Se elimina el nudo intermedio (estaba al 55% del tronco, un punto que no |
| 08 20:05 | lab | `9e947b4` | fix(maniqui): lienzo al cambiar de alto y agarre de 24 px | alto, cada frame dibujaba con otra altura y se apilaban las leyendas (7 filas |
| 08 20:08 | lab | `4e98124` | feat(personajes): rotula_cintura, la junta que tapa el corte al inclinar | El tronco pivotaba bien (16,9) pero la costura se abria: tronco y pelvis son dos |
| 08 20:08 | juego | `61e9a89` | feat(personajes): rotula_cintura, la junta del tronco y la pelvis |  |
| 08 20:16 | lab | `ebc78be` | fix(personajes): la pieza 'pelvis' existia y se tiraba a la basura | 74/74, tsc limpio, build 4,62 s. |
| 08 20:16 | juego | `9b7184a` | fix(personajes): la pieza pelvis se descartaba por no estar mapeada |  |
| 08 20:18 | juego | `8a82ac4` | feat(personajes): grupo 'pelvis' en el rig del juego | - pivoteDe: case 'pelvis' -> [0, y(Z.cadera), 0], la linea de las caderas |
| 08 20:21 | lab | `6adebd6` | fix(banco): la pieza pelvis tumbaba la escena entera; encuadre del maniqui | - un grupo mapeado sin entrada en la tabla de pivotes hacia `o[0]` sobre |
| 08 20:40 | juego | `f84352b` | fix(personajes): la malla de la pelvis se montaba en el proto y no en el rig | pelvis_mallas en el grupo:            0  -> 1 |
| 08 20:41 | lab | `8e874d0` | feat(forja): pelvis hasta la cintura y rotula de tela; arnes de medida del rig | - pelvis: anade dos anillos por encima de la cadera (cintura-1,10 y |
| 08 20:51 | lab | `c7ff473` | feat(forja): gambeson de tela (ranura torso) y falchion de acero (ranura arma) | - gambeson_tela: loft acolchado, rx 4,60 frente a 4,53 de la bola del hombro y |
| 08 20:51 | juego | `2c7cb4a` | feat(personajes): gambeson de tela y falchion de acero como items | Gambeson (ranura torso, tela, 5 piezas) y falchion (ranura arma, acero, 4): |
| 08 20:51 | lab | `8ba4649` | chore(items): manifiestos y .forma regenerados con gambeson y falchion (24 items por genero) |  |
| 08 21:33 | lab | `e74263a` | fix(rig): el tronco pivota en la espina (14,2), no en la cintura estrecha (16,9) | - Z['espina'] = 14,2, 0,3 sobre la cadera (por especie: cadera+0,3, el goblin |
| 08 21:33 | juego | `dcacc97` | fix(personajes): el tronco pivota en la espina (14,2), no en la cintura (16,9) | - Z.espina = 14,2, en pareja con la forja y con los .joints.json regenerados. |
| 08 21:52 | lab | `d7ae193` | fix(banco): la pelvis va en su pivote y la consola da la marioneta dibujada | sin pivote la ponía en (0,0,0) y su geometría —milímetros absolutos, sube |
| 08 22:02 | lab | `ab38456` | feat(mani): nudos de cabeza, punta del pie y mano en el maniquí | verdad en el banco (heroe, 26 px por arrastre, `__mani.nudos/arrastrar`): |
| 08 22:08 | lab | `2d25a61` | feat(banco): vista de alambre para indicar ajustes | Se aplica a las 35 mallas del personaje en curso (materiales en uso, no los |
| 08 22:10 | lab | `a1ff02b` | fix(maniqui): zoom de rueda proporcional al delta, no factor fijo por evento | 'Con la rueda estoy al maximo o al minimo': un raton manda 6-8 eventos por |
| 08 22:25 | lab | `242a7ec` | banco: tipografia de 11 a 15px en toda la UI y slider de zoom de la escena | titulo de panel ............  9,5 -> 15 px |
| 08 22:34 | lab | `882103e` | banco: nudos 3D, los pivotes del rig sobre el modelo | · color por cadena, los MISMOS hex del maniquí: tronco #7fc79a, |
| 08 22:47 | lab | `0ab7ef5` | banco: el manifiesto de items lleva genero, ranura, nombre y tamaño | Los 48 items (24 por género) ya se sirven con estos campos; el camino de |
| 08 22:48 | lab | `2319188` | banco: modo objetos — los 24 GLB sueltos con encuadre por caja y medidas | misma del cuerpo: 1 unidad de escena = 30 de forja). El encuadre sale de la |
| 08 23:01 | lab | `55684dd` | banco: inspeccion de vertices en modo objeto (seleccionar y leer, sin editar) | proximo AL PUNTO DE IMPACTO EN PANTALLA con 16 px de tolerancia: pinchar el |
| 08 23:08 | lab | `8f162b2` | banco: editar vértices a mano — arrastre con gizmo y parche JSON por pieza | 1 px = 0,000017 GLB = 0,017 u de forja = 0,14 % del alto de la espada |

Total: 74 commits (34 laboratorio, 40 juego) en los ultimos 2 dias.
