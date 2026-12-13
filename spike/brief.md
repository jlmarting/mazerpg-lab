# Brief común del spike — el torso

> Este fichero es **el enunciado**. Los tres brazos reciben este brief y solo cambia la última sección (lo que se le pide al modelo). Si un brazo necesita más información que esto, deja de ser comparables y el spike no vale.

## Qué hay que producir

Una pieza de malla 3D llamada **`torso`** que pertenezca al grupo **`g/torso`**: el tronco de un personaje humano estilizado, de caderas a cuello. Es una **túnica**, no piel.

## Forma

La pieza es un sólido de revolución por secciones: **8 anillos horizontales** de **16 puntos** cada uno, casi elípticos (muestreo uniforme en ángulo), unidos de abajo arriba formando una piel continua, con tapa abajo y arriba.

Eje **Z arriba**, origen en el centro del personaje. Unidades: **unidades forja** (no hay unidades físicas; el personaje completo mide ~22 de alto).

| Anillo | altura Z | semieje X | semieje Y |
|---:|---:|---:|---:|
| 1 | 13.30 | 3.120 | 2.263 |
| 2 | 15.70 | 3.150 | 1.968 |
| 3 | 16.90 | 3.050 | 1.919 |
| 4 | 17.90 | 3.400 | 2.263 |
| 5 | 19.30 | 3.113 | 2.460 |
| 6 | 21.60 | 3.620 | 2.337 |
| 7 | 22.25 | 3.258 | 2.091 |
| 8 | 21.90 | 2.170 | 1.890 |

Lectura de la tabla: los anillos 1–3 son la cadera y la cintura; el 4–5 el pecho; el 6 los hombros; el 7–8 la boca del cuello, que se cierra por dentro (por eso el 8 baja de altura y se estrecha).

## Material y aspecto

- Material: tela (no piel).
- Color base RGB `(0.300, 0.250, 0.210)`; metálico `0.0`; rugosidad `0.95`.
- Sombreado suave por ángulo de `58°` (el casco no debe verse facetado).

## Referencia de medida

La pieza correcta mide, según el compilador:

| Métrica | Valor |
|---|---|
| volumen | `190.137` |
| caja envolvente | `[-3.62, -2.46, 13.30] .. [3.62, 2.46, 22.25]` |
| tamaño | `[7.24, 4.92, 8.95]` |
| vértices | `192` |
| watertight | sí |
| genus | `0` |

## Criterio de aceptación (el mismo para todos)

1. **Compila** sin error y pasa la validación estricta de malla (cerrada, sin agujeros, genus 0).
2. **IoU de silueta ≥ 0,95** en las vistas frontal y superior, comparada con la referencia.
3. **Volumen dentro de ±5 %** de `190.137`.
4. **Invariantes:** la pieza se llama `torso` y está en el grupo `g/torso`.

## Lo que NO se da

- No se da ningún PNG ni imagen de referencia: es un modelo de texto.
- No se da el código actual de la forja ni su fuente `.forma`.
- No se da la lista de primitivas del lenguaje ni su gramática (cada brazo dirá si la recibe o no).
