"""Resolución del compilador de `.forma`: Sculta (antes `forma`).

El taller fija **Sculta 0.4.6**. Upstream renombró la marca: el binario pasa a
`sculta`, el paquete npm `forma-3d` está deprecado a favor de `sculta-3d` y la
documentación habla de `.sculta`; pero la release con esos nombres todavía no
existe (v0.4.6 sigue publicando assets `forma-*`). Por eso el taller acepta los
dos nombres en vez de fijar uno en el código.

Orden de resolución:

    SCULTA_BIN → FORMA_BIN → `sculta` en PATH → `forma` en PATH
    respaldo sin binario: `npx -y sculta-3d` (y `forma-3d` queda deprecado)

Fijar el binario: `SCULTA_BIN=/ruta/sculta` o `FORMA_BIN=/ruta/forma`.
"""
from __future__ import annotations

import os
import shutil
import subprocess

# Nombres aceptados: el nuevo primero, el antiguo como alias.
NOMBRES = ("sculta", "forma")
# Paquete npm: `forma-3d` existe (0.4.6) pero está deprecado.
PAQUETE_NPM = "sculta-3d"
PAQUETE_NPM_ANTIGUO = "forma-3d"
# Variables de entorno, en el mismo orden que los nombres.
VARIABLES = ("SCULTA_BIN", "FORMA_BIN")


def binario() -> str | None:
    """Ruta o nombre del compilador instalado, o None si no hay ninguno."""
    for variable in VARIABLES:
        ruta = os.environ.get(variable)
        if ruta:
            return ruta
    for nombre in NOMBRES:
        hallado = shutil.which(nombre)
        if hallado:
            return hallado
    return None


def comando(*args: str) -> list[str]:
    """argv para evaluar una fuente: el binario instalado o, si no hay, npx."""
    bin_ = binario()
    base = [bin_] if bin_ else ["npx", "-y", PAQUETE_NPM]
    return [*base, *args]


def version() -> str:
    """Primera línea de `--version` del binario instalado, o `unknown`.

    No cae a npx: preguntar la versión no debe descargar nada ni cambiar la
    salida de `contract` según la red.
    """
    bin_ = binario()
    if not bin_:
        return "unknown"
    try:
        out = subprocess.run([bin_, "--version"], capture_output=True, text=True, timeout=10)
        lineas = out.stdout.strip().splitlines()
        return lineas[0] if lineas else "unknown"
    except Exception:
        return "unknown"


def pista() -> str:
    """Mensaje único para cuando no hay compilador."""
    return ("no encuentro el compilador Sculta (`sculta` o `forma`): instala 0.4.6 "
            "según TOOLCHAIN.md o fija SCULTA_BIN/FORMA_BIN")
