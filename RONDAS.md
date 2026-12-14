# Registro de rondas — taller de personajes 3D

Una fila por commit del taller, en orden cronológico. La última columna es la
cifra medida, copiada del mensaje del commit. Vacía significa que ese commit no
llevó medida, y eso también es información.

**No se escribe a mano**: se regenera con `python3 rondas.py` (por defecto los
últimos 3 días; `--dias N` para más). `--juego RUTA` añade el historial de un
consumidor para la vista mezclada; el taller no depende de esa ruta.

| cuando | repo | commit | qué | cifra medida |
|---|---|---|---|---|
| 12 18:26 | lab | `219a26c` | docs(toolchain): fija forma 0.4.6 (sculta) y el comando de compilación |  |
| 12 18:32 | lab | `1a0f018` | feat(contrato): contrato genérico en inglés y perfil de demo |  |
| 12 18:33 | lab | `842f415` | fix(demo): conserva la altura de visor del goblin (0,614), no la del consumidor |  |
| 12 18:43 | lab | `41afc91` | feat(export): bundle versionado, validación y demo (F2) |  |
| 12 19:01 | lab | `36e3954` | feat(runtime): núcleo de personajes compartido (F3a) |  |
| 12 19:05 | lab | `41a81d9` | feat(cli): taller.py, README independiente y rondas sin consumidor (F4) |  |
| 12 19:06 | lab | `c424764` | feat(cli): contract admite --out para builds limpios |  |
| 12 19:09 | lab | `b0e79da` | docs(traspaso): F5 archivado y F3b pendiente |  |
| 12 19:09 | lab | `7919fd2` | docs(traspaso): regenera RONDAS con F4/F5 |  |
| 13 10:10 | lab | `a6256d8` | feat(app): app unificada con pestañas, runtime, bundle e items (F4.1) |  |
| 13 10:25 | lab | `2987ad6` | feat(app): estudio y objetos como vistas; retira bundle/items/contrato |  |
| 13 10:42 | lab | `9e6ba45` | feat(objetos): oculta quién, vértices verdes y contrato legible |  |
| 13 10:43 | lab | `d136028` | fix(app): contrato usa módulo para el await de carga |  |
| 13 11:00 | lab | `16fad22` | docs: cierre de ronda y GLB cocinado (sin parches en cliente) |  |
| 13 11:11 | lab | `0ab0b88` | feat(runtime): contrato para el banco (inspect, multi-raíz, setPose, easings) |  |
| 13 11:13 | lab | `981760b` | refactor(banco): proto por el runtime (mapeo, pivotes, fusión e inspección) |  |
| 13 11:16 | lab | `a8ceba6` | chore(app): el serve anuncia Estudio, Objetos, Runtime y Contrato |  |
| 13 11:16 | lab | `bd12148` | refactor(banco): pose y equipo por el Rig; fuera el esqueleto propio |  |
| 13 11:17 | lab | `c556875` | refactor(clips): un solo muestreador, el del runtime |  |
| 13 11:18 | lab | `bed46a6` | test(paridad): golden poses × equipo y docs del banco sobre el runtime |  |
| 13 11:31 | lab | `5324cc9` | fix(banco): los estados animan (imports de poses y control del maniquí) |  |
| 13 11:46 | lab | `a634394` | feat(sitio): publica el lab en GitHub Pages desde docs/ | - El importmap de demo/ pasa de node_modules/three a unpkg 0.160.0 al |
| 13 16:21 | lab | `80879b8` | refactor(toolchain): acepta `sculta` y `forma` y documenta el rename | `forma-3d` queda deprecado a favor de `sculta-3d` y la documentación usa |
| 13 17:31 | lab | `caab521` | test(spike): arnés de medida de pieza con IoU normalizada por bbox |  |
| 13 18:07 | lab | `a0563f8` | feat(spike): brief común, cliente ollama, MCP y los tres brazos |  |
| 13 18:36 | lab | `4c4b367` | docs(spike): informe con veredicto y tabla reproducible; corrige correr_rango |  |
| 13 18:38 | lab | `6416fc7` | test(bucle): error compuesto y bucle de realimentación de medida |  |
| 13 18:58 | lab | `036e597` | docs(bucle): informe con resultado, regresión reproducida y límites |  |
| 13 19:01 | lab | `61461c4` | docs(traspaso): medición parámetros vs Sculta-Pipe y bucle de medida |  |
| 13 19:02 | lab | `d855777` | feat(parametros): esquema de las 14 perillas, validación y preview medido |  |
| 13 19:02 | lab | `c12e3f4` | docs(bucle): corrige la ruta de la evidencia |  |
| 13 20:32 | lab | `de27e2d` | docs(informe): análisis visual del spike y del bucle con evidencia embebida |  |
| 13 21:13 | lab | `831865a` | feat(spike): backend en la nube, sonda con mapa de perillas e informe ampliado |  |
| 13 21:13 | lab | `7d60bf8` | chore(spike): ignora los artefactos de las corridas en la nube y las sondas |  |
| 13 21:20 | lab | `a2f9306` | feat(app): editor de parámetros con rutas /api/params, panel y tests |  |
| 13 21:21 | lab | `57635b6` | docs(informe): el editor ya está entregado; decisión de modelo registrada |  |
| 13 21:27 | lab | `fe7b66a` | fix(app): el panel de parámetros se explica solo y enseña el cuerpo, no otra pieza |  |
| 13 21:27 | lab | `8ae3338` | docs: preview sin equipo y repaso de usabilidad |  |
| 13 21:34 | lab | `0e8a8e7` | feat(app): el editor ocupa la pantalla y deja fuera el lienzo del Estudio |  |
| 13 21:44 | lab | `e79c3b3` | feat(app): vista 3D orbitable en el editor, distribucción pedida y vocabulario sin jerga |  |
| 13 22:12 | lab | `ccd0edf` | feat(app): vista 3D del Estudio con el preview en vivo y vistas apiladas a la derecha |  |
| 13 22:22 | lab | `7eb0a8d` | feat(app): selector de modelo (héroe/heroína) con referencia propia y params_hf.json |  |
| 13 22:23 | lab | `4418f1d` | test(parametros): cubre modelos y referencia propia; adapta la ida y vuelta |  |
| 13 22:34 | lab | `653817c` | feat(app): editor de especie para los NPCs con overrides en npc/<tipo>.json |  |
| 13 22:42 | lab | `8c65e69` | feat(app): particularidades de especie editables y bloques plegables |  |
| 13 22:50 | lab | `9b2c2b0` | docs: registro de rondas regenerado |  |
| 14 21:24 | lab | `f2e78dd` | feat(agente): cliente ollama local/nube con conteo de tokens y corte |  |
| 14 21:24 | lab | `ed7388a` | feat(agente): compilar, medir y materializar piezas con el compilador real |  |
| 14 21:25 | lab | `c4bbe02` | feat(agente): motor del bucle con guardas, presupuesto y traza |  |
| 14 21:26 | lab | `91c9537` | feat(app): pestaña Modelado con traza en vivo y aprobación a la biblioteca |  |
| 14 21:28 | lab | `0efd148` | feat(agente): biblioteca de piezas con aprobación y CLI taller agente |  |
| 14 21:28 | lab | `f9cd8c4` | docs: bucle de modelado agéntico, protocolo y traspaso |  |
| 14 21:28 | lab | `0a417e8` | feat(piezas): tuerca hexagonal M8 en la biblioteca (evidencia del bucle) |  |

(53 taller, 0 consumidor) en los últimos 3 días.
