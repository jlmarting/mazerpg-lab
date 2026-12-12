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
  Rig, Z, grupoDeNodo, pivoteDe, zonaDeMaterial,
  fusionarModelo, tintar, easeOutCubic, easeInQuad, evaluarClip,
} from './dist/personajes-runtime.js';
```

- `fusionarModelo(raiz, esqueleto, mergeGeometries)` — la función de fusión se
  inyecta para que el runtime no arrastre el cargador ni los addons de three.
- `new Rig(proto, alturaDelHost, joints)` — `raiz` es el `Object3D` que el host
  coloca en su escena. `update(dt)` es la única entrada de tiempo.
- `joint(grupo)` y `poseActual()` — introspección barata para pruebas y banco.
- `aplicarEquipo({ casco, peto, escudo, arma, ... })` — el host traduce sus
  ranuras a estos booleanos.

## Build

```bash
npm install
npx tsc -p runtime/tsconfig.json
node --test runtime/test/runtime.test.mjs
```

Salida comprometida: `runtime/dist/personajes-runtime.js` +
`runtime/dist/personajes-runtime.d.ts`. El juego copia ambos con
`scripts/sync-runtime.mjs` a `src/render/runtime/`; el taller no importa nada
del juego.

## Determinismo

`Rig` no usa `Date.now()` ni `Math.random()`. La variante de ataque rota en
ciclo, no al azar. Misma `Proto` + misma secuencia de `dt` → mismas matrices.

## Deuda de F3b

- `Marioneta` (banco) no se ha reescrito: la paridad visual y de medición con
  el banco queda para F3b.
- La capa de clips por canales (`evaluarClip`) no está cableada al `Rig`; las
  poses de ataque siguen siendo funciones con su propio tiempo.
- El aviso de piezas sin grupo/pivote es parcial: `fusionarModelo` avisa si la
  fusión falla, pero los nodos que no mapea se siguen descartando como antes.
