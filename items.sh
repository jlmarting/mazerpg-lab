#!/usr/bin/env bash
# Construye un .glb por item y por género. Aborta si alguna pieza sale mal.
set -u
cd "$(dirname "$0")"
fail=0
for g in m f; do
  python3 forja.py --genero "$g" --salida "h$g" --items "items/$g" >/dev/null || { echo "FALLO forja $g"; exit 1; }
  for f in items/$g/*.forma; do
    id="$(basename "$f" .forma)"
    out="$(npx -y forma-3d eval --scene --json --out "items/$g/$id.glb" "$f" 2>&1)"
    if ! echo "$out" | grep -q '"ok":true'; then
      echo "FALLO $g/$id"
      echo "$out" | tail -3
      fail=1
    fi
  done
done
if [ "$fail" != 0 ]; then exit 1; fi
echo "items: $(ls items/m/*.glb | wc -l) por género"
du -sh items/m items/f
