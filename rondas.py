#!/usr/bin/env python3
"""Regenera RONDAS.md desde el historial de los DOS repos, en orden cronologico.

Uso: python3 rondas.py [--dias N]
Una fila por commit; la columna 'cifra' es la primera linea del mensaje que
lleva numeros. Si sale vacia, ese commit no llevo medida.
"""
import subprocess, re, sys
from datetime import datetime, timedelta

REPOS = {"lab": "/home/jl/mazerpg-lab", "juego": "/home/jl/Proyectos/html/mazerpg"}
SEP = "|||"

def log(repo, n=80):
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

def cifra(cuerpo):
    for ln in cuerpo.splitlines():
        ln = ln.strip()
        if re.search(r"\d", ln) and len(ln) > 12 and not ln.lower().startswith(("ram", "nada a main")):
            return ln.replace("|", "/")[:150]
    return ""

dias = 3
if "--dias" in sys.argv:
    dias = int(sys.argv[sys.argv.index("--dias") + 1])
desde = datetime.now() - timedelta(days=dias)

todos = []
for repo, ruta in REPOS.items():
    for c in log(ruta):
        c["repo"] = repo
        if datetime.fromtimestamp(c["t"]) >= desde:
            todos.append(c)
todos.sort(key=lambda x: x["t"])

filas = [f"| {datetime.fromtimestamp(c['t']).strftime('%d %H:%M')} | {c['repo']} | `{c['h']}` | "
         f"{c['s'].replace('|','/')} | {cifra(c['b'])} |" for c in todos]

cab = f"""# Registro de rondas — mazerpg 3D

Una fila por commit, en orden cronologico, mezclando **los dos repos** (juego y
laboratorio): cada ronda suele tocar los dos y mirandolos por separado se pierde
la mitad de la historia.

La ultima columna es la cifra medida, copiada del mensaje del commit. Vacia
significa que ese commit no llevo medida, y eso tambien es informacion.

**No se escribe a mano**: se regenera con `python3 rondas.py` (por defecto, los
ultimos 3 dias; `--dias N` para mas).

| cuando | repo | commit | que | cifra medida |
|---|---|---|---|---|
"""
txt = cab + "\n".join(filas) + f"\n\nTotal: {len(filas)} commits " \
      f"({sum(1 for c in todos if c['repo']=='lab')} laboratorio, " \
      f"{sum(1 for c in todos if c['repo']=='juego')} juego) en los ultimos {dias} dias.\n"
open("/home/jl/mazerpg-lab/RONDAS.md", "w").write(txt)
print(f"{len(filas)} commits -> RONDAS.md ({len(txt)} bytes)")
