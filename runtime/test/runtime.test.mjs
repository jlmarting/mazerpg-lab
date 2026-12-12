import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {
  Rig, Z, grupoDeNodo, pivoteDe, zonaDeMaterial, fusionarModelo, tintar,
  easeOutCubic, easeInQuad, evaluarClip,
} from '../dist/personajes-runtime.js';

const GRUPOS = [
  'pelvis', 'torso', 'cuello', 'casco', 'petoT', 'escL', 'armaR', 'vaina', 'espalda',
  'cadL', 'cadR', 'rodL', 'rodR', 'tobL', 'tobR', 'homL', 'homR', 'codL', 'codR',
  'munL', 'munR', 'pelo', 'homT', 'homAL', 'homAR', 'guantL', 'guantR',
  'bracL', 'bracR', 'faldL', 'faldR', 'grebL', 'grebR', 'botL', 'botR', 'mochila',
];

function caja(ancho = 1, alto = 1, fondo = 1) {
  const geo = new THREE.BoxGeometry(ancho, alto, fondo);
  geo.deleteAttribute('uv');
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(geo.getAttribute('position').count * 3).fill(0.5), 3));
  return geo;
}

function protoSintetico() {
  const grupos = {};
  for (const grupo of GRUPOS) grupos[grupo] = caja();
  return { altoMm: 22, hombroMm: 4.128, caderaMm: 1.872, grupos, zonas: {} };
}

function secuencia(rig) {
  rig.setEstado('walking');
  rig.orientar(0, 0);
  for (let i = 0; i < 180; i++) {
    rig.orientar(i * 0.01, 0);
    rig.update(1 / 60);
  }
  rig.setEstado('attacking');
  for (let i = 0; i < 40; i++) rig.update(1 / 60);
  rig.setEstado('defending');
  for (let i = 0; i < 40; i++) rig.update(1 / 60);
  rig.setEstado('fallen');
  for (let i = 0; i < 40; i++) rig.update(1 / 60);
  rig.raiz.updateMatrixWorld(true);
}

function huella(rig) {
  const partes = [];
  for (const grupo of GRUPOS) {
    const nodo = rig.joint(grupo);
    if (!nodo) continue;
    nodo.updateWorldMatrix(true, false);
    partes.push(grupo, ...nodo.matrixWorld.elements.map((v) => v.toFixed(6)));
  }
  return createHash('sha256').update(partes.join('|')).digest('hex');
}

test('Z y pivotes: cada pieza se centra en su articulación', () => {
  assert.deepEqual(Z, {
    tobillo: 1.05, rodilla: 7.6, cadera: 13.9, espina: 14.2, cintura: 16.9,
    codo: 16.3, hombro: 21.7, muneca: 11.9, cuello: 21.9,
  });
  const proto = { hombroMm: 4.128, caderaMm: 1.872 };
  assert.equal(pivoteDe('torso', proto)[1], Z.espina);
  assert.equal(pivoteDe('cadL', proto)[1], Z.cadera);
  assert.equal(pivoteDe('rodL', proto)[1], Z.rodilla);
  assert.equal(pivoteDe('codL', proto)[1], Z.codo);
  assert.equal(pivoteDe('munL', proto)[1], Z.muneca);
  assert.equal(pivoteDe('cuello', proto)[1], Z.cuello);
  assert.equal(pivoteDe('cadL', proto)[0], -proto.caderaMm);
  assert.equal(pivoteDe('cadR', proto)[0], proto.caderaMm);
  const goblin = { ...Z, espina: 12.5, muneca: 9.3, hombro: 21.7 };
  assert.equal(pivoteDe('torso', proto, goblin)[1], 12.5);
  assert.notEqual(pivoteDe('torso', proto, goblin)[1], pivoteDe('torso', proto)[1]);
});

test('grupoDeNodo mapea cuerpo, armadura, items y variantes', () => {
  assert.equal(grupoDeNodo('torso'), 'torso');
  assert.equal(grupoDeNodo('thigh_l'), 'cadL');
  assert.equal(grupoDeNodo('hand_r'), 'munR');
  assert.equal(grupoDeNodo('casco_visera'), 'casco');
  assert.equal(grupoDeNodo('escudo_campo'), 'escL');
  assert.equal(grupoDeNodo('arma_hoja'), 'armaR');
  assert.equal(grupoDeNodo('carcaj'), 'mochila');
  assert.equal(grupoDeNodo('pieza_inventada'), null);
  const variantes = { pelo: 'corto', nariz: 'recta', boca: 'neutra' };
  assert.equal(grupoDeNodo('pelo_corto__pelo', variantes), 'pelo');
  assert.equal(grupoDeNodo('pelo_largo__melena', variantes), null);
  assert.equal(grupoDeNodo('nariz_recta', variantes), 'cuello');
  assert.equal(grupoDeNodo('nariz_ancha', variantes), null);
  assert.equal(zonaDeMaterial('piel_goblin'), 'piel');
  assert.equal(zonaDeMaterial('tela'), 'torso');
  assert.equal(zonaDeMaterial('acero'), null);
});

test('fusionarModelo agrupa por nombre y registra tramos de zona', () => {
  const raiz = new THREE.Group();
  const torso = new THREE.Mesh(caja(), new THREE.MeshStandardMaterial({ name: 'tela' }));
  torso.name = 'torso';
  const mano = new THREE.Mesh(caja(), new THREE.MeshStandardMaterial({ name: 'piel' }));
  mano.name = 'hand_r';
  const ruido = new THREE.Mesh(caja(), new THREE.MeshStandardMaterial({ name: 'acero' }));
  ruido.name = 'pieza_inventada';
  raiz.add(torso, mano, ruido);
  const esq = {
    url: 'modelos/cuerpo_m.glb', hombroX: 4.128, caderaX: 1.872,
    variantes: { pelo: 'corto', nariz: 'recta', boca: 'neutra' }, joints: Z,
  };
  const proto = fusionarModelo(raiz, esq, mergeGeometries);
  assert.ok(proto.altoMm > 0);
  assert.ok(proto.grupos.torso);
  assert.ok(proto.grupos.munR);
  assert.equal(proto.grupos.pieza_inventada, undefined);
  assert.equal(proto.zonas.torso[0].zona, 'torso');
  assert.equal(proto.zonas.munR[0].zona, 'piel');
});

test('tintar pinta las zonas sin tocar el proto original', () => {
  const proto = protoSintetico();
  const n = proto.grupos.torso.getAttribute('position').count;
  proto.zonas.torso = [{ desde: 0, hasta: n, zona: 'torso' }];
  const pintado = tintar(proto, { piel: '#ff0000', pelo: '#00ff00', torso: '#0000ff', piernas: '#ffffff' });
  assert.notEqual(pintado.grupos.torso, proto.grupos.torso);
  assert.equal(proto.grupos.torso.getAttribute('color').getX(0), 0.5);
  assert.equal(pintado.grupos.torso.getAttribute('color').getX(0), 0);
  assert.equal(pintado.grupos.torso.getAttribute('color').getZ(0), 1);
});

test('easing y evaluación de clips son deterministas', () => {
  assert.equal(easeOutCubic(0), 0);
  assert.equal(easeOutCubic(1), 1);
  assert.equal(easeInQuad(0.5), 0.25);
  const claves = [{ t: 0, v: 0 }, { t: 1, v: 10 }];
  assert.equal(evaluarClip(claves, 0.5), 5);
  assert.equal(evaluarClip(claves, -1), 0);
  assert.equal(evaluarClip(claves, 2), 10);
  assert.equal(evaluarClip(claves, 0.5, easeOutCubic), 8.75);
  assert.equal(evaluarClip([], 0.5), 0);
});

test('Rig se construye sin WebGL y repite matrices con la misma secuencia', () => {
  const a = new Rig(protoSintetico(), 1, Z);
  const b = new Rig(protoSintetico(), 1, Z);
  assert.equal(a.raiz.scale.y, 1 / 22);
  assert.ok(a.joint('torso'));
  assert.ok(a.joint('munR'));
  assert.equal(a.joint('inexistente'), null);
  secuencia(a);
  secuencia(b);
  const ha = huella(a);
  const hb = huella(b);
  assert.equal(ha, hb);
  // Golden: cambia solo si cambia la matemática del runtime.
  assert.equal(ha, 'e0cc16d8c5d554f5d64e84a6ea9a24e691a3bf4331aa0aad138373092eec1a80');
  const pose = a.poseActual();
  for (const [canal, valor] of Object.entries(pose)) {
    if (typeof valor === 'number') assert.ok(Number.isFinite(valor), `${canal} no es finito`);
  }
});
