/* Puertas del pegamento banco ↔ runtime (F3b, T2).
 *
 *   node --test banco/proto_test.mjs
 *
 * No necesita navegador: escenas sintéticas de `BoxGeometry`, como el runtime.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import * as PR from '../runtime/dist/personajes-runtime.js';
import { esqueletoDe, construir, informePiezas, resumenPiezas } from './proto.js';

const JOINTS = {
  genero: 'm',
  z: { suelo: 0, tobillo: 1.05, rodilla: 7.6, cadera: 13.9, espina: 14.2,
       cintura: 16.9, pecho: 19.3, hombro: 21.7, cuello: 21.9, muneca: 11.9, codo: 16.3 },
  hombro_x: 3.475,
  cadera_x: 1.872,
};

function caja(alto, nombre) {
  const geo = new THREE.BoxGeometry(1, alto, 1);
  geo.deleteAttribute('uv');
  const n = geo.getAttribute('position').count;
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.5), 3));
  const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x999999 }));
  malla.name = nombre;
  malla.position.y = alto / 2;
  return malla;
}

function escena(...mallas) {
  const raiz = new THREE.Group();
  for (const malla of mallas) raiz.add(malla);
  return raiz;
}

test('esqueletoDe traduce el joints.json del banco', () => {
  const esq = esqueletoDe(JOINTS, { pelo: 'corto' }, 'cuerpo_m.glb');
  assert.equal(esq.hombroX, 3.475);
  assert.equal(esq.caderaX, 1.872);
  assert.equal(esq.joints, JOINTS.z);
  assert.equal(esq.variantes.pelo, 'corto');
  assert.throws(() => esqueletoDe({ genero: 'm' }), /sin z/);
});

test('construir fusiona cuerpo + item y respeta las medidas del cuerpo', () => {
  const esq = esqueletoDe(JOINTS, { pelo: 'corto' });
  const cuerpo = escena(caja(22, 'torso'));
  const item = escena(caja(30, 'hombrera_l'));
  item.children[0].position.y = 24;

  const proto = construir(PR, [cuerpo, item], esq, mergeGeometries);

  assert.equal(proto.altoMm, 22000);
  assert.ok(proto.grupos.torso && proto.grupos.homT);
});

test('las variantes del manifiesto filtran el pelo', () => {
  const esq = esqueletoDe(JOINTS, { pelo: 'largo' });
  const proto = construir(PR, [escena(caja(1, 'pelo_corto__a'), caja(1, 'pelo_largo__b'))],
    esq, mergeGeometries);
  const vertices = proto.grupos.pelo.getAttribute('position').count;
  assert.equal(vertices, 24, 'solo la variante larga');
});

test('informePiezas y su resumen', () => {
  const esq = esqueletoDe(JOINTS, { pelo: 'corto' });
  const escenas = [escena(caja(1, 'torso'), caja(1, 'pieza_rara'), caja(1, 'pelo_largo__x'))];
  const informe = informePiezas(PR, escenas, esq);
  assert.deepEqual(informe.sinGrupo, ['pieza_rara']);
  assert.deepEqual(informe.porVariante, ['pelo_largo__x']);
  assert.match(resumenPiezas(informe), /sin grupo: pieza_rara/);
  assert.match(resumenPiezas(informe), /otra variante: pelo_largo__x/);
});

test('resumen limpio cuando todo monta', () => {
  const esq = esqueletoDe(JOINTS, { pelo: 'corto' });
  const informe = informePiezas(PR, [escena(caja(1, 'torso'))], esq);
  assert.equal(informe.sinGrupo.length, 0);
  assert.equal(informe.porVariante.length, 0);
  assert.equal(resumenPiezas(informe), 'todas las piezas montadas');
});
