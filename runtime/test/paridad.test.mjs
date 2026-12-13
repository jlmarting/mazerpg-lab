/* Golden de paridad poses × equipo del rig único (F3b, T5).
 *
 *   node --test runtime/test/paridad.test.mjs
 *
 * Fija lo que el banco pinta con el runtime: mismas poses → mismas matrices y
 * misma visibilidad de equipo. Si el runtime cambia una pose o un porte sin
 * querer, aquí se ve. Regenerar el golden es un acto consciente:
 *   node runtime/test/generar-paridad.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { Rig, Z } from '../dist/personajes-runtime.js';
import { construirProto } from './paridad-casos.mjs';

const TOL = 1e-9;
const fixture = JSON.parse(await readFile(new URL('./fixtures/paridad-banco.json', import.meta.url), 'utf8'));

test('el golden cubre poses y equipos del banco', () => {
  assert.equal(fixture.contrato, 1);
  assert.equal(fixture.casos.length, 6, '3 poses × 2 equipos');
  assert.ok(fixture.grupos.length >= 30);
});

test('las matrices de cada grupo no cambian', () => {
  const proto = construirProto();
  for (const caso of fixture.casos) {
    const rig = new Rig(proto, 22, Z);
    rig.setPose(caso.pose);
    rig.aplicarEquipo(caso.equipo);
    rig.raiz.updateMatrixWorld(true);
    for (const [grupo, esperadas] of Object.entries(caso.matrices)) {
      const nodo = rig.joint(grupo);
      assert.ok(nodo, `${caso.nombre}: falta el grupo ${grupo}`);
      nodo.matrix.elements.forEach((valor, i) => {
        assert.ok(Math.abs(valor - esperadas[i]) <= TOL,
          `${caso.nombre}/${grupo}[${i}]: ${valor} != ${esperadas[i]}`);
      });
    }
  }
});

test('la visibilidad del equipo no cambia', () => {
  const proto = construirProto();
  for (const caso of fixture.casos) {
    const rig = new Rig(proto, 22, Z);
    rig.setPose(caso.pose);
    rig.aplicarEquipo(caso.equipo);
    rig.raiz.traverse((o) => {
      if (!o.isMesh || !o.name.startsWith('rig:')) return;
      const grupo = o.name.slice(4);
      if (!(grupo in caso.visibles)) return;
      assert.equal(o.visible, caso.visibles[grupo], `${caso.nombre}: visibilidad de ${grupo}`);
    });
  }
});
