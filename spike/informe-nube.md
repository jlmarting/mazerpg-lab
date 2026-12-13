# Informe — el mismo experimento con un modelo grande (y una sonda)

**Fecha:** 2026-12-13 · **Ampliación de:** `spike/informe.md` y `spike/informe-bucle.md`
**Motivo:** el spike se hizo con un modelo local de 4B. La pregunta razonable es si el techo lo ponía el modelo. Se repitió el protocolo completo (3 vías × 3 intentos + bucle) con `deepseek-v4.1-flash` servido por ollama.com, y después se añadió **una sola condición**: el mapa de qué mueve cada perilla.

**Cómo se separa de lo anterior:** backend por entorno (`SPIKE_BACKEND=cloud`), artefactos en carpetas distintas (`spike/out-cloud/`, `spike/out-cloud-sonda/`, `spike/out-sonda/`). Nada del experimento local se sobrescribió.

---

## 1. Protocolo idéntico, otro modelo

| vía (a), 3 intentos | tokens/int. | tiempo/int. | mejor IoU | volumen | caja | resultado |
|---|---:|---:|---:|---:|---:|---|
| `qwen3:4b` local | 6.411 | 100,6 s | 0,812 | 0,93× | 79 % | 3/3 válidos, ninguno cumple |
| `deepseek-v4.1-flash` | **137** | **2,1 s** | **0,987** | 1,41× | 38 % | 3/3 válidos, ninguno cumple |
| + mapa de perillas | 141 | 2,2 s | **1,000** | **0,92×** | **8 %** | 3/3 válidos, ninguno cumple ±5 % |

El modelo grande es **47 veces más barato** y acierta la silueta; falla solo la profundidad. El candidato es determinista: los tres intentos producen la misma pieza (`vol=267.28`).

**La perilla culpable:** `pecho: 3.40` donde la referencia tiene `2.46`. `pecho` es el **semieje Y** del torso (profundidad), no el ancho. De frente no se ve —IoU 0,987—, de lado sí, y en volumen son +41 %. Es el mismo tipo de error que el modelo pequeño (confundir ejes), pero con una sola perilla mal en vez de seis.

### Vías de lenguaje: siguen fallando, fallan distinto

| vía | modelo local | modelo grande |
|---|---|---|
| (b) a mano | 0/3 · inventa `ellipse`, `translate`, `sample` | 0/3 · inventa `ring()` (231 tok) |
| (c) gramática + compilador | 0/3 · `revolve` circular, ×1000 | 0/3 · `loft(sections = …)`: primitiva correcta, argumento con nombre (827 tok) |

El modelo grande llega a **la primitiva correcta** y se queda en la sintaxis fina («unknown keyword»). Con gramática impuesta al muestreo probablemente compilaría; no lo probamos (ollama no soporta GBNF, llama.cpp no está instalado).

## 2. Bucle de medida: inerte sin mapa, exacto con mapa

| bucle | tokens | error por turno | ¿cumple? |
|---|---:|---|---|
| local, sin mapa | 22.680 | 0,34 → — → 58,00 · 57,66 → 2,92 → 0,25 · 0,89 → — → 58,00 | 0/3 |
| grande, sin mapa | 423 | 0,80 → 0,80 → 0,80 (los tres intentos, plano) | 0/3 |
| grande, **con mapa** | **282** | 0,16 → **0,00** | **3/3** |
| local, con mapa | 24.000 | — → 0,25 → — | 0/3 |

Lectura:

- **Sin mapa, la medida no sirve**: el modelo grande sabe que le sobra un 41 % de volumen y aun así repite las mismas perillas, porque no sabe cuál mueve la profundidad. Feedback sin modelo del sistema = bucle inerte.
- **Con mapa, cierra en una corrección**: error 0 a la segunda, es decir, la referencia exacta (misma silueta, mismo volumen, misma caja). 282 tokens y 4 s.
- **El modelo pequeño no lo aprovecha**: con el mismo mapa se queda en ∼0,25 y gasta 24.000 tokens. Hacen falta las dos cosas.

## 3. Qué cambia en las conclusiones

1. **La receta sigue en `forja.py`**: 0/12 intentos de lenguaje entre los dos modelos.
2. **El mapa de perillas es requisito, no adorno.** No es «soplar la respuesta»: es la documentación que la interfaz va a mostrar. Sin ella, ni el modelo grande cierra.
3. **El modelo importa y se nota**: 0,81 → 1,000 de IoU y 47× menos tokens. La recomendación deja de ser «usa un modelo local barato» y pasa a «usa un modelo de la clase del grande para el agente».
4. **El criterio de dos condiciones se ganó el sueldo**: el candidato de la nube pasaría por forma (0,987) y es un 41 % más voluminoso.

## 4. Límites

- Dos modelos no son una muestra; es un contraste para saber si el techo era el modelo. En perillas lo era; en lenguaje, no.
- La sonda cambia el enunciado (añade la tabla perilla→eje). Sus cifras no se mezclan con el protocolo principal: van en su propia carpeta y se etiquetan como sonda.
- El modelo grande es de pago: la tanda completa costó ~6.000 tokens (céntimos), pero el coste por uso del agente no se estima aquí.

## Reproducir

```bash
cd ~/mazerpg-lab
export SPIKE_BACKEND=cloud SPIKE_OUT=out-cloud SPIKE_PREFIJO=d-
python3 -m spike.brazo_a --n 3 && python3 -m spike.brazo_b --n 3 && python3 -m spike.brazo_c --n 3
python3 -m spike.bucle --n 3 --turnos 3

export SPIKE_BRIEF_EXTRA=spike/anexo-perillas.md SPIKE_OUT=out-cloud-sonda SPIKE_PREFIJO=s-
python3 -m spike.brazo_a --n 3 && python3 -m spike.bucle --n 3 --turnos 3
```
