# Descartado y por qué

Lo que **no** está en `RONDAS.md` porque se revirtió o se abandonó. Un registro
de rondas que solo enseña lo que funcionó miente por omisión: la mitad del
trabajo fue descubrir que un camino no llevaba a ningún sitio.

Se apunta aquí a mano, al cerrar la ronda, solo cuando algo se ha tirado.

| qué se intentó | por qué se tiró |
|---|---|
| Sacar los pivotes del **bbox de la malla** en el banco | El centro de la caja del grupo «cabeza» es el cráneo, no la base del cuello. Los nudos salían donde no gira nada. Revertido (`git checkout -- anim.tpl.html`). |
| Un nudo **«pecho»** a media altura del tronco | El pecho no es una articulación: el tronco es un hueso rígido de la cintura al cuello. Se quitó el nudo y el tronco pasó a girar en la cintura. |
| Pivote del tronco **en la cintura estrecha (16,9)** | Es el punto estrecho de la túnica, no donde dobla un cuerpo. Se movió a `Z['espina'] = 14,2` (línea de la cadera) con clave nueva, para no arrastrar cinturón, vaina ni pliegues: el dobladillo pasó de cubrir el 12,5 % a **75 %**. |
| **Cubo flotante sobre la cabeza** atribuido al casco | Era la **pelvis** del banco, colocada en (0,0,0) por falta de pivote en `orig`: 13,3 unidades alta. El casco mide 3,94 de ancho con 0,47 de acolchado sobre un cráneo de 3,37 — estaba bien. Diagnosticarlo requirió arreglar antes el banco, que exponía el dato y no el objeto dibujado. |
| **Zoom de rueda con factor fijo** por evento (0,93) | Un ratón manda 6-8 eventos por muesca: una vuelta recorría medio rango y se clavaba en el tope. Sustituido por paso proporcional al `deltaY`, tope 2 % por evento. |
| Tres GLB de items reexportados que **cambiaban bytes sin motivo** (`arco_madera`, `brazales_acero`, `guanteletes_acero`) | No aportaban nada verificable. Revertidos antes de commitear. |
| **Editar los vértices del cuerpo**, no solo de los objetos | 35 mallas con rig: mover un vértice del tronco abre la costura con la pelvis. Aplazado hasta que haya una razón concreta. |
| Llevar el **parche de vértices al juego** | **Decidido 2026-12-13:** el cliente recibe **solo el GLB cocinado**; el parche queda como herramienta de autoría/diagnóstico. La edición de producto será por **parámetros de forja**. |

## Fallos conocidos y sin arreglar

| qué | estado |
|---|---|
| Arrastrar la **rodilla** en el maniquí no tiene tope articular: 6 rad de un tirón | El resolutor nuevo ya tiene tope; falta aplicarlo a las asas antiguas. |
| `__mani.arrastrar(k, pt)` (API sintética) devuelve **NaN** | Previo a esta noche; con ratón real funciona. Impide probar el arrastre sin ratón. |
| **Peto de acero rígido**: al inclinarse deja ver la túnica entre peto y quijotes | No es agujero del cuerpo (0 px). Pide articular la armadura: pieza de cintura del peto. |
| **Esqueleto, minotauro y balrog** con el eje nuevo (14,2) | Regenerados y copiados, pero sin medir: solo se comprobó goblin, orco y los dos humanos. |
| La columna del banco **no cabe entera** a 800 px de alto con letra de 15 px | Pide scroll. El zoom queda fijo arriba, así que no se pierde. |
