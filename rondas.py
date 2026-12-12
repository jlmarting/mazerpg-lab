#!/usr/bin/env python3
"""Regenera RONDAS.md desde el historial del taller.

Uso: python3 rondas.py [--dias N] [--juego /ruta/al/consumidor]
Una fila por commit; la columna 'cifra' es la primera linea del mensaje que
lleva numeros. Si sale vacia, ese commit no llevo medida.

Por defecto solo lee este repo. `--juego` añade el historial de un consumidor
para la vista mezclada; el taller no depende de esa ruta.
"""
import argparse
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
SEP = "|||"


def log(repo: str, n: int = 120) -> list[dict]:
    r = subprocess.run(["git", "-C", repo, "log", f"-{n}",
                        "--pretty=format:%ct" + SEP + "%h" + SEP + "%s" + SEP + "%b\x1e"],
                       capture_output=True, text=True)
    out = []
    for blk in r.stdout.split("\x1e"):
        p = blk.strip().split(SEP)
        if len(p) < 4:
            continue
        out.append({"t": int(p[0]), "h": p[1], "s": p[2].strip(), "b": p[3].strip()})
    return out


def cifra(cuerpo: str) -> str:
    for ln in cuerpo.splitlines():
        ln = ln.strip()
        if re.search(r"\d", ln) and len(ln) > 12 and not ln.lower().startswith(("ram", "nada a main")):
            return ln.replace("|", "/")[:150]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=3)
    ap.add_argument("--juego", default=None, help="ruta opcional de un consumidor")
    args = ap.parse_args()
    desde = datetime.now() - timedelta(days=args.dias)

    repos = {"lab": str(LAB)}
    if args.juego:
        repos["juego"] = str(Path(args.juego).resolve())

    todos = []
    for repo, ruta in repos.items():
        for c in log(ruta):
            c["repo"] = repo
            if datetime.fromtimestamp(c["t"]) >= desde:
                todos.append(c)
    todos.sort(key=lambda x: x["t"])

    filas = [f"| {datetime.fromtimestamp(c['t']).strftime('%d %H:%M')} | {c['repo']} | `{c['h']}` | "
             f"{c['s'].replace('|','/')} | {cifra(c['b'])} |" for c in todos]

    cab = f"""# Registro de rondas — taller de personajes 3D

Una fila por commit del taller, en orden cronológico. La última columna es la
cifra medida, copiada del mensaje del commit. Vacía significa que ese commit no
llevó medida, y eso también es información.

**No se escribe a mano**: se regenera con `python3 rondas.py` (por defecto los
últimos 3 días; `--dias N` para más). `--juego RUTA` añade el historial de un
consumidor para la vista mezclada; el taller no depende de esa ruta.

| cuando | repo | commit | qué | cifra medida |
|---|---|---|---|---|
"""
    texto = cab + "\n".join(filas) + f"\n\n({sum(1 for c in todos if c['repo']=='lab')} taller, " \
        f"{sum(1 for c in todos if c['repo']=='juego')} consumidor) en los últimos {args.dias} días.\n"
    (LAB / "RONDAS.md").write_text(texto, encoding="utf-8")
    print(f"RONDAS.md: {len(filas)} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
