"""Motor del bucle: petición → fuente Sculta-Pipe → compilar/medir → entregar.

Protocolo de texto (Enmienda 01 del spec): el modelo responde con un bloque de
código; el motor lo compila y le devuelve el informe medido o el error exacto.
Cuando el modelo escribe `ENTREGAR <nombre>` (dentro o fuera del bloque) y esa
compilación es válida, el bucle cierra. Guardas: el último candidato válido no
se pierde, no se entrega una malla inválida y el presupuesto manda.

Todo queda en `<run>/`: `traza.json` (turno a turno), `estado.json` (para la
app), la fuente candidata y, al final, el GLB y las tres vistas.
"""
from __future__ import annotations

import json
import pathlib
import re
import time
from dataclasses import dataclass, field

from agente import herramientas as banco
from agente import llm

LAB = pathlib.Path(__file__).resolve().parent.parent
TURNOS = 10
TOKENS = 60_000
SEGUNDOS = 600

_BLOQUE = re.compile(r"```(?:[a-zA-Z]*)\n(.*?)```", re.S)
_INSTRUCCIONES = """\
Eres el modelador del taller: conviertes una petición en una pieza 3D en Sculta-Pipe.

## Cómo trabajas

- Respondes SIEMPRE con un único bloque de código con la fuente completa. Sin explicaciones largas.
- El compilador te devuelve cada turno el informe medido o el error exacto con la línea: corrige con ese dato, no a ciegas.
- No inventes primitivas ni palabras clave: usa solo las de la especificación.
- Declara las unidades con units("mm") (mecánica) o units("m").
- Una pieza por fuente: un identificador y un grupo g/<nombre>.
- Los pasos intermedios (cortes, cuerpos que no deben salir) van en variables que empiezan por `_`: son locales, no se exportan y NO se pueden agrupar. Solo los intermediarios puros.
- Si la pieza tiene varias partes que forman el conjunto (hoja, guarda, mango), dales nombre sin `_` y agrupalas al final.
- La malla debe quedar cerrada (watertight) y sin avisos del compilador.
- Cuando la pieza compile sin errores y cumpla la petición, añade FUERA del bloque una última línea: ENTREGAR <nombre>

## Reglas de la fuente que el compilador no perdona

- Comentarios con `#`; `//` no existe.
- Todo en ASCII: sin acentos ni ñ, ni en nombres ni en comentarios.
- No hay línea de cabecera `g/nombre`. El grupo va en la pieza:
  `espada = ... | group("g/espada")`; si la fuente tiene varias partes con nombre,
  la lista va en una línea APARTE, sin `|`: `group("g/espada", ["hoja", "guarda"])`.
  Los `_` no se pueden agrupar.
- `bevel`: no pongas `segs` (equivale a 1); solo lo admite un prisma/rim.

## Orientación y ensamblaje (el taller es Z arriba)

- Z es arriba. Un objeto que se sostiene de pie (espada, poste, botella) lleva su
  longitud en Z. `extrude2d` extruye en Z: perfila la silueta en XY y gírala para
  ponerla de pie con `| rot(90,0,0)` (la Y pasa a Z).
- La caja del informe es `[X, Y, Z]`: si una espada de 600 mide 600 en Y y 50 en Z,
  está tumbada.
- Las partes del ensamblaje se tocan o se solapan (no flotan). El informe dice cuántos
  sólidos tiene cada parte; la que entregues (`ENTREGAR`) tiene que ser un solo sólido.

Ejemplo mínimo completo (una tuerca hexagonal):

```pipe
units("mm")
# los cuerpos y cortes intermedios van en _
_base = cyl(7.5, 6.5, segs=6)
_corte = cyl(4, 8, segs=48)
tuerca = cut(_base, _corte) | bevel("top_rim", 0.5)
       | mat("acero", color=(0.6, 0.6, 0.65), metallic=0.9, roughness=0.3)
       | group("g/tuerca")
```

## Especificación del lenguaje

"""


@dataclass
class Resultado:
    """Lo que deja una corrida: estado, fuente, medidas, artefactos y traza."""

    estado: str                      # entregado | agotado | error
    run: pathlib.Path
    codigo: str | None = None
    nombre: str | None = None
    medidas: dict | None = None
    glb: str | None = None
    vistas: dict = field(default_factory=dict)
    traza: list = field(default_factory=list)
    tokens: int = 0
    segundos: float = 0.0
    motivo: str | None = None


def _sistema() -> str:
    return _INSTRUCCIONES + banco.especificacion()


def nuevo_run() -> pathlib.Path:
    sello = time.strftime("%Y%m%d-%H%M%S")
    base = LAB / ".preview" / "agente" / sello
    sufijo = 1
    while base.exists():
        sufijo += 1
        base = LAB / ".preview" / "agente" / f"{sello}-{sufijo}"
    return base


def _guardar(run: pathlib.Path, nombre: str, datos) -> None:
    (run / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=1),
                              encoding="utf-8")


def _marcar(run: pathlib.Path, estado: str, motivo: str | None,
            tokens: int, segundos: float) -> None:
    _guardar(run, "estado.json", {"estado": estado, "motivo": motivo,
                                  "tokens": tokens, "segundos": round(segundos, 1)})


def _bloque(texto: str) -> str | None:
    """Último bloque de código del turno (el modelo a veces razona antes)."""
    bloques = _BLOQUE.findall(texto or "")
    return bloques[-1].strip() if bloques else None


def correr(peticion: str, *, modelo: str | None = None, turnos: int = TURNOS,
           tokens: int = TOKENS, segundos: int = SEGUNDOS,
           run: str | pathlib.Path | None = None, hablar=None,
           avisar=None) -> Resultado:
    """Ejecuta el bucle hasta entregar, agotar presupuesto o fallar."""
    if not (peticion or "").strip():
        raise ValueError("la petición está vacía")
    hablar = hablar or llm.hablar
    run = pathlib.Path(run) if run else nuevo_run()
    run.mkdir(parents=True, exist_ok=True)
    h = banco.Herramientas(run)
    traza: list[dict] = []
    _guardar(run, "traza.json", traza)
    _marcar(run, "corriendo", None, 0, 0.0)

    mensajes = [{"role": "system", "content": _sistema()},
                {"role": "user", "content": peticion.strip()}]
    inicio = time.monotonic()
    gastados = 0
    sin_codigo = 0
    estado, motivo = "agotado", None
    nombre_final: str | None = None

    for turno in range(1, turnos + 1):
        respuesta = hablar(mensajes, modelo=modelo)
        gastados += int(respuesta.get("eval_count") or 0)
        texto = respuesta.get("texto") or ""
        cortado = bool(respuesta.get("cortado"))
        crudo = _bloque(texto)
        nombre_marca = None
        codigo = None
        if crudo is not None:
            codigo, nombre_marca = banco.sacar_entrega(crudo)
            codigo = codigo.strip()
        _, nombre_fuera = banco.sacar_entrega(texto)
        entrega = nombre_marca or nombre_fuera

        entrada = {"n": turno, "tokens": int(respuesta.get("eval_count") or 0),
                   "segundos": respuesta.get("segundos"), "cortado": cortado,
                   "texto": texto[:4000], "codigo": codigo, "ok": None,
                   "error": None, "entrega": None, "medidas": None}
        traza.append(entrada)

        if codigo is None:
            if cortado:
                aviso = ("Tu respuesta se cortó por longitud. Sé breve: responde solo "
                         "con el bloque de código completo.")
            else:
                sin_codigo += 1
                aviso = ("No he recibido un bloque de código. Responde solo con un bloque "
                         "``` con la fuente completa.")
            entrada["error"] = aviso
            if sin_codigo >= 3:
                estado, motivo = "error", "tres respuestas sin bloque de código"
                _guardar(run, "traza.json", traza)
                break
            mensajes += [{"role": "assistant", "content": texto or "(sin contenido)"},
                         {"role": "user", "content": aviso}]
        else:
            informe = h.compilar(codigo)
            entrada["ok"] = informe["ok"]
            entrada["error"] = informe["error"]
            entrada["medidas"] = informe["piezas"] if informe["ok"] else None
            entregada = (informe["piezas"].get(entrega)
                         or informe["piezas"].get(banco.slug(entrega or ""))) if entrega else None
            if informe["ok"] and entrega and entregada and entregada["components"] > 1:
                entrada["error"] = (f"la pieza entregada tiene {entregada['components']} "
                                    "solidos separados")
                retro = (f"La pieza que entregas ({entrega}) tiene "
                         f"{entregada['components']} sólidos separados. Las partes se tocan "
                         "o se solapan; únelas y vuelve a entregar.\n"
                         "Medidas: " + json.dumps(informe["piezas"], ensure_ascii=False))
            elif informe["ok"] and entrega:
                entrada["entrega"] = entrega
                nombre_final = banco.slug(entrega)
                estado, motivo = "entregado", None
                _guardar(run, "traza.json", traza)
                if avisar:
                    try:
                        avisar({"n": turno, "tokens": gastados,
                                "segundos": round(time.monotonic() - inicio, 1),
                                "ok": True, "error": None, "entrega": entrega})
                    except Exception:  # noqa: BLE001
                        pass
                break
            elif informe["ok"]:
                retro = ("Compila correctamente. Medidas: "
                         + json.dumps(informe["piezas"], ensure_ascii=False)
                         + (f"\nAviso: {informe['aviso']}" if informe["aviso"] else "")
                         + "\nSi la pieza ya cumple la petición, añade fuera del bloque "
                           f"ENTREGAR {entrega or 'nombre'}. Si no, corrige y devuelve el "
                           "bloque completo.")
            else:
                retro = (f"El compilador dice: {informe['error']}\n"
                         "Corrige y devuelve el bloque completo.")
            mensajes += [{"role": "assistant", "content": texto},
                         {"role": "user", "content": retro}]

        _guardar(run, "traza.json", traza)
        transcurrido = time.monotonic() - inicio
        if avisar:
            try:
                avisar({"n": turno, "tokens": gastados, "segundos": round(transcurrido, 1),
                        "ok": entrada["ok"], "error": entrada["error"],
                        "entrega": entrada["entrega"]})
            except Exception:  # noqa: BLE001 — el aviso no puede tumbar la corrida
                pass
        if gastados >= tokens:
            motivo = f"presupuesto de tokens agotado ({gastados} de {tokens})"
            break
        if transcurrido >= segundos:
            motivo = f"presupuesto de tiempo agotado ({transcurrido:.0f} de {segundos} s)"
            break
        if turno == turnos:
            motivo = f"presupuesto de turnos agotado ({turnos})"

    transcurrido = time.monotonic() - inicio
    fuente = h.candidato
    glb, vistas = None, {}
    if fuente:
        try:
            artefactos = h.materializar(fuente)
            glb, vistas = artefactos["glb"], artefactos["vistas"]
        except Exception as exc:  # noqa: BLE001 — sin artefactos, la traza sigue valiendo
            motivo = f"{motivo} · no se pudieron materializar los artefactos: {exc}"

    resultado = Resultado(estado=estado, run=run, codigo=fuente, nombre=nombre_final,
                          medidas=h.medidas, glb=glb, vistas=vistas, traza=traza,
                          tokens=gastados, segundos=round(transcurrido, 1), motivo=motivo)
    _marcar(run, estado, motivo, resultado.tokens, resultado.segundos)
    _guardar(run, "informe.json", {
        "estado": estado, "motivo": motivo, "peticion": peticion, "modelo": modelo or llm.modelo_por_defecto(),
        "tokens": gastados, "segundos": resultado.segundos, "nombre": nombre_final,
        "codigo": fuente, "medidas": h.medidas, "glb": glb, "vistas": vistas,
    })
    return resultado
