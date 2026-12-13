"""Bucle de realimentación de medida: ¿corrige el modelo si ve lo que midió?

Hereda el arnés del spike sin tocarlo. La única variable que cambia respecto al
brazo (a) del spike es que, después de cada turno, el modelo recibe **las cifras
medidas** de su propio intento (volumen, ratio, caja, IoU frontal) y corrige.

Criterio (fijado en el plan de la ronda `20261213c`):
    éxito    → IoU frontal ≥ 0,95 y volumen ±5 % en ≤ 3 turnos
    parcial  → el error compuesto baja ≥ 50 % respecto al turno 1
    fracaso  → no baja ≥ 50 % en ningún intento
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

from spike import pieza, tabla
from spike.brazo_a import OUT, _forjar, _json_de, _perillas, prompt
from spike.pedir import pedir

TURNOS = 3
IOU_MIN = 0.95
VOL_TOL = 0.05


def error_compuesto(fila: dict) -> float:
    """Resumen del error: forma + escala + proporción. Solo ordena la trayectoria."""
    return round(
        (1.0 - fila["iou_front"])
        + abs(fila["ratio_vol"] - 1.0)
        + fila["delta_size_pct"] / 100.0,
        4,
    )


def cumple_criterio(fila: dict) -> bool:
    return fila["iou_front"] >= IOU_MIN and abs(fila["ratio_vol"] - 1.0) <= VOL_TOL


def realimentacion(fila: dict) -> str:
    """Solo cifras medidas: ninguna tabla de anillos, ninguna perilla señalada."""
    return f"""

## Medida de tu intento anterior

Referencia: volumen 190.137, caja [7.24, 4.92, 8.95].
Tu intento dio: volumen {fila['volumen']:.2f} (ratio {fila['ratio_vol']:.3f}), \
caja {[round(x, 2) for x in fila['size']]}, IoU frontal {fila['iou_front']:.3f}, \
desvío máximo de caja {fila['delta_size_pct']:.1f} %.

Corrige los parámetros para acercarte a la referencia. Responde solo el JSON.
"""


def correr(n: int = 3, turnos: int = TURNOS) -> list[dict]:
    filas = []
    for i in range(1, n + 1):
        t0 = time.monotonic()
        texto = prompt()
        tokens = 0
        segundos_gen = 0.0
        trayectoria: list[float] = []
        medidas: list[dict] = []
        cumple = False
        for turno in range(1, turnos + 1):
            resp = pedir(texto, f"buc{i}", turno)
            tokens += resp["eval_count"] or 0
            segundos_gen += resp["segundos"] or 0.0
            salida = OUT / f"buc{i}t{turno}"
            try:
                spec = _perillas(_json_de(resp["texto"]))
                medida = pieza.evaluar(_forjar(spec, salida), f"buc{i}t{turno}")
            except Exception as exc:  # noqa: BLE001
                medida = {"valido": False, "error": f"{type(exc).__name__}: {exc}"}
            if not medida.get("valido"):
                trayectoria.append(None)
                medidas.append(medida)
                texto = prompt() + f"\n\nTu intento anterior no se pudo medir: {medida.get('error')}\nCorrige y devuelve solo el JSON.\n"
                continue
            e = error_compuesto(medida)
            trayectoria.append(e)
            medidas.append(medida)
            if cumple_criterio(medida):
                cumple = True
                break
            texto = prompt() + realimentacion(medida)
        validas = [(k, m) for k, m in enumerate(medidas) if m.get("valido")]
        mejor = min(validas, key=lambda km: error_compuesto(km[1])) if validas else None
        e1 = trayectoria[0] if trayectoria and trayectoria[0] is not None else None
        mejor_e = error_compuesto(mejor[1]) if mejor else None
        filas.append(
            {
                "brazo": "bucle",
                "intento": i,
                "turnos_usados": sum(1 for m in medidas if m.get("valido")) or len(medidas),
                "eval_count": tokens,
                "segundos_gen": round(segundos_gen, 1),
                "segundos_total": round(time.monotonic() - t0, 1),
                "trayectoria": trayectoria,
                "mejor_turno": (mejor[0] + 1) if mejor else None,
                "mejor_error": mejor_e,
                "error_turno1": e1,
                "mejora_pct": (
                    round(100 * (1 - mejor_e / e1), 1) if e1 and mejor_e is not None else None
                ),
                "cumple_criterio": cumple,
                "final": mejor[1] if mejor else {"valido": False},
            }
        )
    return filas


def main(argv: list[str]) -> int:
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 3
    turnos = int(argv[argv.index("--turnos") + 1]) if "--turnos" in argv else TURNOS
    filas = correr(n, turnos)
    print(f"{'#':>2} {'tok':>6} {'s':>6} {'turnos':>6} {'mejor':>5} {'E1':>6} {'E*':>6} {'mejora':>7} {'criterio':>8}")
    for f in filas:
        print(
            f"{f['intento']:>2} {f['eval_count']:>6} {f['segundos_total']:>6.0f} {f['turnos_usados']:>6}"
            f" {f['mejor_turno']:>5} {f['error_turno1'] if f['error_turno1'] is not None else float('nan'):>6.3f}"
            f" {f['mejor_error'] if f['mejor_error'] is not None else float('nan'):>6.3f}"
            f" {f['mejora_pct'] if f['mejora_pct'] is not None else float('nan'):>6.1f}%"
            f" {str(f['cumple_criterio']):>8}"
        )
        print(f"   trayectoria E: {f['trayectoria']}")
    print(f"\nguardado en {tabla.guardar('bucle', filas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
