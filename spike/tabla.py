"""Tabla de resultados de los brazos: guardar el JSON y pintarlo en consola."""
from __future__ import annotations

import json
import os
import pathlib

SPIKE = pathlib.Path(__file__).resolve().parent
OUT = SPIKE / os.environ.get("SPIKE_OUT", "out-cloud" if os.environ.get("SPIKE_BACKEND") == "cloud" else "out")
CABECERA = f"{'#':>2} {'tok':>6} {'s_gen':>7} {'s_tot':>7} {'ok':>3} {'vol':>8} {'ratio':>6} {'Δsize%':>7} {'IoU_f':>6} {'IoU_t':>6} {'wt':>5} {'g':>2} {'grp':>4}"


def fila(brazo: str, intento: int, resp: dict, medida: dict, segundos_total: float) -> dict:
    """Una fila de la tabla: coste del modelo + medida del candidato."""
    return {
        "brazo": brazo,
        "intento": intento,
        "eval_count": resp.get("eval_count"),
        "prompt_tokens": resp.get("prompt_tokens"),
        "segundos_gen": resp.get("segundos"),
        "segundos_total": round(segundos_total, 2),
        "tokens_por_seg": (
            round(resp["eval_count"] / resp["segundos"], 1)
            if resp.get("eval_count") and resp.get("segundos")
            else None
        ),
        **medida,
    }


def imprimir(filas: list[dict]) -> None:
    print(CABECERA)
    for f in filas:
        if not f.get("valido"):
            print(
                f"{f['intento']:>2} {f.get('eval_count') or 0:>6} {f.get('segundos_gen') or 0:>7.1f}"
                f" {f.get('segundos_total') or 0:>7.1f} {'no':>3}  — {f.get('error', '')[:60]}"
            )
            continue
        print(
            f"{f['intento']:>2} {f.get('eval_count') or 0:>6} {f.get('segundos_gen') or 0:>7.1f}"
            f" {f.get('segundos_total') or 0:>7.1f} {'sí':>3} {f['volumen']:>8.2f} {f['ratio_vol']:>6.2f}"
            f" {f['delta_size_pct']:>7.1f} {f['iou_front']:>6.3f} {f['iou_top']:>6.3f}"
            f" {str(f['watertight']):>5} {f['genus']:>2} {str(f['grupo']):>4}"
        )


def guardar(brazo: str, filas: list[dict]) -> pathlib.Path:
    OUT.mkdir(parents=True, exist_ok=True)
    ruta = OUT / f"{brazo}.json"
    ruta.write_text(json.dumps(filas, ensure_ascii=False, indent=1))
    return ruta
