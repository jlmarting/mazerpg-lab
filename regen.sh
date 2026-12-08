#!/bin/sh
# forja -> GLB -> juego, en un paso. Uso: ./regen.sh
# Los nombres del juego no coinciden con los de la forja, y las copias a mano
# se quedan viejas: esto lo hace siempre igual.
set -e
cd "$(dirname "$0")"

python3 forja.py --genero m --salida hm
python3 forja.py --genero f --salida hf
for t in goblin esqueleto orco minotauro balrog; do
  python3 forja.py --npc "$t" --salida "npc_$t"
done

evalua() {  # $1 = fichero de la forja, $2 = nombre que busca el juego
  # Si la eval falla, forma-3d NO reescribe el .glb: quedaba el viejo y el banco
  # enseñaba una version anterior sin avisar. Aqui se comprueba y se corta.
  salida=$(npx -y forma-3d eval --scene --json --out "$1.glb" "$1.forma" 2>&1)
  case "$salida" in
    *'"ok":true'*) ;;
    *) echo "FALLO la forja de $1:"; echo "$salida" | tail -5; exit 1 ;;
  esac
  cp "$1.glb" "$HOME/Proyectos/html/mazerpg/public/modelos/$2.glb"
}

evalua hm guerrero
evalua hf heroina
evalua npc_goblin goblin
evalua npc_esqueleto esqueleto
evalua npc_orco orco
evalua npc_minotauro minotauro
evalua npc_balrog balrog

python3 banco.py
ls -la "$HOME/Proyectos/html/mazerpg/public/modelos"/*.glb | awk '{printf "%8d %s\n", $5, $9}'
