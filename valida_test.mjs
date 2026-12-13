#!/usr/bin/env node
/* valida_test.js — puertas numericas del validador de movimiento.
 *
 *   node valida_test.js        # informe + sale 1 si algo falla
 *
 * Lo que decide si esto sirve no es que el codigo corra: es que la cinematica
 * directa caiga donde dice la tabla de articulaciones y que un clip MALO
 * conocido salga malo por la razon correcta.
 */
import { createRequire } from 'node:module';
import Clip from './clip.js';
import Valida from './valida.js';
import * as PR from './runtime/dist/personajes-runtime.js';
const require = createRequire(import.meta.url);
globalThis.PR = PR;   // el muestreador es el del runtime compartido

const fallos = [];
const medidas = {};
const comprobar = (nombre, ok, detalle) => {
  if (!ok) fallos.push(nombre + (detalle === undefined ? '' : ' :: ' + detalle));
  return ok;
};
const r2 = v => Math.round(v * 100) / 100;

// ------------------------------------------------- 1. FK contra la tabla J
// con todos los canales a 0 (base vacia) el esqueleto tiene que caer en J.
const CERO = {};   // base sin POSE_BASE: angulos 0 en todo
const q0 = Valida.postura(null, 0, null, CERO);
const Y = k => q0[k].y;
const fk = {
  tobillo: { y: r2(Y('tobilloL')), esperado: Valida.J.tobillo },
  rodilla: { y: r2(Y('rodillaL')), esperado: Valida.J.rodilla },
  cadera: { y: r2(Y('caderaL')), esperado: Valida.J.cadera },
  cintura: { y: r2(Y('cintura')), esperado: Valida.J.cintura },
  pecho: { y: r2(Y('pecho')), esperado: Valida.J.pecho },
  hombro: { y: r2(Y('hombroL')), esperado: Valida.J.hombro },
  codo: { y: r2(Y('codoL')), esperado: Valida.J.codo },
  muneca: { y: r2(Y('munecaL')), esperado: Valida.J.muneca }
};
let peorFk = 0;
for (const k of Object.keys(fk)) peorFk = Math.max(peorFk, Math.abs(fk[k].y - fk[k].esperado));
medidas.fk = { nudos: fk, peorError: r2(peorFk) };
comprobar('FK: tobillo en y=1,05', Math.abs(fk.tobillo.y - 1.05) < 0.01, fk.tobillo.y);
comprobar('FK: rodilla en y=7,60', Math.abs(fk.rodilla.y - 7.6) < 0.01, fk.rodilla.y);
comprobar('FK: los 8 nudos a <0,01 de J', peorFk < 0.01, 'peor=' + peorFk);
comprobar('FK: con todo a 0 el pie toca el suelo (y=0)',
  Math.abs(q0.pieL.baja) < 0.01 && Math.abs(q0.pieR.baja) < 0.01,
  q0.pieL.baja + ' / ' + q0.pieR.baja);
comprobar('FK: cadera y rodilla separadas en x (lateral, no sagital)',
  Math.abs(q0.caderaL.x + q0.caderaR.x) < 1e-9, q0.caderaL.x + ',' + q0.caderaR.x);

// --------------------------------------- 2. casos conocidos: rodL y cadL
// rodL gira la RODILLA en el tobillo: rodilla quieta, tobillo se mueve.
const clipDe = c => ({ nombre: 'x', fps: 30, duracion: 1, bucle: false,
                       canales: Object.fromEntries(Object.entries(c).map(([k, v]) => [k, [[0, v]]])) });
const conRod = Valida.postura(clipDe({ rodL: 1.0 }), 0, null, CERO);
const conCad = Valida.postura(clipDe({ cadL: 1.0 }), 0, null, CERO);
const d = (a, b) => r2(Math.hypot(a.y - b.y, a.z - b.z));
medidas.rodL1 = {
  deltaRodilla: d(conRod.rodillaL, q0.rodillaL),
  deltaTobillo: d(conRod.tobilloL, q0.tobilloL),
  deltaLateral: d(conRod.rodillaR, q0.rodillaR)
};
medidas.cadL1 = {
  deltaRodilla: d(conCad.rodillaL, q0.rodillaL),
  deltaTobillo: d(conCad.tobilloL, q0.tobilloL),
  deltaDerecha: d(conCad.rodillaR, q0.rodillaR)
};
comprobar('rodL=1,0 deja la rodilla quieta', medidas.rodL1.deltaRodilla === 0, medidas.rodL1.deltaRodilla);
comprobar('rodL=1,0 mueve el tobillo (>5 u)', medidas.rodL1.deltaTobillo > 5, medidas.rodL1.deltaTobillo);
comprobar('rodL=1,0 es solo de su pierna', medidas.rodL1.deltaLateral === 0);
comprobar('cadL=1,0 mueve la rodilla (>5 u)', medidas.cadL1.deltaRodilla > 5, medidas.cadL1.deltaRodilla);
comprobar('cadL=1,0 mueve el tobillo mas que la rodilla',
  medidas.cadL1.deltaTobillo > medidas.cadL1.deltaRodilla);

// ------------------------------------------------- 3. respiracion (buena)
const resp = Clip.ejemploRespiracion();
const iResp = Valida.analizar(resp);
medidas.respiracion = { ok: iResp.ok, problemas: iResp.problemas.map(p => p.tipo + ': ' + p.texto),
                        medidas: iResp.medidas };
comprobar('respiracion: patinaje bajo (<5 cm/s)', iResp.medidas.patinaje.max_cm_s < 5,
  iResp.medidas.patinaje.max_cm_s);
comprobar('respiracion: sin penetracion (>=0 cm)', iResp.medidas.penetracion_cm >= -0.01,
  iResp.medidas.penetracion_cm);
comprobar('respiracion: apoyo > 0,9', iResp.medidas.apoyo > 0.9, iResp.medidas.apoyo);
comprobar('respiracion: sin problemas', iResp.problemas.length === 0,
  iResp.problemas.map(p => p.texto).join(' | '));

// ------------------------------------------------- 4. clip MALO: patinaje
const pat = Clip.ejemploPatinaje();
const iPat = Valida.analizar(pat);
const tiposPat = iPat.problemas.map(p => p.tipo);
medidas.patinaje = { ok: iPat.ok, tipos: tiposPat,
                     problemas: iPat.problemas.map(p => p.gravedad + ' ' + p.texto),
                     medidas: iPat.medidas };
comprobar('patinaje: sale como problema', tiposPat.indexOf('patinaje') >= 0, tiposPat.join(','));
comprobar('patinaje: por encima del umbral grave (>20 cm/s)',
  iPat.medidas.patinaje.max_cm_s > 20, iPat.medidas.patinaje.max_cm_s);
comprobar('patinaje: NO hay penetracion (el defecto es solo uno)',
  iPat.medidas.penetracion_cm >= -0.01, iPat.medidas.penetracion_cm);
comprobar('patinaje: los dos pies en el suelo (apoyo ~1)', iPat.medidas.apoyo > 0.99,
  iPat.medidas.apoyo);
comprobar('patinaje: el clip es valido estructuralmente',
  tiposPat.indexOf('estructura') < 0, tiposPat.join(','));
const sev = iPat.problemas.find(p => p.tipo === 'patinaje');
comprobar('patinaje: gravedad grave', sev && sev.gravedad === 'grave', sev && sev.gravedad);

// ------------------------------------------------- 5. golpe (pies quietos)
const golpe = Clip.ejemploGolpe();
const iGolpe = Valida.analizar(golpe);
medidas.golpe = { ok: iGolpe.ok, problemas: iGolpe.problemas.map(p => p.texto),
                  medidas: iGolpe.medidas };
comprobar('golpe: patinaje bajo (<5 cm/s)', iGolpe.medidas.patinaje.max_cm_s < 5,
  iGolpe.medidas.patinaje.max_cm_s);
comprobar('golpe: sin penetracion', iGolpe.medidas.penetracion_cm >= -0.01,
  iGolpe.medidas.penetracion_cm);
comprobar('golpe: apoyo total (los pies no se mueven)', iGolpe.medidas.apoyo > 0.99,
  iGolpe.medidas.apoyo);
comprobar('golpe: centro de masa dentro de la base', iGolpe.medidas.centro_masa.fuera_cm === 0,
  iGolpe.medidas.centro_masa.fuera_cm);

// ------------------------------------------------- 6. flotacion y hundimiento
const vuela = { nombre: 'flota', fps: 30, duracion: 1, bucle: false,
                canales: { bob: [[0, 3], [1, 4, 'linear']] } };
const iVuela = Valida.analizar(vuela);
medidas.flotacion = { ok: iVuela.ok, medidas: iVuela.medidas,
                      tipos: iVuela.problemas.map(p => p.tipo) };
comprobar('flotacion: 1.0 cuando sube el cuerpo 3-4 u', iVuela.medidas.flotacion === 1,
  iVuela.medidas.flotacion);
comprobar('flotacion: detectada como problema', iVuela.problemas.some(p => p.tipo === 'flotacion'));

const hunde = { nombre: 'hunde', fps: 30, duracion: 1, bucle: false,
                canales: { bob: [[0, 0], [1, -2, 'linear']] } };
const iHunde = Valida.analizar(hunde);
medidas.penetracion = { cm: iHunde.medidas.penetracion_cm, tipos: iHunde.problemas.map(p => p.tipo) };
comprobar('penetracion: bob -2 u sale como ~-12,7 cm', iHunde.medidas.penetracion_cm < -12,
  iHunde.medidas.penetracion_cm);
comprobar('penetracion: detectada', iHunde.problemas.some(p => p.tipo === 'penetracion'));

// ------------------------------------------------- 7. bucle: valor y derivada
const triangulo = { nombre: 'triangulo', fps: 30, duracion: 1, bucle: true,
                    canales: { bob: [[0, 0, 'linear'], [0.5, 0.5, 'linear'], [1, 0, 'linear']] } };
const iTri = Valida.analizar(triangulo);
medidas.bucleTriangulo = iTri.medidas.bucle;
comprobar('bucle: el triangulo cierra en valor (validar no protesta por valor)',
  !iTri.problemas.some(p => p.tipo === 'estructura'),
  iTri.problemas.map(p => p.texto).join(' | '));
comprobar('bucle: el triangulo pega tiron en el empalme', iTri.problemas.some(p => p.tipo === 'bucle'),
  JSON.stringify(iTri.medidas.bucle));
comprobar('respiracion: el empalme NO pega tiron (easing suave)',
  iResp.medidas.bucle.tiron.delta < 0.05, JSON.stringify(iResp.medidas.bucle.tiron));

// ------------------------------------------------- 8. independencia de fps
const a15 = Valida.analizar(Object.assign({}, resp, { fps: 15 }));
const a120 = Valida.analizar(Object.assign({}, resp, { fps: 120 }));
medidas.independenciaFps = { fps15: a15.medidas.patinaje.max_cm_s, fps120: a120.medidas.patinaje.max_cm_s };
comprobar('patinaje: no depende de los fps (<10 % entre 15 y 120)',
  Math.abs(a15.medidas.patinaje.max_cm_s - a120.medidas.patinaje.max_cm_s) <
  0.1 * Math.max(0.01, a120.medidas.patinaje.max_cm_s) + 0.05,
  JSON.stringify(medidas.independenciaFps));

// ------------------------------------------------- 9. centro de masa fuera
const inclina = { nombre: 'inclina', fps: 30, duracion: 1, bucle: false,
                  canales: { torsoX: [[0, 0], [0.5, 1.2, 'linear'], [1, 0]] } };
const iInc = Valida.analizar(inclina);
medidas.centroMasa = iInc.medidas.centro_masa;
// la base de apoyo es la planta entera (31,7 cm de talon a puntera con la
// bota del GLB): para salirse hay que inclinarse de verdad
comprobar('centro de masa: inclinar el tronco 1,2 rad lo saca de la base',
  iInc.medidas.centro_masa.fuera_cm > 2, iInc.medidas.centro_masa.fuera_cm);

// ------------------------------------------------- 10. salida con numeros
comprobar('la salida trae medidas y no un booleano a secas',
  typeof iGolpe.medidas.patinaje.max_cm_s === 'number' &&
  typeof iGolpe.medidas.flotacion === 'number' &&
  typeof iGolpe.medidas.apoyo === 'number');

// ------------------------------------ 11. moonwalk: deslizamiento intencionado
// El moonwalk ES un deslizamiento: el pie de apoyo va plano y se arrastra. El
// clip lo declara en `deslizamiento` y el validador lo mide APARTE. Lo que hay
// que demostrar no es que el moonwalk salga verde, sino que las ventanas no
// han vuelto ciego al validador: el mismo clip sin ventanas (o con las
// ventanas en otro sitio) tiene que volver a salir rojo.
const mw = Clip.ejemploMoonwalk();
const iMw = Valida.analizar(mw);
medidas.moonwalk = { ok: iMw.ok, problemas: iMw.problemas.map(p => p.gravedad + ': ' + p.texto),
                     patinaje: iMw.medidas.patinaje.max_cm_s,
                     deslizamiento: iMw.medidas.deslizamiento,
                     apoyo: iMw.medidas.apoyo, penetracion: iMw.medidas.penetracion_cm,
                     centro: iMw.medidas.centro_masa.fuera_cm, bucle: iMw.medidas.bucle };
comprobar('moonwalk: valida OK', iMw.ok, iMw.problemas.map(p => p.texto).join(' | '));
comprobar('moonwalk: sin patinaje fuera de ventana (<5 cm/s)',
  iMw.medidas.patinaje.max_cm_s < 5, iMw.medidas.patinaje.max_cm_s);
comprobar('moonwalk: declara deslizamiento intencionado (>20 cm/s)',
  iMw.medidas.deslizamiento.max_cm_s > 20, iMw.medidas.deslizamiento.max_cm_s);
comprobar('moonwalk: el deslizamiento es el que se declaro (>40 cm en total)',
  iMw.medidas.deslizamiento.total_cm > 40, iMw.medidas.deslizamiento.total_cm);
comprobar('moonwalk: penetracion 0 cm (planta plana en el suelo)',
  iMw.medidas.penetracion_cm >= -0.05 && iMw.medidas.penetracion_cm <= 0.05,
  iMw.medidas.penetracion_cm);
comprobar('moonwalk: apoyo >= 0,9 (un pie siempre en el suelo)',
  iMw.medidas.apoyo >= 0.9, iMw.medidas.apoyo);
comprobar('moonwalk: centro de masa dentro de la base',
  iMw.medidas.centro_masa.fuera_cm < 10, iMw.medidas.centro_masa.fuera_cm);
comprobar('moonwalk: el bucle no pega tiron',
  iMw.medidas.bucle.tiron && iMw.medidas.bucle.tiron.delta < 0.5,
  JSON.stringify(iMw.medidas.bucle.tiron));

// claves exactas y bucle exacto
let peorClave = 0, nClaves = 0;
for (const canal of Object.keys(mw.canales)) {
  for (const [t, v] of mw.canales[canal]) {
    peorClave = Math.max(peorClave, Math.abs(Clip.muestrear(mw, t)[canal] - v));
    nClaves++;
  }
}
const iniMw = Clip.muestrear(mw, 0), finMw = Clip.muestrear(mw, mw.duracion);
let peorBucle = 0;
for (const k of Object.keys(mw.canales)) peorBucle = Math.max(peorBucle, Math.abs(iniMw[k] - finMw[k]));
medidas.moonwalkClaves = { claves: nClaves, peorErrorClave: peorClave, peorErrorBucle: peorBucle };
comprobar('moonwalk: en cada clave el muestreo ES la clave (error 0)', peorClave === 0, peorClave);
comprobar('moonwalk: muestrear(0) == muestrear(duracion) en todos los canales (<1e-12)',
  peorBucle < 1e-12, peorBucle);

// el clip NO se ha vuelto verde por las ventanas: sin ellas vuelve a patinar
const sinVent = Object.assign({}, mw); delete sinVent.deslizamiento;
const iSin = Valida.analizar(sinVent);
const patSin = iSin.problemas.find(p => p.tipo === 'patinaje');
medidas.moonwalkSinVentanas = { ok: iSin.ok, patinaje: iSin.medidas.patinaje.max_cm_s,
                                gravedad: patSin && patSin.gravedad };
comprobar('moonwalk SIN ventanas: vuelve a salir patinaje grave (no se debilito el validador)',
  !!patSin && patSin.gravedad === 'grave' && iSin.ok === false,
  JSON.stringify(medidas.moonwalkSinVentanas));

// y con las ventanas donde NO desliza, tambien
const malVent = Object.assign({}, mw, { deslizamiento: { izq: [[0, 0.20]], der: [[0.80, 1.00]] } });
const iMalVent = Valida.analizar(malVent);
comprobar('moonwalk con las ventanas en otro sitio: sigue saliendo patinaje grave',
  iMalVent.problemas.some(p => p.tipo === 'patinaje' && p.gravedad === 'grave'),
  JSON.stringify(iMalVent.medidas.patinaje.porPie.L.max_cm_s));

// ventanas mal formadas = estructura invalida (no se puede declarar de cualquier manera)
const ventMala = Object.assign({}, mw, { deslizamiento: { izq: [[1.2, 0.4]] } });
comprobar('deslizamiento mal formado (t0 > t1) sale como estructura',
  Clip.validar(ventMala).some(f => f.indexOf('deslizamiento') === 0) &&
  !Valida.analizar(ventMala).ok,
  Clip.validar(ventMala).join(' | '));
comprobar('deslizamiento fuera de [0, duracion] sale como estructura',
  Clip.validar(Object.assign({}, mw, { deslizamiento: [[0, 2.5]] }))
    .some(f => f.indexOf('deslizamiento') === 0));

// el moonwalk se genera por pierna: en el goblin (11,15 de pierna) tambien aterriza
const gob = require('./npc_goblin.joints.json').z;
const gobPlano = { tobillo: gob.tobillo, rodilla: gob.rodilla, cadera: gob.cadera,
                   espina: gob.espina, cintura: gob.cintura, pecho: gob.pecho, hombro: gob.hombro,
                   cuello: gob.cuello, codo: gob.codo, muneca: gob.muneca,
                   hombro_x: 2.736, cadera_x: 1.56 };
const iGob = Valida.analizar(Clip.ejemploMoonwalk(gob), { J: gobPlano });
medidas.moonwalkGoblin = { ok: iGob.ok, apoyo: iGob.medidas.apoyo,
                           penetracion: iGob.medidas.penetracion_cm,
                           patinaje: iGob.medidas.patinaje.max_cm_s,
                           problemas: iGob.problemas.map(p => p.texto) };
comprobar('moonwalk en el goblin: tambien valida (la pierna mide 11,15, no 12,85)',
  iGob.ok && iGob.medidas.apoyo > 0.9, JSON.stringify(medidas.moonwalkGoblin));

// y el negativo de siempre sigue rojo: la puerta que no se toca
comprobar('el negativo NO se ha debilitado: ejemploPatinaje sigue grave',
  iPat.ok === false && iPat.problemas.some(p => p.tipo === 'patinaje' && p.gravedad === 'grave'));

const informe = { ok: fallos.length === 0, fallos, medidas };
console.log(JSON.stringify(informe, null, 2));
process.exit(fallos.length ? 1 : 0);
