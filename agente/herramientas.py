"""Banco de trabajo del bucle: especificación, compilación, medida y materialización.

Todo lo que el agente necesita saber del sistema sale de aquí, y todo se mide
con el compilador real: el error exacto con línea cuando falla, y volumen,
caja, agua y genus cuando acierta. El marcador `ENTREGAR` se separa del código
porque el modelo lo escribe donde le parece (dentro o fuera del bloque).

El último candidato válido se guarda en `fuente.forma`: el bucle nunca pierde
una pieza buena por un turno malo.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import unicodedata

import compilador

_ESPECIFICACIONES: dict[str, str] = {}


def _correr(*args: str, cwd: pathlib.Path) -> subprocess.CompletedProcess:
    return subprocess.run(compilador.comando(*args), cwd=str(cwd),
                          capture_output=True, text=True)


def especificacion(tema: str | None = None) -> str:
    """`forma spec` (o `--topic`) leído del binario, nunca hardcodeado."""
    clave = tema or "base"
    if clave not in _ESPECIFICACIONES:
        args = ["spec", "--topic", tema] if tema else ["spec"]
        p = subprocess.run(compilador.comando(*args), capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"forma spec falló: {(p.stderr or p.stdout)[-300:]}")
        _ESPECIFICACIONES[clave] = p.stdout.strip()
    return _ESPECIFICACIONES[clave]


def sacar_entrega(texto: str) -> tuple[str, str | None]:
    """Separa la línea `ENTREGAR <nombre>` (esté donde esté) del código."""
    marca = re.search(r"(?im)^[ \t]*ENTREGAR\b[:\s]*([A-Za-z0-9_-]+)?", texto)
    nombre = (marca.group(1) if marca and marca.group(1) else None)
    limpio = re.sub(r"(?im)^[ \t]*ENTREGAR\b[^\n]*\n?", "", texto)
    return limpio, nombre


def slug(nombre: str) -> str:
    """Nombre de fichero seguro: sin acentos, minúsculas, `[a-z0-9_-]`, máx. 40."""
    plano = unicodedata.normalize("NFKD", nombre or "")
    plano = "".join(c for c in plano if not unicodedata.combining(c)).lower()
    plano = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")
    return plano[:40].strip("-") or "pieza"


def a_ascii(codigo: str) -> tuple[str, int]:
    """Quita tildes y eñes de la fuente: el compilador solo acepta ASCII.

    Los acentos en identificadores (`_capó`) o en comentarios tiraban un turno
    entero. Se translitera (ó → o, ñ → n) y se cuentan los cambios para decirlo
    en el informe. No se toca nada más.
    """
    salida = []
    cambiados = 0
    for caracter in codigo:
        if ord(caracter) < 128:
            salida.append(caracter)
            continue
        plano = "".join(c for c in unicodedata.normalize("NFKD", caracter)
                         if not unicodedata.combining(c))
        plano = "".join(c for c in plano if ord(c) < 128)
        salida.append(plano or "-")
        cambiados += 1
    return "".join(salida), cambiados


class Herramientas:
    """Un directorio de trabajo por corrida; aquí viven los turnos y el candidato."""

    def __init__(self, run: str | pathlib.Path):
        self.run = pathlib.Path(run)
        self.run.mkdir(parents=True, exist_ok=True)
        self.candidato: str | None = None
        self.medidas: dict | None = None
        self._turno = 0

    def compilar(self, codigo: str) -> dict:
        """Compila y mide. `ok` exige agua, sin avisos y devuelve el informe."""
        codigo, acentos = a_ascii(codigo)
        self._turno += 1
        ruta = self.run / f"turno-{self._turno:02d}.forma"
        ruta.write_text(codigo, encoding="utf-8")
        p = _correr("eval", "--json", "--strict", str(ruta), cwd=self.run)
        try:
            informe = json.loads(p.stdout)
        except json.JSONDecodeError:
            informe = {}
        if p.returncode != 0 or not informe.get("ok"):
            error = (informe.get("error") or p.stderr or p.stdout or "error sin mensaje").strip()
            return {"ok": False, "piezas": {}, "warnings": [],
                    "error": error.splitlines()[0][:400] if error else "error sin mensaje",
                    "aviso": None}

        piezas = {
            nombre: {
                "volumen": round(float(v["volume"]), 3),
                "size": [round(float(x), 4) for x in v["size"]],
                "genus": int(v["genus"]),
                "watertight": bool(v["watertight"]),
                "verts": int(v["verts"]),
                "components": int(v.get("components") or 1),
            }
            for nombre, v in (informe.get("parts") or {}).items()
        }
        avisos = informe.get("warnings") or []
        sueltas = [(n, pz["components"]) for n, pz in piezas.items() if pz["components"] > 1]
        partes_aviso = []
        if acentos:
            partes_aviso.append(f"se quitaron {acentos} caracteres no ASCII de la fuente")
        if not re.search(r"units\s*\(", codigo):
            partes_aviso.append("la fuente no declara units(...)")
        if sueltas:
            partes_aviso.append("solidos separados: "
                                + ", ".join(f"{n} ({c})" for n, c in sueltas))
        aviso = "; ".join(partes_aviso) or None
        abiertas = [n for n, pz in piezas.items() if not pz["watertight"]]
        ok = bool(piezas) and not abiertas and not avisos
        error = None
        if abiertas:
            error = f"malla no watertight: {', '.join(abiertas)}"
        elif avisos:
            error = f"avisos del compilador: {avisos[0]}"
        if ok:
            self.candidato = codigo
            self.medidas = piezas
            (self.run / "fuente.forma").write_text(codigo, encoding="utf-8")
        return {"ok": ok, "piezas": piezas, "warnings": avisos, "error": error, "aviso": aviso}

    def materializar(self, codigo: str) -> dict:
        """Escribe GLB (escena completa) y las tres vistas del visor."""
        fuente = self.run / "fuente.forma"
        fuente.write_text(codigo, encoding="utf-8")
        glb = self.run / "pieza.glb"
        p = _correr("eval", "--scene", "--out", str(glb), str(fuente), cwd=self.run)
        if p.returncode != 0 or not glb.is_file():
            raise RuntimeError(f"no se pudo escribir el GLB: {(p.stderr or p.stdout)[-300:]}")
        vistas = {}
        for vista in ("front", "top", "left"):
            salida = self.run / f"{vista}.png"
            p = _correr("render", "--scene", "--view", vista, "--size", "512",
                        "--out", str(salida), str(fuente), cwd=self.run)
            if p.returncode != 0 or not salida.is_file():
                raise RuntimeError(
                    f"no se pudo renderizar {vista}: {(p.stderr or p.stdout)[-300:]}")
            vistas[vista] = str(salida.resolve())
        return {"glb": str(glb.resolve()), "vistas": vistas}
