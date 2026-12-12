# Registro de rondas — taller de personajes 3D

Una fila por commit del taller, en orden cronológico. La última columna es la
cifra medida, copiada del mensaje del commit. Vacía significa que ese commit no
llevó medida, y eso también es información.

**No se escribe a mano**: se regenera con `python3 rondas.py` (por defecto los
últimos 3 días; `--dias N` para más). `--juego RUTA` añade el historial de un
consumidor para la vista mezclada; el taller no depende de esa ruta.

| cuando | repo | commit | qué | cifra medida |
|---|---|---|---|---|
| 09 23:14 | lab | `af443a4` | docs: registro de rondas generado desde git, los dos repos en orden |  |
| 09 23:14 | lab | `19dc56b` | docs: lo descartado y por que, y los fallos conocidos sin arreglar |  |
| 09 23:17 | lab | `aae40bf` | docs: traspaso — peticiones, invariantes y pendientes para retomar en frio |  |
| 09 23:56 | lab | `3d81664` | anim: clips de claves con tiempo y easing — el muelle deja de ser la animacion | 0..duracion y lectura del tiempo; API __anim.clip para medir. Con clip activo la |
| 10 00:06 | lab | `8565b2d` | anim: validador de movimiento — mide patinaje, suelo, flotacion y centro de masa | Marioneta. Contraste con `__anim.clip.nudo()` en el banco: 135 contrastes |
| 10 00:16 | lab | `dcab151` | anim: moonwalk en bucle — el deslizamiento intencionado se MIDE, no se perdona | `deslizamiento` en el FORMATO: [[t0,t1],...] o {izq:[[..]], der:[[..]]}. |
| 12 18:26 | lab | `219a26c` | docs(toolchain): fija forma 0.4.6 (sculta) y el comando de compilación |  |
| 12 18:32 | lab | `1a0f018` | feat(contrato): contrato genérico en inglés y perfil de demo |  |
| 12 18:33 | lab | `842f415` | fix(demo): conserva la altura de visor del goblin (0,614), no la del consumidor |  |
| 12 18:43 | lab | `41afc91` | feat(export): bundle versionado, validación y demo (F2) |  |
| 12 19:01 | lab | `36e3954` | feat(runtime): núcleo de personajes compartido (F3a) |  |
| 12 19:05 | lab | `41a81d9` | feat(cli): taller.py, README independiente y rondas sin consumidor (F4) |  |
| 12 19:06 | lab | `c424764` | feat(cli): contract admite --out para builds limpios |  |
| 12 19:09 | lab | `b0e79da` | docs(traspaso): F5 archivado y F3b pendiente |  |

(14 taller, 0 consumidor) en los últimos 3 días.
