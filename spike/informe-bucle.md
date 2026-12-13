# Informe — ¿cierra el bucle de medida lo que falló a ciegas?

**Ronda:** `20261213c-loop-parametros-medida` · **Fecha:** 2026-12-13
**Hipótesis a probar:** «el bucle de medida es la condición para que funcione» — frase con la que se cerró el spike `20261213b` sin medirla.
**Diseño:** el mismo brazo de parámetros del spike (mismo brief, mismas 14 perillas, mismo arnés), con **una sola variable nueva**: después de cada intento el modelo recibe las cifras medidas de su propio intento y corrige. 3 intentos × 3 turnos.

---

## Respuesta

**Un bucle ingenuo no cierra el bucle.** 0 de 3 intentos cumple el criterio (IoU frontal ≥ 0,95 **y** volumen ±5 %). Y lo más informativo: **cuando el turno 1 ya era bueno, la realimentación lo empeoró** en 2 de 3 intentos, devolviendo al modelo al mismo error de siempre (leer las alturas `Z` como radios).

Hay señal, sí, pero solo en una dirección: un candidato malísimo se acerca mucho en tres turnos (intento 2: error compuesto 57,66 → 0,25, **−99,6 %**). Lo que no hay es estabilidad.

**Consecuencia para las propuestas:** el editor de `20261213b` no se ve afectado (un humano moviendo perillas con preview no depende del bucle). Lo que cambia es el contrato de `20261213a`: el agente necesita **memoria del mejor candidato y rechazo de regresiones**, no un «reenviar la última medida».

---

## Resultados

| Intento | Turnos | E₁ | E₂ | E₃ | Mejor | Mejora | Criterio |
|---|---:|---:|---:|---:|---:|---:|---:|:--:|
| 1 | 3 | **0,342** | inválido | 57,996 | 0,342 (t1) | 0,0 % | no |
| 2 | 3 | 57,661 | 2,924 | **0,246** | 0,246 (t3) | **−99,6 %** | no |
| 3 | 3 | 0,888 | inválido | 57,996 | 0,888 (t1) | 0,0 % | no |

`E = (1 − IoU frontal) + |ratio de volumen − 1| + Δsize/100`. Referencia: `vol=190.137`, `size=[7.24, 4.92, 8.95]`.

Coste: 22.474 · 23.018 · 22.548 tokens (media 22.680) y 376 · 399 · 410 s (media 395 s). Para comparar, el brazo (a) del spike, a ciegas y con un solo turno: 6.411 tokens y 101 s de media.

### Lo que se midió en cada turno (cifras reales)

| Turno | volumen | ratio | caja | IoU frontal | Δsize % | E |
|---|---:|---:|---|---:|---:|---:|
| 1.1 | 164,22 | 0,864 | `[7.24, 5.10, 8.95]` | 0,831 | 3,7 | 0,342 |
| 2.1 | — | ~57 | — | — | — | 57,661 |
| 2.2 | — | ~3 | — | — | — | 2,924 |
| 2.3 | 173,23 | 0,911 | `[7.24, 5.10, 8.95]` | 0,880 | 3,7 | 0,246 |
| 3.1 | 261,55 | 1,376 | `[8.41, 7.33, 8.95]` | **0,977** | 48,9 | 0,888 |
| 1.3 = 3.3 | — | ~58 | — | — | — | 57,996 |

Dos observaciones que ordenan la lectura:

1. **La caja queda casi clavada** (Δsize 3,7 %: solo la profundidad, 5,10 frente a 4,92) mientras el volumen se queda un 14 % corto. El modelo acierta el contorno y falla el relleno: los anillos intermedios no son los que toca.
2. **El intento 3 turno 1 pasó la IoU (0,977) pero no el volumen (+38 %).** Es la primera vez en toda la serie que se supera el umbral de forma: el criterio de dos condiciones evita coronar una pieza hueca o inflada.

### La regresión, en detalle

Los turnos 3 de los intentos 1 y 3 producen **exactamente los mismos parámetros** (`hombros 21.6`, `cadera 13.3`, `cintura 16.9`, `pecho 19.3`, `cuello 22.25`, `talle 16.9`) y por eso el mismo error (57,996). Son las alturas `Z` de la tabla de anillos usadas como radios: el mismo fallo del spike, ahora **inducido por la realimentación**.

Mecanismo probable: el turno 2 recibió un aviso de que su intento no se pudo medir, y al volver al brief con más números encima releyó la tabla de anillos por la columna equivocada. No es aleatorio: es determinista con `temperature=0.2`.

---

## Límites

- **El bucle era ingenuo a propósito:** reenvía la última medida, sin memoria del mejor y sin rechazar regresiones. Un bucle con esas guardas es otro experimento (ver «Siguiente»).
- **El turno inválido arrastra:** en los intentos 1 y 3 el turno 2 no se pudo medir (JSON o forja), y el turno 3 se fue al garete. Un bucle de producción tendría que reintentar el mismo turno, no consumir presupuesto.
- **Modelo y pieza:** `qwen3:4b`, un torso, 3 intentos. No se probó un modelo mayor.
- **La realimentación es solo numérica** (volumen, ratio, caja, IoU): no se le dice qué perilla tocar. Es lo que fija el plan; un bucle que además proponga la perilla es otro diseño.

## Siguiente (no hecho aquí, a decisión del mando)

1. **Bucle con guardas:** mantener el mejor candidato, rechazar el turno que empeora, reintentar el turno inválido. La evidencia del intento 2 dice que hay señal para converger; las guardas evitarían la regresión de los intentos 1 y 3.
2. **Documentación de perillas en el brief** (qué es `hombros`: un radio, no una altura) y volver a medir. El fallo de alturas→radios es sistemático y se corrige con una línea de texto, no con más cómputo.
3. Con cualquiera de las dos, repetir con un modelo mayor para separar «modelo pequeño» de «técnica».

## Reproducir

```bash
cd ~/mazerpg-lab
python3 -m spike.test_bucle            # 3 ok
python3 -m spike.bucle --n 3 --turnos 3
```

Evidencia: `spike/out/bucle.json` (trayectorias y medidas), `spike/out/buc{i}-{turno}.json` (respuesta cruda de cada turno), `spike/out/buc{i}t{turno}.spec.json` (perillas propuestas) y `spike/out/buc{i}t{turno}-torso.forma` (pieza medida).
