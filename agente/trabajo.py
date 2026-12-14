"""Un trabajo en curso para la app: un hilo, su estado y la aprobación.

El motor es síncrono; la app necesita ver la traza mientras corre. El trabajo
arranca el motor en un hilo y expone lo que hay en el directorio de la corrida
(`estado.json`, `traza.json`, `informe.json`): la app consulta, no escucha.
"""
from __future__ import annotations

import json
import pathlib
import threading

from agente import biblioteca, motor


class Ocupado(RuntimeError):
    """Ya hay una corrida viva: un bucle a la vez."""


def _leer(ruta: pathlib.Path, defecto):
    if not ruta.is_file():
        return defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return defecto


def _medidas_de_traza(traza: list) -> dict | None:
    """Mientras no hay informe, la última medida de la traza pinta la tabla."""
    for entrada in reversed(traza):
        if entrada.get("medidas"):
            return entrada["medidas"]
    return None


class Trabajo:
    def __init__(self, correr=None, raiz_aprobacion: str | pathlib.Path | None = None):
        self._correr = correr or motor.correr
        self._raiz = raiz_aprobacion
        self._cerrojo = threading.Lock()
        self._hilo: threading.Thread | None = None
        self._run: pathlib.Path | None = None
        self._peticion = ""
        self._modelo: str | None = None
        self._error: str | None = None

    # --- ciclo de vida ---------------------------------------------------
    def arrancar(self, peticion: str, modelo: str | None = None, turnos: int | None = None,
                 tokens: int | None = None, segundos: int | None = None) -> str:
        if not (peticion or "").strip():
            raise ValueError("la petición está vacía")
        with self._cerrojo:
            if self._hilo is not None and self._hilo.is_alive():
                raise Ocupado("ya hay una corrida en curso")
            run = motor.nuevo_run()
            self._run, self._peticion, self._modelo = run, peticion.strip(), modelo
            self._error = None
            self._hilo = threading.Thread(
                target=self._trabajar,
                args=(run, peticion.strip(), modelo, turnos, tokens, segundos),
                daemon=True)
            self._hilo.start()
        return run.name

    def _trabajar(self, run: pathlib.Path, peticion: str, modelo, turnos, tokens,
                  segundos) -> None:
        opciones = {k: v for k, v in (("turnos", turnos), ("tokens", tokens),
                                      ("segundos", segundos)) if v}
        try:
            self._correr(peticion, modelo=modelo, run=run, **opciones)
        except Exception as exc:  # noqa: BLE001 — el hilo no puede morir en silencio
            self._error = f"{type(exc).__name__}: {exc}"
            run.mkdir(parents=True, exist_ok=True)
            (run / "estado.json").write_text(json.dumps(
                {"estado": "error", "motivo": self._error, "tokens": 0, "segundos": 0}),
                encoding="utf-8")

    def esperar(self, timeout: float | None = None) -> None:
        """Solo para tests: espera a que el hilo termine."""
        if self._hilo is not None:
            self._hilo.join(timeout)

    # --- lectura ---------------------------------------------------------
    def estado(self) -> dict:
        if self._run is None:
            return {"estado": "vacio"}
        run = self._run
        estado = {"estado": "corriendo", "motivo": None, "tokens": 0, "segundos": 0}
        estado.update(_leer(run / "estado.json", {}))
        informe = _leer(run / "informe.json", {})
        traza = _leer(run / "traza.json", [])
        vistas = {k: f"/preview/agente/{run.name}/{pathlib.Path(v).name}"
                  for k, v in (informe.get("vistas") or {}).items()}
        return {
            "id": run.name,
            "peticion": self._peticion,
            "modelo": self._modelo or informe.get("modelo"),
            "estado": estado.get("estado"),
            "motivo": estado.get("motivo") or self._error,
            "tokens": estado.get("tokens"),
            "segundos": estado.get("segundos"),
            "traza": traza,
            "medidas": informe.get("medidas") or _medidas_de_traza(traza),
            "vistas": vistas,
            "glb": f"/preview/agente/{run.name}/pieza.glb"
                   if (run / "pieza.glb").is_file() else None,
            "codigo": informe.get("codigo"),
            "nombre": informe.get("nombre"),
        }

    # --- aprobación ------------------------------------------------------
    def aprobar(self, nombre: str | None = None) -> dict:
        if self._run is None:
            raise ValueError("no hay ninguna corrida que guardar")
        datos = self.estado()
        if datos["estado"] == "corriendo":
            raise Ocupado("la corrida sigue en curso")
        if not (self._run / "fuente.forma").is_file():
            raise ValueError("la corrida no dejó una pieza válida que guardar")
        return biblioteca.aprobar(self._run, nombre or datos["nombre"] or self._peticion,
                                  self._peticion, datos["modelo"] or "", raiz=self._raiz)
