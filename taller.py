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
    run(["node", LAB / "scripts" / "test_parametros_ui.mjs"])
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
