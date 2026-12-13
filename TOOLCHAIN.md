# Toolchain — dependencias externas del taller

## `forma` (Sculta) 0.4.6

| | |
|---|---|
| Binario | `forma` |
| Proyecto | [`wrong-nebula/sculta`](https://github.com/wrong-nebula/sculta) |
| Release | `v0.4.6` (2026-12-07) |
| Licencia | GPL-3.0 |
| Asset | `forma-linux-x86_64-musl.tar.gz` (1.496.696 bytes) |
| sha256 del binario | `e6d845b1abe43d9f451cdbc8d310b336783b13895e4e7dd2a5cb284b6d88067b` |

**Instalación** (Linux x86_64):

```bash
gh release download v0.4.6 --repo wrong-nebula/sculta \
  --pattern 'forma-linux-x86_64-musl.tar.gz' --dir /tmp/forma
tar -xzf /tmp/forma/forma-linux-x86_64-musl.tar.gz -C /tmp/forma
install -m 755 /tmp/forma/forma ~/.local/bin/forma
forma --version   # forma 0.4.6
```

**Compilación de una fuente `.forma`:**

```bash
forma eval --scene --out salida.glb fuente.forma
```

Verificado el 2026-12-12: `hm.forma` → GLB de 328.212 bytes en ~91 ms.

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
python3 taller.py forge       # .forma -> .glb con FORMA_BIN o `forma`
python3 taller.py contract
python3 taller.py export
python3 taller.py test
python3 taller.py serve       # app unificada :8801
python3 taller.py demo        # atajo: app en :8802/?tab=runtime
```

`FORMA_BIN` permite fijar el binario; si no existe, `taller.py` lo dice y apunta a este documento. `medir.py` usa `FORMA_BIN`/`forma` y solo cae a `npx -y forma-3d` si no está instalado.

## Notas

- Los `.glb` **no** se versionan en este repo (`.gitignore`); el bundle de F2 los versiona o los publica como release. Sin `forma`, los `.forma` no producen assets: la versión del compilador debe quedar fijada.
- El compilador es GPL-3.0. Si el taller se distribuye como binario o servicio, hay que cumplir la licencia; los assets generados se revisan aparte antes de publicarlos.
- El taller no debe depender de una instalación global: documentar y fijar la versión; el consumidor no necesita `forma`.

## Runtime compartido (F3a)

El núcleo TypeScript vive en `runtime/` y se compila a `runtime/dist/personajes-runtime.js` + `.d.ts`:

```bash
npm install
npx tsc -p runtime/tsconfig.json
node --test runtime/test/runtime.test.mjs
```

Dependencias de build: `typescript`, `three` y `@types/three` (mismas versiones que el consumidor). El runtime importa `three` como dependencia de par; no incluye cargador GLB ni `mergeGeometries`: el host inyecta la función de fusión. El build es determinista y se versiona. La demo `demo/runtime.html` lo carga como ESM junto al bundle `dist/personajes/0.1.0/`.
