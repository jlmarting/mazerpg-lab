#!/bin/sh
# Iteración rápida: cuerpo masculino desnudo -> GLB -> juego.
# Solo el cuerpo del héroe (cuerpo_m.glb): es lo que monta el rig del juego y lo
# que mide medir_rig.js. Para el lote completo, ./regen.sh.
set -e
cd "$(dirname "$0")"
python3 forja.py --genero m --salida cuerpo_m --cuerpo-solo
salida=$(npx -y forma-3d eval --scene --json --out cuerpo_m.glb cuerpo_m.forma 2>&1)
case "$salida" in
  *'"ok":true'*) ;;
  *) echo "FALLO la forja:"; echo "$salida" | tail -8; exit 1 ;;
esac
cp cuerpo_m.glb "$HOME/Proyectos/html/mazerpg/public/modelos/cuerpo_m.glb"
echo "cuerpo_m.glb -> juego ($(stat -c%s cuerpo_m.glb) bytes)"
