/* Puertas de las poses de autoría del banco (F3b, T3).
 *
 *   node --test banco/poses_test.mjs
 *
 * Son datos y curvas, no esqueleto: aquí se fija lo que el banco NO puede
 * cambiar sin darse cuenta (canales base, mezcla, relleno del clip y estilos).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ATAQUES, POSE_QUIETA, POSE_CLIP, BAILES, BACHATA, mezclar, poseCompleta,
} from './poses.js';

const CANALES = ['cadL', 'cadR', 'rodL', 'rodR', 'tobL', 'tobR',
  'homLx', 'homLz', 'homRx', 'homRz', 'codL', 'codR',
  'torsoX', 'torsoY', 'torsoZ', 'bob', 'sway'];

test('POSE_QUIETA es la base que espera el rig', () => {
  for (const canal of CANALES) assert.equal(typeof POSE_QUIETA[canal], 'number', canal);
  assert.equal(POSE_QUIETA.torsoX, 0);
  assert.equal(POSE_QUIETA.bob, 0);
});

test('mezclar respeta los extremos y el punto medio', () => {
  const a = { ...POSE_QUIETA, torsoX: 0, cadL: -1, sway: 0 };
  const b = { ...POSE_QUIETA, torsoX: 0.4, cadL: 1, sway: 2 };
  assert.equal(mezclar(a, b, 0).torsoX, 0);
  assert.equal(mezclar(a, b, 1).torsoX, 0.4);
  assert.equal(mezclar(a, b, 0.5).torsoX, 0.2);
  assert.equal(mezclar(a, b, 0.5).cadL, 0);
  assert.equal(mezclar(a, b, 0.5).sway, 1);
});

test('poseCompleta rellena el clip con el reposo de la mano', () => {
  const p = poseCompleta({ torsoX: 0.2, cadL: 0.1 });
  assert.equal(p.torsoX, 0.2);
  assert.equal(p.cadL, 0.1);
  assert.equal(p.homLz, POSE_CLIP.homLz);
  assert.equal(p.munR, -2.19);
  assert.equal(p.giroL, 0);
});

test('los estilos de ataque siguen siendo los cinco del banco', () => {
  assert.deepEqual(Object.keys(ATAQUES).sort(), ['barrido', 'estocada', 'lateral', 'mazazo', 'tajo']);
  for (const estilo of Object.values(ATAQUES)) {
    assert.ok(estilo.ritmo > 0, 'cada estilo tiene ritmo');
    assert.equal(typeof estilo.dosManos, 'boolean');
  }
});

test('los bailes son datos completos', () => {
  assert.ok(BAILES.length >= 4);
  assert.ok(BACHATA.length >= 4);
  for (const paso of [...BAILES, ...BACHATA]) {
    assert.ok('cadL' in paso && 'rodL' in paso && 'torsoY' in paso, JSON.stringify(paso).slice(0, 60));
  }
});
