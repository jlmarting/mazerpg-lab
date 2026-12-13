# personajes-runtime

Núcleo compartido de personajes 3D del taller. Extraído del `Rig` de producción
del juego en **F3a**; el `Marioneta` del banco sigue siendo el runtime de
autoría hasta F3b.

## Frontera

El runtime **no conoce**:

- `IEntidadRPG`, `RanuraEquipo`, `EQUIPO_*` ni perfiles de clase;
- celdas, ranuras, zonas o estados de un juego concreto;
- el DOM, el cargador GLB ni rutas del bundle.

Sí conoce:

- `Proto`: geometría fusionada por grupo y tramos de zona;
- `EsqueletoClase`: articulaciones, `hombro_x`/`cadera_x` y variantes de rostro;
- `Rig`: poses, clips de ataque, equipo visible y tinte.

El host traduce su contrato/perfil a `EsqueletoClase` + `Proto`, decide la
altura y resuelve las rutas de los GLB.

## API

```ts
import {
  Rig, Z, GRUPOS, grupoDeNodo, pivoteDe, zonaDeMaterial,
  fusionarModelo, inspeccionarPiezas, tintar,
  EASINGS, easingDe, easeOutCubic, easeInQuad, easeSuave, evaluarClip,
} from './dist/personajes-runtime.js';
```

- `fusionarModelo(raiz | raiz[], esqueleto, mergeGeometries)` — la primera raíz
  es el cuerpo y fija las medidas (`altoMm`, `hombroMm`, `caderaMm`); el resto
  (items) se fusiona contra ellas. La función de fusión se inyecta para que el
  runtime no arrastre el cargador ni los addons de three.
- `inspeccionarPiezas(raiz | raiz[], esqueleto)` — `{ sinGrupo, porVariante,
  gruposVacios }`; `fusionarModelo` lo usa para avisar por consola.
- `new Rig(proto, alturaDelHost, joints)` — `raiz` es el `Object3D` que el host
  coloca en su escena. `update(dt)` es la única entrada de tiempo.
- `joint(grupo)` y `poseActual()` — introspección barata para pruebas y banco.
- `setPose(pose)` — pinta una pose de autoría sin avanzar el reloj ni cambiar el
  estado (la usa el banco).
- `aplicarEquipo({ casco, peto, escudo, arma, ... })` — el host traduce sus
  ranuras a estos booleanos.
- `EASINGS` / `easingDe(nombre)` — vocabulario de easing de los clips
  (`lineal`, `suave`, `entrada`, `salida`).

## Build

```bash
npm install
npx tsc -p runtime/tsconfig.json
node --test runtime/test/*.test.mjs
```

Salida comprometida: `runtime/dist/personajes-runtime.js` +
`runtime/dist/personajes-runtime.d.ts`. El juego copia ambos con
`scripts/sync-runtime.mjs` a `src/render/runtime/`; el taller no importa nada
del juego.

## Determinismo

`Rig` no usa `Date.now()` ni `Math.random()`. La variante de ataque rota en
ciclo, no al azar. Misma `Proto` + misma secuencia de `dt` → mismas matrices.

## Deuda de F3b

- `Marioneta` (banco) no se ha retirado todavía: el banco pasa al runtime en
  T2–T3 de la ronda `20261213a-f3b-banco-runtime`.
- La capa de clips por canales (`evaluarClip`) aún no se cablea al banco; T4.
