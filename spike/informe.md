# Informe del spike — ¿parámetros de forja o Sculta-Pipe?

**Ronda:** `20261213b-spike-parametros-vs-pipe` · **Fecha:** 2026-12-13
**Pregunta:** ¿puede un LLM local reproducir el `torso` de `hm.forma` escribiendo Sculta-Pipe con fidelidad y coste suficientes como para mudar la receta del Python al lenguaje?
**Propuestas afectadas:** `20261213a` (loop de modelado agéntico) y `20261213b` (editor de parámetros).

> **Ampliación (mismo día):** este informe mide el protocolo con el modelo local. Repetido con `deepseek-v4.1-flash` en la nube y con un mapa de perillas en el enunciado, el resultado cambia en dos puntos: ver `spike/informe-nube.md`. La conclusión sobre el lenguaje (0/12 compilables) no cambia.

---

## Veredicto

**La receta se queda en `forja.py`.**

- **Las dos vías de lenguaje fallan sin discusión: 0 de 6.** Ni el Pipe escrito a mano (0/3) ni el Pipe con gramática y compilador a mano (0/3) produjeron **una sola** fuente que compile con validación estricta.
- **La vía de parámetros es la única que produce mallas** (3/3 watertight, genus 0, grupo correcto), pero **ningún candidato cumple el criterio**: el mejor llega a IoU frontal 0,81 (umbral 0,95), volumen −6,5 % y una caja 79 % más ancha y profunda de lo debido.
- El fallo de (a) es de **inversión a ciegas**, no de expresividad: el torso de referencia salió de esas mismas 14 perillas. Lo que el modelo no sabe es qué perilla mover para llegar a la forma descrita.

**Consecuencias, en una línea cada una:**

| Propuesta | Consecuencia |
|---|---|
| `20261213b` (editor) | El editor es un **formulario de parámetros** con preview y cocina del GLB. Sculta queda como motor de vistas (`render --view`) y validación (`eval`, `lint`), no como lenguaje de autoría. |
| `20261213a` (loop agéntico) | El contrato de herramientas expone **perillas + medida + captura**; el agente itera sobre números con realimentación, no escribe geometría libre. El bucle de medida pasa de «una opción» a «la condición para que funcione». |

**Queda una incógnita sin probar** (y así se declara): la **decodificación constreñida de verdad**. Ver «Límites».

---

## Criterio (fijado antes de medir, en `20261213a`)

Mudar la receta al lenguaje si (b) o (c) alcanzan **IoU de silueta ≥ 0,95**, **volumen ±5 %**, **invariantes** (pieza `torso`, grupo `g/torso`, watertight, genus 0) y **≤ 1/3 de los tokens** del brazo (a).

Ningún brazo lo cumple. Además, el umbral de tokens no discrimina por sí solo (ver Límites, punto 5).

---

## Método

| Pieza | Configuración |
|---|---|
| Modelo | `qwen3:4b` en ollama, `temperature=0.2`, `num_predict=8192`, `num_ctx=16384`; **3 intentos por brazo** |
| Enunciado | `spike/brief.md`, idéntico para los tres brazos; solo cambia la sección de tarea |
| Pieza | `torso`: loft de 8 anillos × 16 puntos, 192 vértices, 190,137 de volumen, caja `[-3.62,-2.46,13.30]..[3.62,2.46,22.25]` |
| Medida | `forma eval --json --strict` (volumen por pieza, bbox, watertight, genus) + `forma render --view front|top` + IoU de silueta normalizada por altura |
| Coste | `eval_count` del servidor (incluye razonamiento) y reloj de pared hasta la medida |

Los tres brazos, en corto:

- **(a) parámetros** — el modelo emite las 14 claves de la forja; `forja.py` genera el `.forma`; se mide su línea `torso = …`. Tiro único.
- **(b) Pipe a mano** — el modelo escribe Sculta-Pipe desde cero, sin lista de primitivas, sin gramática y sin errores de vuelta. Tiro único.
- **(c) Pipe constreñido** — el modelo recibe la gramática GBNF (`forma spec --gbnf`, 2.209 B) en el enunciado y tiene `sculta-mcp` (`eval` con `strict`) como herramienta; hasta 3 turnos con el error del compilador.

---

## Resultados

Generado por `python3 -m spike.tabla_informe` desde `spike/out/{a,b,c}.json`:

| Brazo | Intento | Tokens | s | Turnos | Válido | Volumen | ratio | Δsize % | IoU front | IoU top | watertight | genus | grupo |
|---|---:|---:|---:|---:|:--:|---:|---:|---:|---:|---:|:--:|---:|:--:|
| a | 1 | 6366 | 101 | — | sí | 8930.01 | 46.97 | 1121.1 | 0.181 | 0.804 | true | 0 | true |
| a | 2 | 7193 | 114 | — | sí | 8625.52 | 45.36 | 1111.4 | 0.180 | 0.804 | true | 0 | true |
| a | 3 | 5675 | 87 | — | sí | 177.72 | 0.93 | 78.8 | 0.812 | 0.804 | true | 0 | true |
| b | 1 | 8192 | 130 | — | **no** | — | — | — | — | — | — | — | — |
| b | 2 | 8192 | 136 | — | **no** | — | — | — | — | — | — | — | — |
| b | 3 | 8192 | 140 | — | **no** | — | — | — | — | — | — | — | — |
| c | 1 | 22661 | 781 | 3 | **no** | — | — | — | — | — | — | — | — |
| c | 2 | 23258 | 395 | 3 | **no** | — | — | — | — | — | — | — | — |
| c | 3 | 20559 | 330 | 3 | **no** | — | — | — | — | — | — | — | — |

Resumen:

| Brazo | Válidos | Tokens (media) | Tiempo (media) | Mejor IoU frontal |
|---|---:|---:|---:|---:|
| (a) parámetros | **3/3** | 6.411 | 101 s | 0,812 |
| (b) Pipe a mano | **0/3** | 8.192 (tope, truncado) | 135 s | — |
| (c) Pipe + gramática + MCP | **0/3** | 22.159 | 502 s | — |

Lectura rápida: el brazo que **no** escribe lenguaje es el único que produce mallas; el que recibe más ayuda (gramática + herramientas) es también el más caro (3,5× el coste de (a)) y no mejora en nada el resultado. Los tres intentos de (c) usaron los 3 turnos disponibles, y en los tres el turno 1 se truncó a 8.192 tokens razonando.

---

## Modos de fallo (con la evidencia)

### (a) Confunde alturas con radios, y pierde la sección elíptica

Los dos primeros intentos leyeron la columna `Z` de la tabla como si fueran anchos: `hombros: 21.60`, `cadera: 15.30`, `cuello: 22.08`. Resultado: cajas de `68.98 × 60.08 × 8.95` (ratio de volumen 46,97 y 45,36) para una pieza que debe medir `7.24 × 4.92 × 8.95`.

El tercero acertó a grandes rasgos en altura (8,95 exacto) pero no en sección: `10.10 × 8.80` frente a `7.24 × 4.92`. Es decir, construyó una pieza **casi circular** donde la referencia es claramente elíptica (aspecto 1,47 frente a 1,15).

Conclusión operativa: el modelo puede manejar la interfaz de perillas, pero **no puede adivinar la correspondencia perilla ↔ forma** sin documentación, ejemplos o vista previa. Eso es exactamente lo que el editor de `20261213b` tiene que darle a un humano, y el bucle de `20261213a` a un agente.

### (b) No conoce el vocabulario del lenguaje

Los tres intentos agotan los 8.192 tokens **antes de cerrar el bloque de código** (`done_reason: length`) y usan primitivas que no existen. Verificado contra `forma spec`: `ellipse`, `translate`, `sample`, `circle` y `material` **no aparecen** en la especificación; sí existen `mat`, `move`, `loft`, `revolve` y `group`.

El fallo es de **vocabulario**, no de geometría: sabe qué forma quiere y describe mal el cómo.

### (c) Con gramática y compilador tampoco; falla en semántica, no en sintaxis

Los tres intentos, con hasta 3 turnos y el error del compilador en la mano:

1. **Turno 1: siempre truncado** a 8.192 tokens razonando (los tres intentos), así que el primer código que llega al compilador es un fragmento.
2. **Topología equivocada:** usó `revolve` con el perfil de los anillos. `revolve` genera un cuerpo de revolución circular; el torso es un loft elíptico. Compilaría y sería otra pieza.
3. **Unidades:** multiplicó las coordenadas por 1000 (`(3120, 1330)` para `(3.12, 13.30)`).
4. **Sintaxis inventada aun con la gramática delante:** `group([...])` con comprensión de listas, `material(...)`, `pipe(...)` y `cyl(...)` con tres argumentos.

Este es el hallazgo que más pesa para la decisión: **el turno 2 de (c) era sintácticamente plausible y semánticamente falso**. Una gramática impuesta habría arreglado la sintaxis y no la pieza.

---

## Límites del experimento (lo que un revisor debe descontar)

1. **La gramática no estaba impuesta al muestreo.** Va en el enunciado; nadie la aplica token a token. Ollama no soporta GBNF y llama.cpp no está instalado. El brazo (c) mide «gramática en el prompt + `eval` como herramienta», **no** decodificación constreñida real.
2. **El brief da geometría.** La tabla de los 8 anillos es, casi, la pieza. Favorece a (b)/(c) en transcripción y perjudica a (a), que debe invertir la relación perilla ↔ anillo. Es una asimetría real y no se corrigió para no inventar un enunciado ambiguo.
3. **Un modelo de 4B, una pieza, tres intentos.** No se probó ningún modelo mayor ni varias piezas.
4. **La IoU superior no discrimina** en esta pieza: cualquier loft de anillos elípticos se ve como una elipse desde arriba. Los tres candidatos de (a) dan ≈ 0,804 con volúmenes de 0,93× a 47×. El peso lo lleva la IoU frontal.
5. **El umbral de tokens no discrimina:** (a) emite 14 números; cualquier brazo que escriba geometría gastará más por construcción. Se reporta el número, no decide.
6. **Fallos del arnés, encontrados y corregidos durante la ronda:** la etiqueta `FRONT`/`TOP` del render entraba en la silueta; dos barridos concurrentes del brazo (c) escribieron los mismos ficheros (se repitió el intento afectado); el cliente de ollama leía un campo vacío con `/api/generate`. Todos están en `status.md` con su corrección.

## Qué NO se puede concluir con este experimento

- Que un modelo mayor, o un agente con bucle de medida, no pueda escribir Sculta-Pipe con solvencia.
- Que la decodificación constreñida (GBNF de verdad) no bastaría para (c): **no se probó**.
- Que los parámetros sean insuficientes para expresar el torso: el torso de referencia **salió** de esas mismas 14 perillas. Lo que falla es encontrar los valores a ciegas.

---

## Reproducir

```bash
cd ~/mazerpg-lab
python3 -m spike.test_pieza                 # arnés: 4 ok
python3 -m spike.brazo_a --n 3              # brazo (a)
python3 -m spike.brazo_b --n 3              # brazo (b)
python3 -m spike.brazo_c --n 3              # brazo (c), ~20 min
python3 -m spike.tabla_informe              # la tabla de arriba
```

Requisitos: `forma` 0.4.6 en `PATH` (o `SCULTA_BIN`), `ollama` con `qwen3:4b`, Pillow, `npx` con acceso a `sculta-3d@0.4.6`. Los artefactos (fuentes candidatas, PNG, respuestas crudas) quedan en `spike/out/`, ignorado por git.

## Anexo: dónde está la evidencia

| Qué | Dónde |
|---|---|
| Respuestas crudas del modelo, con tokens y tiempo | `spike/out/{a,b,c}-{n}.json`, `spike/out/c{n}-{turno}.json` |
| Fuentes candidatas | `spike/out/{a,b,c}{n}.forma` |
| PNG de las vistas medidas | `spike/out/*-front.png`, `*-top.png` |
| Pieza de referencia | `spike/ref/torso.forma` |
| Enunciado común | `spike/brief.md` |
| Arnés y brazos | `spike/pieza.py`, `spike/pedir.py`, `spike/mcp.py`, `spike/brazo_{a,b,c}.py` |
| Decisiones de medida | `rondas/20261213b-…/shared/plan-01-spike.md` (§Decisiones, rulings 1–11) |
