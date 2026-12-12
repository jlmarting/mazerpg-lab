# Demos del bundle

## `index.html` — carga simple

Carga `dist/personajes/0.1.0/` desde el taller, sin el juego: cuerpo `cuerpo_m` + casco, peto y espada. Usa `three` de `node_modules/` (sin red).

```bash
cd ~/mazerpg-lab
python3 exportar.py --out dist/personajes/0.1.0
python3 -m http.server 8802
# http://localhost:8802/demo/
```

## `runtime.html` — runtime compartido (F3a)

La misma escena, pero construida con `runtime/dist/personajes-runtime.js`:
fusiona el GLB con `fusionarModelo`, pinta zonas con `tintar`, monta un `Rig`
y lo anima con `update(dt)`. No importa el juego ni su perfil.

```bash
npx tsc -p runtime/tsconfig.json
python3 -m http.server 8802
# http://localhost:8802/demo/runtime.html
```

La demo usa `three` desde `node_modules/` (importmap local), así que no
necesita red. Si falta el bundle o el build del runtime, la página lo dice.
