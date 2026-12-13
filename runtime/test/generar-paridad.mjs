/* Genera el golden de paridad poses × equipo del rig (F3b, T5).
 *
 *   node runtime/test/generar-paridad.mjs
 *
 * No hay azar ni reloj: mismo runtime → mismo JSON byte a byte. El test
 * `paridad.test.mjs` reconstruye el rig desde el fixture y exige las mismas
 * matrices y la misma visibilidad.
 */
import { writeFile } from 'node:fs/promises';
import { Rig, GRUPOS, Z } from '../dist/personajes-runtime.js';
import { POSES, EQUIPOS, construirProto } from './paridad-casos.mjs';

const proto = construirProto();
const casos = [];

for (const [nombrePose, pose] of Object.entries(POSES)) {
  for (const [nombreEquipo, equipo] of Object.entries(EQUIPOS)) {
    const rig = new Rig(proto, 22, Z);
    rig.setPose(pose);
    rig.aplicarEquipo(equipo);
    rig.raiz.updateMatrixWorld(true);
    const matrices = {};
    const visibles = {};
    for (const grupo of GRUPOS) {
      const nodo = rig.joint(grupo);
      if (!nodo) continue;
      matrices[grupo] = nodo.matrix.elements.slice();
    }
    rig.raiz.traverse((o) => {
      if (o.isMesh && o.name.startsWith('rig:')) visibles[o.name.slice(4)] = o.visible;
    });
    casos.push({ nombre: `${nombrePose}/${nombreEquipo}`, pose, equipo, matrices, visibles });
  }
}

const salida = { contrato: 1, grupos: GRUPOS, casos };
await writeFile(new URL('./fixtures/paridad-banco.json', import.meta.url),
  JSON.stringify(salida, null, 2) + '\n', 'utf8');
console.log(`paridad: ${casos.length} casos, ${GRUPOS.length} grupos`);
