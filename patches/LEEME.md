# patches/ — desplazamientos de vértices del banco

Un JSON por pieza: `patches/<genero>/<pieza>.json` (`m`/`f`, p. ej.
`patches/m/espada_acero.json`). Se escribe desde el banco (botón **guardar
parche**) por `POST /parche` de `servir.py`, que valida la forma y topa el
tamaño; se lee por `GET /parche?g=m&pieza=...` y se borra por `DELETE`.

```json
{ "version": 1, "genero": "m", "pieza": "espada_acero", "unidades": "glb",
  "fecha": "2026-12-08T22:04:49",
  "mallas": [{ "malla": 0, "nombre": "sword_guarda_1", "vertices": 96 }],
  "caja": { "x": 0.0015, "y": 0.0123, "z": 0.0022 },
  "desplazamientos": [{ "malla": 1, "vertice": 7, "dx": 0, "dy": 0.000929, "dz": 0 }] }
```

- `dx/dy/dz` van en **unidades del GLB** (metros; 0,001 = 1 u de forja).
- `mallas[].vertices` es la salvaguarda: al cargar se compara con el GLB actual
  y, si no coincide, el parche **no se aplica** y el banco avisa en rojo (un
  índice desplazado deforma la pieza de forma impredecible).
- Se aplica al cargar la pieza **en el banco**. No se conecta al juego: el GLB
  de `public/modelos/` no cambia.
