# Toolchain — dependencias externas del taller

## Sculta (antes `forma`) — 0.4.6

El compilador es **Sculta**; el binario de la 0.4.6 se llama `forma`. Upstream renombró la marca y la release con los nombres nuevos **aún no existe** (v0.4.6, del 2026-12-07, sigue publicando assets `forma-*`). Por eso el taller acepta los dos nombres.

| | Estado |
|---|---|
| Proyecto | [`wrong-nebula/sculta`](https://github.com/wrong-nebula/sculta) (antes `forma`) |
| CLI | `sculta` en la documentación de `main`; **`forma` en el binario de 0.4.6** |
| npm | `sculta-3d` (0.4.6); `forma-3d` **deprecado** («Renamed to sculta-3d»), todavía instalable |
| Extensión en docs | `.sculta`; el taller mantiene `.forma` (el parser no depende del nombre) |
| Nombres nuevos | `sculta-mcp` (4 tools), `sculta-server`, WASM ~0,8 MB |
| Licencia | GPL-3.0 ([LICENSE](https://github.com/wrong-nebula/sculta/blob/main/LICENSE)) |
| Release fijada | `v0.4.6` (2026-12-07) |
| Asset fijado | `forma-linux-x86_64-musl.tar.gz` (1.496.696 bytes) |
| sha256 del binario | `e6d845b1abe43d9f451cdbc8d310b336783b13895e4e7dd2a5cb284b6d88067b` |

**Instalación** (Linux x86_64) — la que funciona hoy:

```bash
gh release download v0.4.6 --repo wrong-nebula/sculta \
  --pattern 'forma-linux-x86_64-musl.tar.gz' --dir /tmp/forma
tar -xzf /tmp/forma/forma-linux-x86_64-musl.tar.gz -C /tmp/forma
install -m 755 /tmp/forma/forma ~/.local/bin/forma   # o .../sculta: el taller acepta ambos
forma --version   # forma 0.4.6
```

Cuando salga la release renombrada, el patrón pasa a `sculta-*` y el binario a `sculta`; `SCULTA_BIN` lo fija sin tocar código.

**Compilación de una fuente `.forma`:**

```bash
forma eval --scene --out salida.glb fuente.forma
```

Verificado el 2026-12-12: `hm.forma` → GLB de 328.212 bytes en ~91 ms.
Verificado el 2026-12-13: misma fuente → **sha256 idéntico** al `hm.glb` del repo (compilador determinista y pin efectivo).

**Resolución del binario** (`compilador.py`, usado por `taller.py`, `medir.py` y `contrato.py`):

```
SCULTA_BIN → FORMA_BIN → sculta en PATH → forma en PATH → npx -y sculta-3d
```

`contrato.py` registra la versión del compilador en el contrato; `medir.py` y `taller.py forge` fallan con la pista de instalación si no hay ninguno.

### Migración a la release renombrada (cuando exista)

El nombre no cambia la máquina; **la salida sí puede cambiar** (UVs, unidades, booleans estrictos). Regla: el bundle `0.1.0` no se regenera nunca con otro compilador.

1. Instalar `sculta` y fijar `SCULTA_BIN`.
2. `python3 taller.py forge` y `python3 taller.py measure --json` → comparar con `medidas_*.json`.
3. Revisar diferencias visuales (banco y `/demo/`) y de conteo de vértices.
4. `python3 taller.py export --version 0.2.0`, validar con `gltf-validator` y commitear `SHA256SUMS` nuevos.
5. Actualizar esta tabla (release, asset, sha) y el bundle del consumidor.



## Herramientas de export (F2)

El bundle se construye con Node y Python:

```bash
cd ~/mazerpg-lab
npm install
python3 exportar.py --out dist/personajes/0.1.0
```

- **`gltf-validator`**: valida cada GLB; un error aborta el export.
- **`@gltf-transform/cli`**: `prune` + `dedup` deterministas sobre la copia del bundle. `weld` y `quantize` quedan desactivados hasta validación visual: pueden cambiar sombreado o precisión.
- **`SHA256SUMS`**: se calcula al final, ordenado por ruta; dos exports del mismo commit producen los mismos hashes.
- El bundle versionado vive en `dist/personajes/0.1.0/` y **sí** se versiona (`.gitignore` lo desmarca); los GLB de trabajo de la raíz siguen ignorados.

## CLI del taller

```bash
python3 taller.py forge       # .forma -> .glb con SCULTA_BIN/FORMA_BIN, `sculta` o `forma`
python3 taller.py contract
python3 taller.py export
python3 taller.py test
python3 taller.py serve       # app unificada :8801
python3 taller.py demo        # atajo: app en :8802/?tab=runtime
```

`SCULTA_BIN`/`FORMA_BIN` fijan el binario; si no hay ninguno, `taller.py` lo dice y apunta a este documento. `medir.py` resuelve igual y solo cae a `npx -y sculta-3d` si no hay binario instalado.

## Notas

- Los `.glb` **no** se versionan en este repo (`.gitignore`); el bundle de F2 los versiona o los publica como release. Sin compilador, los `.forma` no producen assets: la versión debe quedar fijada.
- El compilador es **GPL-3.0**. Usarlo no obliga a nada; **distribuirlo** (imagen Docker, servicio, binario empaquetado) sí: habría que ofrecer sus fuentes. El taller no redistribuye el binario y sus GLB son salida de la herramienta, no obra derivada.
- El taller no debe depender de una instalación global: documentar y fijar la versión; el consumidor no necesita el compilador.
- El nombre del binario puede cambiar con upstream (`forma` → `sculta`): el código no fija ninguno, resuelve por `compilador.py`.

## Runtime compartido (F3a)

El núcleo TypeScript vive en `runtime/` y se compila a `runtime/dist/personajes-runtime.js` + `.d.ts`:

```bash
npm install
npx tsc -p runtime/tsconfig.json
node --test runtime/test/runtime.test.mjs
```

Dependencias de build: `typescript`, `three` y `@types/three` (mismas versiones que el consumidor). El runtime importa `three` como dependencia de par; no incluye cargador GLB ni `mergeGeometries`: el host inyecta la función de fusión. El build es determinista y se versiona. La demo `demo/runtime.html` lo carga como ESM junto al bundle `dist/personajes/0.1.0/`.
