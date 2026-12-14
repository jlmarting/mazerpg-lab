#!/usr/bin/env python3
"""CLI única del taller de personajes 3D.

    python3 taller.py forge       # .forma -> .glb
    python3 taller.py contract    # contrato/personajes.json
    python3 taller.py export      # dist/personajes/<version>/
    python3 taller.py test        # contrato + tests JS + runtime
    python3 taller.py serve       # banco en vivo (:8801)
    python3 taller.py demo        # demo del bundle (:8802)
    python3 taller.py measure --quien hm --json

El taller es independiente: no lee ni importa el repo de ningún consumidor.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import compilador

LAB = Path(__file__).resolve().parent
PY = sys.executable
FORMA = compilador.binario() or ""


def run(cmd: list[str], *, cwd: Path = LAB, capture: bool = False) -> subprocess.CompletedProcess:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    try:
        return subprocess.run([str(c) for c in cmd], cwd=str(cwd), check=True,
                              capture_output=capture, text=True)
    except subprocess.CalledProcessError as exc:
        if capture and exc.stdout:
            print(exc.stdout, file=sys.stderr)
        if capture and exc.stderr:
            print(exc.stderr, file=sys.stderr)
        raise


def exigir_forma() -> None:
    if not FORMA:
        print(compilador.pista(), file=sys.stderr)
        raise SystemExit(2)


def forge(_args: argparse.Namespace) -> int:
    exigir_forma()
    import contrato  # noqa: WPS433 — evita cargarlo hasta que hace falta

    glbs = 0
    for base in contrato.BASES:
        fuente = LAB / f"{base}.forma"
        if not fuente.exists():
            print(f"falta {fuente.name}", file=sys.stderr)
            return 1
        run([FORMA, "eval", "--scene", "--out", LAB / f"{base}.glb", fuente], capture=True)
        glbs += 1
    for genero in ("m", "f"):
        for fuente in sorted((LAB / "items" / genero).glob("*.forma")):
            run([FORMA, "eval", "--scene", "--out", fuente.with_suffix(".glb"), fuente], capture=True)
            glbs += 1
    print(f"forge: {glbs} GLB compilados desde .forma")
    return 0


def contract(args: argparse.Namespace) -> int:
    out = Path(args.out) if args.out else LAB / "contrato" / "personajes.json"
    run([PY, LAB / "contrato.py", "--out", out])
    return 0


def export(args: argparse.Namespace) -> int:
    import contrato

    out = Path(args.out) if args.out else LAB / "dist" / "personajes" / contrato.VERSION
    cmd = [PY, LAB / "exportar.py", "--out", out]
    if args.no_transform:
        cmd.append("--no-transform")
    if args.no_validate:
        cmd.append("--no-validate")
    run(cmd)
    return 0


def measure(args: argparse.Namespace) -> int:
    cmd = [PY, LAB / "medir.py"]
    if args.quien:
        cmd += ["--quien", args.quien]
    if args.items:
        cmd += ["--items", args.items]
    if args.json:
        cmd.append("--json")
    run(cmd)
    return 0


def test(_args: argparse.Namespace) -> int:
    run([PY, LAB / "scripts" / "test_contrato.py"])
    run([PY, LAB / "scripts" / "test_parametros.py"])
    run([PY, LAB / "scripts" / "test_especie.py"])
    run([PY, LAB / "scripts" / "test_parametros_http.py"])
    run([PY, LAB / "scripts" / "test_agente_llm.py"])
    run([PY, LAB / "scripts" / "test_herramientas.py"])
    run([PY, LAB / "scripts" / "test_agente.py"])
    run([PY, LAB / "scripts" / "test_biblioteca.py"])
    run([PY, LAB / "scripts" / "test_agente_http.py"])
    run(["node", LAB / "scripts" / "test_parametros_ui.mjs"])
    run(["node", LAB / "scripts" / "test_modelado_ui.mjs"])
    run(["npx", "tsc", "-p", LAB / "runtime" / "tsconfig.json"])
    run(["node", "--test", LAB / "clip_test.mjs", LAB / "valida_test.mjs"])
    run(["node", "--test", LAB / "runtime" / "test" / "runtime.test.mjs",
         LAB / "runtime" / "test" / "banco-contrato.test.mjs",
         LAB / "runtime" / "test" / "paridad.test.mjs",
         LAB / "banco" / "proto_test.mjs",
         LAB / "banco" / "poses_test.mjs"])
    return 0


def validate(args: argparse.Namespace) -> int:
    import contrato

    out = Path(args.out) if args.out else LAB / "dist" / "personajes" / contrato.VERSION
    run(["node", LAB / "scripts" / "validar_glb.mjs", "--dir", out])
    return 0


def agente(args: argparse.Namespace) -> int:
    """Bucle de modelado: la petición → fuente → compilador → pieza aprobada."""
    import agente as bucle
    import agente.biblioteca as biblioteca
    import agente.llm as llm

    def avisar(evento: dict) -> None:
        if evento.get("entrega"):
            marca = f"entregado {evento['entrega']}"
        elif evento.get("ok"):
            marca = "compila"
        elif evento.get("error"):
            marca = str(evento["error"])[:120]
        else:
            marca = "sin código"
        print(f"  turno {evento['n']}: {evento['tokens']} tok · {marca}", flush=True)

    r = bucle.correr(args.peticion, modelo=args.modelo, turnos=args.turnos,
                     tokens=args.tokens, segundos=args.segundos,
                     run=args.run, avisar=avisar)
    print(f"\n{r.estado}: {r.run}")
    if r.motivo:
        print(f"  {r.motivo}")
    for nombre, p in (r.medidas or {}).items():
        agua = "watertight" if p["watertight"] else "ABIERTA"
        print(f"  {nombre}: volumen {p['volumen']} · caja {p['size']} · {agua} · genus {p['genus']}")
    if r.vistas:
        print("  vistas: " + " · ".join(r.vistas.values()))
    if r.estado != "entregado":
        print("  sin entregar: es el último candidato válido, no una pieza aprobada")
    if not r.codigo:
        return 1
    if not args.si:
        respuesta = input("\n¿guardar en la biblioteca? [s/N] ").strip().lower()
        if respuesta not in ("s", "si", "sí"):
            print("  no se guarda nada")
            return 0
    res = biblioteca.aprobar(r.run, r.nombre or args.peticion, args.peticion,
                             args.modelo or llm.modelo_por_defecto())
    print(f"  guardada: {res['forma']} (+ {Path(res['glb']).name})")
    return 0


def serve(args: argparse.Namespace) -> int:
    print(f"taller: http://localhost:{args.port}/  (Estudio · Objetos · Runtime · Contrato)", flush=True)
    run([PY, LAB / "servir.py", "--puerto", str(args.port)])
    return 0


def demo(args: argparse.Namespace) -> int:
    """Atajo: la misma app, abierta en la pestaña Runtime."""
    print(f"app: http://localhost:{args.port}/?tab=runtime", flush=True)
    return serve(args)


def main() -> int:
    ap = argparse.ArgumentParser(description="Taller de personajes 3D (independiente).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("forge", help="compila los .forma a .glb con forma")
    p.set_defaults(func=forge)

    p = sub.add_parser("contract", help="genera contrato/personajes.json")
    p.add_argument("--out", default=None)
    p.set_defaults(func=contract)

    p = sub.add_parser("export", help="genera el bundle versionado")
    p.add_argument("--out", default=None)
    p.add_argument("--no-transform", action="store_true")
    p.add_argument("--no-validate", action="store_true")
    p.set_defaults(func=export)

    p = sub.add_parser("validate", help="valida los GLB de un bundle")
    p.add_argument("--out", default=None)
    p.set_defaults(func=validate)

    p = sub.add_parser("measure", help="mide proporciones y encaje")
    p.add_argument("--quien", default=None)
    p.add_argument("--items", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=measure)

    p = sub.add_parser("test", help="contrato + tests JS + runtime")
    p.set_defaults(func=test)

    p = sub.add_parser("agente", help="bucle de modelado: petición → pieza aprobada")
    p.add_argument("--peticion", required=True)
    p.add_argument("--modelo", default=None)
    p.add_argument("--turnos", type=int, default=10)
    p.add_argument("--tokens", type=int, default=60000)
    p.add_argument("--segundos", type=int, default=600)
    p.add_argument("--run", default=None, help="directorio de la corrida (por defecto, .preview/agente/<sello>)")
    p.add_argument("--si", action="store_true", help="guarda en la biblioteca sin preguntar")
    p.set_defaults(func=agente)

    p = sub.add_parser("serve", help="app unificada (banco, runtime, bundle, items, contrato)")
    p.add_argument("--port", type=int, default=8801)
    p.set_defaults(func=serve)

    p = sub.add_parser("demo", help="atajo: app abierta en la pestaña Runtime")
    p.add_argument("--port", type=int, default=8802)
    p.set_defaults(func=demo)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
