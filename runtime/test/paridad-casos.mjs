/* Casos de paridad poses × equipo del rig (F3b, T5).
 *
 * Los usan el generador del golden y el test: misma entrada, mismo resultado.
 * Sintéticos a propósito: sin GLB ni navegador, como el resto del runtime.
 */
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { GRUPOS, fusionarModelo, Z } from '../dist/personajes-runtime.js';

export const ESQ = {
  url: '', hombroX: 4.128, caderaX: 1.872,
  variantes: { pelo: 'corto' }, joints: Z,
};

export const POSES = {
  quieta: {
    cadL: 0, cadR: 0, rodL: 0, rodR: 0, tobL: 0, tobR: 0,
    homLx: 0, homLz: 0.30, homRx: 0, homRz: -0.14, codL: -0.40, codR: -0.24,
    torsoX: 0, torsoY: 0, torsoZ: 0, bob: 0, sway: 0, caida: 0,
  },
  tajo: {
    cadL: -0.1, cadR: 0.12, rodL: 0.3, rodR: 0.22, tobL: 0.05, tobR: 0.18,
    homLx: -0.2, homLz: -0.35, homRx: -1.9, homRz: 0.6, codL: -0.5, codR: -0.3,
    torsoX: 0.16, torsoY: 0.2, torsoZ: 0.05, bob: -0.4, sway: 0.07, caida: 0,
    hoja: -0.3,
  },
  andar: {
    cadL: 0.35, cadR: -0.3, rodL: 0.15, rodR: 0.55, tobL: 0.1, tobR: -0.05,
    homLx: 0.3, homLz: 0.2, homRx: -0.35, homRz: -0.1, codL: -0.35, codR: -0.5,
    torsoX: 0.02, torsoY: -0.08, torsoZ: 0.01, bob: 0.03, sway: -0.02, caida: 0,
    cuelloX: -0.01,
  },
};

export const EQUIPOS = {
  completo: { casco: true, peto: true, escudo: true, arma: true, hombros: true, brazos: true, faldon: true, piernas: true, mochila: true },
  desnudo: { casco: false, peto: false, escudo: false, arma: false, hombros: false, brazos: false, faldon: false, piernas: false, mochila: false },
};

const NOMBRES = {
  pelvis: 'pelvis', torso: 'torso', cuello: 'cuello', casco: 'casco_acero',
  petoT: 'peto', escL: 'escudo_roble', armaR: 'arma_acero', vaina: 'vaina',
  espalda: 'escudo_roble', cadL: 'thigh_l', cadR: 'thigh_r',
  rodL: 'shin_l', rodR: 'shin_r', tobL: 'foot_l', tobR: 'foot_r',
  homL: 'uparm_l', homR: 'uparm_r', codL: 'forearm_l', codR: 'forearm_r',
  munL: 'hand_l', munR: 'hand_r', pelo: 'pelo_corto__pelo', homT: 'hombrera_l',
  homAL: 'rerebrazal_l', homAR: 'rerebrazal_r', guantL: 'guantelete_l',
  guantR: 'guantelete_r', bracL: 'brazal_l', bracR: 'brazal_r',
  faldL: 'quijote_l', faldR: 'quijote_r', grebL: 'greba_l', grebR: 'greba_r',
  botL: 'bota_l_suela', botR: 'bota_r_suela', mochila: 'mochila',
};

function caja(nombre) {
  const geo = new THREE.BoxGeometry(1, 1, 1);
  geo.deleteAttribute('uv');
  const n = geo.getAttribute('position').count;
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.5), 3));
  const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial());
  malla.name = nombre;
  malla.position.y = 0.5;
  return malla;
}

export function construirProto() {
  const raiz = new THREE.Group();
  for (const grupo of GRUPOS) raiz.add(caja(NOMBRES[grupo] || grupo));
  return fusionarModelo(raiz, ESQ, mergeGeometries);
}
