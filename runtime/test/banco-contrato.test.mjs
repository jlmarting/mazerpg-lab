/* Contrato del runtime que necesita el banco (F3b, T1).
 *
 *   node --test runtime/test/banco-contrato.test.mjs
 *
 * Puertas: el proto se fusiona desde varias escenas con las medidas del cuerpo;
 * la inspección nombra lo que no se puede montar; `setPose` pinta sin tocar el
 * estado; los easings por nombre son los que espera el banco.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {
  Rig, Z, grupoDeNodo, fusionarModelo, inspeccionarPiezas, EASINGS, easingDe,
} from '../dist/personajes-runtime.js';

/** Caja con nombre, color y base en y=0 (como una pieza del GLB). */
function caja(alto, nombre, ancho = 1) {
  const geo = new THREE.BoxGeometry(ancho, alto, ancho);
  geo.deleteAttribute('uv');
  const n = geo.getAttribute('position').count;
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.5), 3));
  const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x888888 }));
  malla.name = nombre;
  malla.position.y = alto / 2;
  return malla;
}

function escena(...mallas) {
  const raiz = new THREE.Group();
  for (const malla of mallas) raiz.add(malla);
  return raiz;
}

const ESQ = {
  url: 'cuerpo_m.glb',
  hombroX: 4.128,
  caderaX: 1.872,
  variantes: { pelo: 'corto' },
  joints: Z,
};

test('fusiona varias escenas y toma las medidas del cuerpo', () => {
  const cuerpo = escena(caja(22, 'torso'));
  const item = escena(caja(50, 'hombrera_l'));
  item.children[0].position.y = 25;

  const proto = fusionarModelo([cuerpo, item], ESQ, mergeGeometries);

  assert.equal(proto.altoMm, 22000, 'el alto sale del cuerpo, no del item');
  assert.ok(proto.grupos.torso, 'el cuerpo se fusiona');
  assert.ok(proto.grupos.homT, 'el item de la segunda escena también');
});

test('inspección: piezas sin grupo, variantes descartadas y grupos vacíos', () => {
  const raiz = escena(
    caja(1, 'torso'),
    caja(1, 'pieza_rara'),
    caja(1, 'pelo_largo__x'),
    caja(1, 'nariz_aguilena'),
  );
  raiz.updateMatrixWorld(true);

  const informe = inspeccionarPiezas(raiz, ESQ);

  assert.deepEqual(informe.sinGrupo, ['pieza_rara']);
  assert.deepEqual(informe.porVariante, ['pelo_largo__x']);
  assert.ok(informe.gruposVacios.includes('casco'));
  assert.ok(!informe.gruposVacios.includes('torso'));
  assert.ok(!informe.porVariante.includes('nariz_aguilena'),
    'sin variante declarada, la nariz no se descarta');
});

test('sin variante de nariz/boca no se descarta ninguna pieza', () => {
  const sinVariantes = { ...ESQ, variantes: { pelo: 'corto' } };
  assert.equal(grupoDeNodo('nariz_aguilena', sinVariantes.variantes), 'cuello');
  assert.equal(grupoDeNodo('boca_fina', sinVariantes.variantes), 'cuello');
  assert.equal(grupoDeNodo('pelo_largo__x', sinVariantes.variantes), null);
  assert.equal(grupoDeNodo('pelo_corto__x', sinVariantes.variantes), 'pelo');
});

test('el alias _N no duplica la geometría de un grupo', () => {
  const raiz = escena(caja(1, 'casco_0'), caja(1, 'casco_1'));
  const proto = fusionarModelo(raiz, ESQ, mergeGeometries);
  const vertices = proto.grupos.casco.getAttribute('position').count;
  assert.equal(vertices, 48, 'dos cajas de 24 vértices, sin duplicar');
});

test('setPose pinta la pose sin tocar el estado', () => {
  const proto = fusionarModelo(escena(caja(22, 'torso'), caja(1, 'thigh_l')), ESQ, mergeGeometries);
  const rig = new Rig(proto, 22, Z);
  const pose = {
    cadL: 0.1, cadR: 0.2, rodL: 0.3, rodR: 0.4, tobL: 0.5, tobR: 0.6,
    homLx: 0.7, homLz: 0.8, homRx: 0.9, homRz: 1.0,
    codL: 1.1, codR: 1.2, torsoX: 0.13, torsoY: 0.14, torsoZ: 0.15,
    bob: 0.16, sway: 0.17, caida: 0.18, hoja: 0.5,
  };

  rig.setEstado('walking');
  rig.setPose(pose);

  const cadL = rig.joint('cadL');
  const torso = rig.joint('torso');
  assert.ok(cadL && torso);
  assert.ok(Math.abs(cadL.rotation.x - 0.1) < 1e-9);
  assert.ok(Math.abs(torso.rotation.x - 0.13) < 1e-9);
  assert.ok(Math.abs(torso.rotation.y - 0.14) < 1e-9);
  assert.equal(rig.estado, 'walking', 'pintar una pose no cambia el estado');
  assert.equal(rig.poseActual().torsoX, 0.13);
  assert.equal(rig.poseActual().hoja, 0.5);
});

test('easing por nombre', () => {
  assert.equal(EASINGS.lineal(0.25), 0.25);
  assert.equal(easingDe('suave')(0.5), 0.5);
  assert.equal(easingDe('entrada')(0.5), 0.25);
  assert.equal(easingDe('salida')(0.5), 0.75, 'cuadrática, la de los clips del banco');
  assert.equal(easingDe('linear')(0.25), 0.25, 'alias de lineal');
  assert.equal(easingDe('inventado'), EASINGS.suave, 'un nombre raro cae a suave');
});
