"""Genera la tabla del informe desde los JSON de los brazos (reproducible).

Uso:
    python3 -m spike.tabla_informe            # markdown
    python3 -m spike.tabla_informe --json     # cifras de resumen
"""
from __future__ import annotations

import json
import pathlib
import statistics as st
import sys

OUT = pathlib.Path(__file__).resolve().parent / "out"
BRAZOS = {
    "a": "parámetros",
    "b": "Pipe a mano",
    "c": "Pipe + gramática + MCP",
}


def cargar() -> dict[str, list[dict]]:
    return {b: json.loads((OUT / f"{b}.json").read_text()) for b in BRAZOS if (OUT / f"{b}.json").exists()}


def resumen(filas: list[dict]) -> dict:
    ok = [f for f in filas if f.get("valido")]
    return {
        "n": len(filas),
        "validos": len(ok),
        "tok_medio": round(st.mean(f["eval_count"] for f in filas)),
        "s_medio": round(st.mean(f["segundos_total"] for f in filas)),
        "turnos": [f.get("turnos") for f in filas],
        "best_iou_front": max((f["iou_front"] for f in ok), default=None),
        "best_ratio": min((abs(f["ratio_vol"] - 1) for f in ok), default=None),
    }


def markdown(datos: dict[str, list[dict]]) -> str:
    lineas = [
        "| Brazo | Intento | Tokens | s | Turnos | Válido | Volumen | ratio | Δsize % | IoU front | IoU top | watertight | genus | grupo |",
        "|---|---:|---:|---:|---:|:--:|---:|---:|---:|---:|---:|:--:|---:|:--:|",
    ]
    for b, filas in datos.items():
        for f in filas:
            if f.get("valido"):
                lineas.append(
                    f"| {b} | {f['intento']} | {f['eval_count']} | {f['segundos_total']:.0f} |"
                    f" {f.get('turnos') or '—'} | sí | {f['volumen']:.2f} | {f['ratio_vol']:.2f} |"
                    f" {f['delta_size_pct']:.1f} | {f['iou_front']:.3f} | {f['iou_top']:.3f} |"
                    f" {str(f['watertight']).lower()} | {f['genus']} | {str(f['grupo']).lower()} |"
                )
            else:
                lineas.append(
                    f"| {b} | {f['intento']} | {f['eval_count']} | {f['segundos_total']:.0f} |"
                    f" {f.get('turnos') or '—'} | **no** | — | — | — | — | — | — | — | — |"
                )
    return "\n".join(lineas)


def main(argv: list[str]) -> int:
    datos = cargar()
    if "--json" in argv:
        print(json.dumps({b: resumen(f) for b, f in datos.items()}, ensure_ascii=False, indent=1))
    else:
        print(markdown(datos))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
