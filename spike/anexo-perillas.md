## Qué mueve cada perilla

Datos del propio código de la forja (`forja.py`), para que no haya que adivinarlos.

| perilla | grupo | qué mueve | rango |
|---|---|---|---|
| `hombros` | cuerpo | radio X: Ancho de hombros: semieje X del anillo 6 del torso (el más ancho). También coloca el arranque de los brazos. | 2.36 – 4.98 |
| `cadera` | cuerpo | radio X: Ancho de cadera: semieje X del anillo inferior del torso. | 2.496 – 4.62 |
| `cintura` | cuerpo | radio X: Ancho de cintura: semieje X de los anillos centrales del torso. | 1.68 – 3.66 |
| `pecho` | cuerpo | radio Y: Profundidad (adelante-atrás) del torso: semieje Y de todos los anillos. El cuerpo es más plano que ancho. | 1.616 – 2.952 |
| `cuello` | cuerpo | radio X: Radio del cuello: cierra el anillo superior del torso (×1,55 en X, ×1,35 en Y) y fija dónde apoya la barbilla. | 0.896 – 1.68 |
| `mandibula` | cuerpo | multiplicador: Ancho de la mandíbula en la cara. | 0.72 – 1.272 |
| `cabeza` | cuerpo | multiplicador: Tamaño del cráneo (se multiplica con `estilo.cabeza`). | 0.776 – 1.2 |
| `talle` | cuerpo | multiplicador: Sin efecto: `forja.py` lo acepta pero no lo lee. *(sin efecto)* | 0.8 – 1.2 |
| `rotula` | estilo | multiplicador: Cuánto sobresale la esfera de la articulación sobre el hueso (1,03 = continuo; sube, y la rodilla se abomba). | 0.824 – 1.236 |
| `tapa` | estilo | multiplicador: Afilado del extremo del miembro dentro de la rótula (1,0 = sin escalón). | 0.8 – 1.2 |
| `cabeza` | estilo | multiplicador: Multiplica el cráneo sobre el tamaño de cuerpo (1,10 = cabeza de anime). | 0.8 – 1.2 |
| `cuello` | estilo | multiplicador: Grosor del cuello por separado del torso (0,78 = cuello fino). | 0.624 – 0.936 |
| `muslo` | estilo | multiplicador: Sin efecto: `forja.py` lo acepta pero no lo lee. *(sin efecto)* | 0.656 – 0.984 |
| `brazo` | estilo | multiplicador: Sin efecto: `forja.py` lo acepta pero no lo lee. *(sin efecto)* | 0.8 – 1.2 |

Los anillos del torso están a estas alturas (Z): 13,30 · 15,70 · 16,90 · 17,90 · 19,30 · 21,60 · 22,25 · 21,90.
