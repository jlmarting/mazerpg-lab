# Demo del bundle

Carga `dist/personajes/0.1.0/` desde el taller, sin el juego: cuerpo `cuerpo_m` + casco, peto y espada.

```bash
cd ~/mazerpg-lab
python3 exportar.py --out dist/personajes/0.1.0
python3 -m http.server 8802
# http://localhost:8802/demo/
```

Si falta el bundle, la página lo dice. La demo no usa el runtime del juego ni
el perfil del consumidor; solo valida que el bundle se sirve y se carga.
