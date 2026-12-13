/* banco/poses.js — datos y curvas de autoría del banco.
 *
 * Sin imports y sin THREE: son poses (ángulos y desplazamientos) y el
 * muestreo de un clip de canales. El esqueleto lo pone el runtime; esto solo
 * decide QUÉ pose se pinta en cada instante.
 */

const ATAQUES = {
  estocada:  { nombre:'estocada',     ritmo:1.15, cuerpo:0.10, brazo:-0.55, ante:-1.55, giro:0.10, dosManos:false, paso:0.55 },
  tajo:      { nombre:'tajo vertical',ritmo:0.95, cuerpo:0.16, brazo:-2.05, ante:-0.30, giro:0.05, dosManos:false, paso:0.30 },
  lateral:   { nombre:'hachazo',      ritmo:0.85, cuerpo:0.22, brazo:-1.10, ante:-0.55, giro:0.85, dosManos:false, paso:0.40 },
  mazazo:    { nombre:'mazazo',       ritmo:0.70, cuerpo:0.30, brazo:-2.45, ante:-0.20, giro:0.40, dosManos:true,  paso:0.25 },
  barrido:   { nombre:'barrido',      ritmo:0.62, cuerpo:0.26, brazo:-0.30, ante:-0.90, giro:1.15, dosManos:true,  paso:0.45 }
};

const POSE_BASE = {
  cadL:0, cadR:0, rodL:0, rodR:0, tobL:0, tobR:0,
  homLx:0, homLz:-0.30, homRx:0, homRz:0.16, codL:-0.42, codR:-0.90,
  torsoX:0, torsoY:0, torsoZ:0, bob:0, sway:0
};
const POSE_QUIETA = POSE_BASE;
function mezclar(a, b, k){ const o = {}; for (const c in a) o[c] = (a[c]||0) + ((b[c]||0)-(a[c]||0))*k; if (b.munR === undefined) o.munR = a.munR; o.giroL = (a.giroL||0) + ((b.giroL||0)-(a.giroL||0))*k; o.giroLz = (a.giroLz||0) + ((b.giroLz||0)-(a.giroLz||0))*k; o.hoja = b.hoja; return o; }

// Pose completa a partir de los canales de un clip: lo que el clip no trae
// vale lo de POSE_BASE (y munR -2,19, que es el reposo implicito de aplicar()).
// Sin esto, `mezclar` rellenaria con 0 y el cross-fade arrancaria con un salto.
const POSE_CLIP = { ...POSE_QUIETA, munR: -2.19, giroL: 0, giroLz: 0 };
function poseCompleta(p) {
  const o = { ...POSE_CLIP };
  if (p) for (const k in p) if (p[k] !== undefined) o[k] = p[k];
  return o;
}
const easeInQuad   = x => x*x;

// Espejo de una pose de baile: izquierda<->derecha, y los canales laterales
// (z, giro, balanceo) cambian de signo. munR no se espeja: la espada sigue en
// la mano derecha.
function espejoBaile(p) {
  return {
    cadL: p.cadR, cadR: p.cadL, cadLz: -p.cadRz, cadRz: -p.cadLz,
    rodL: p.rodR, rodR: p.rodL, tobL: p.tobR, tobR: p.tobL,
    homLx: p.homRx, homRx: p.homLx, homLz: -p.homRz, homRz: -p.homLz,
    codL: p.codR, codR: p.codL,
    torsoX: p.torsoX, torsoY: -p.torsoY, torsoZ: -p.torsoZ,
    bob: p.bob || 0, sway: -p.sway, caida: 0,
    munR: p.munR, cuelloX: p.cuelloX,
  };
}

export const BAILES = [
  // 1 · MOONWALK: peso en una pierna, puntera de la otra marcando el tiempo
  { cadL: -0.02, cadR: -0.02, rodL: 0.30, rodR: 0.12, tobL: 0.10, tobR: 0.34,
    homRx: -0.12, homRz: 0.34, codR: -0.55,
    homLx: -0.16, homLz: -0.36, codL: -0.60,
    torsoX: 0.06, torsoY: -0.10, torsoZ: -0.06, bob: 0, sway: -0.014, caida: 0,
    munR: 0.40, cuelloX: 0.12 },
  // 2 · ANTI-GRAVEDAD: cuerpo recto, brazos abiertos, pies planos
  { cadL: 0, cadR: 0, rodL: 0.08, rodR: 0.08, tobL: 0, tobR: 0,
    homRx: -0.30, homRz: 1.35, codR: -0.15,
    homLx: -0.30, homLz: -1.35, codL: -0.15,
    torsoX: -0.10, torsoY: 0, torsoZ: 0, bob: 0, sway: 0, caida: 0,
    munR: 0.10, cuelloX: -0.18 },
  // 3 · GIRO: brazos recogidos, pierna cruzada
  { cadL: -0.10, cadR: 0.06, rodL: 0.34, rodR: 0.10, tobL: 0.16, tobR: 0.06,
    homRx: -0.55, homRz: 0.55, codR: -1.70,
    homLx: -0.40, homLz: -0.70, codL: -1.40,
    torsoX: 0.04, torsoY: 0.18, torsoZ: 0, bob: 0, sway: 0, caida: 0,
    munR: 0.20, cuelloX: 0 },
  // 4 · PUNTA + mano al sombrero
  { cadL: -0.04, cadR: -0.04, rodL: 0.10, rodR: 0.10, tobL: 0.62, tobR: 0.62,
    homRx: -1.35, homRz: 0.30, codR: -2.00,
    homLx: -0.20, homLz: -1.05, codL: -0.35,
    torsoX: -0.06, torsoY: 0.14, torsoZ: -0.10, bob: 0, sway: 0.010, caida: 0,
    munR: 0.55, cuelloX: -0.10 },
];

// --- bachata: paso básico lateral, 8 tiempos a 120 ppm -------------------
// Un paso por tiempo: derecha, cierra, derecha, TAP. La segunda mitad es el
// mismo barrido al otro lado (espejoBaile). El "pop" de bachata va en el
// tiempo 4 y en el 8: cadera al lado, hombro al contrario, y el pie que no
// pesa marca con la puntera.
export const BACHATA = [
  // 1 · abre derecha
  { cadL: -0.04, cadR: -0.02, cadLz: -0.02, cadRz: 0.26, rodL: 0.18, rodR: 0.22,
    tobL: 0.06, tobR: 0.12,
    homRx: -1.05, homRz: 0.85, codR: -1.35, homLx: -0.35, homLz: -0.85, codL: -1.05,
    torsoX: 0.04, torsoY: -0.06, torsoZ: 0.06, bob: 0, sway: -0.010, caida: 0,
    munR: 0.35, cuelloX: 0.02 },
  // 2 · cierra izquierda, el peso viaja
  { cadL: -0.02, cadR: -0.06, cadLz: -0.14, cadRz: 0.10, rodL: 0.30, rodR: 0.10,
    tobL: 0.18, tobR: 0.05,
    homRx: -1.15, homRz: 0.75, codR: -1.45, homLx: -0.30, homLz: -0.75, codL: -0.95,
    torsoX: 0.03, torsoY: 0.08, torsoZ: -0.08, bob: 0, sway: 0.014, caida: 0,
    munR: 0.25, cuelloX: -0.04 },
  // 3 · abre otra vez
  { cadL: -0.04, cadR: -0.02, cadLz: -0.02, cadRz: 0.22, rodL: 0.16, rodR: 0.28,
    tobL: 0.05, tobR: 0.14,
    homRx: -1.02, homRz: 0.88, codR: -1.32, homLx: -0.38, homLz: -0.86, codL: -1.08,
    torsoX: 0.04, torsoY: -0.08, torsoZ: 0.08, bob: 0, sway: -0.008, caida: 0,
    munR: 0.38, cuelloX: 0.03 },
  // 4 · TAP izquierda y cadera al aire (el pop)
  { cadL: -0.06, cadR: -0.02, cadLz: -0.16, cadRz: 0.08, rodL: 0.36, rodR: 0.06,
    tobL: 0.40, tobR: 0.02,
    homRx: -0.92, homRz: 0.98, codR: -1.22, homLx: -0.48, homLz: -0.92, codL: -1.15,
    torsoX: 0.02, torsoY: 0.16, torsoZ: -0.16, bob: 0, sway: 0.024, caida: 0,
    munR: 0.15, cuelloX: -0.08 },
];

export { ATAQUES, POSE_QUIETA, POSE_CLIP, mezclar, poseCompleta };
