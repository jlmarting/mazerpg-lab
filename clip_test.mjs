#!/usr/bin/env node
/* clip_test.js — puertas numericas del interpolador de claves.
 *
 *   node clip_test.js          # imprime el informe y sale 1 si algo falla
 *
 * El criterio que decide si el golpe sirve: EN CADA CLAVE el muestreo devuelve
 * el valor de la clave. Si una clave no se alcanza, el golpe no llega a la pose.
 */
import Clip from './clip.js';
import * as PR from './runtime/dist/personajes-runtime.js';
globalThis.PR = PR;   // el muestreador es el del runtime compartido

const fallos = [];
const medidas = {};
const comprobar = (nombre, ok, detalle) => {
  if (!ok) fallos.push(nombre + (detalle === undefined ? '' : ' :: ' + detalle));
  return ok;
};

// ---------------------------------------------------------------- 1. claves
function clavesExactas(clip) {
  let peor = 0, total = 0, alcanzadas = 0;
  for (const canal of Object.keys(clip.canales)) {
    for (const [t, v] of clip.canales[canal]) {
      total++;
      const m = Clip.muestrear(clip, t)[canal];
      const d = Math.abs(m - v);
      if (d === 0) alcanzadas++;
      if (d > peor) peor = d;
      comprobar(`clave exacta ${clip.nombre}/${canal}@${t}`, d < 1e-12, `delta=${d}`);
    }
  }
  return { total, alcanzadas, peorDelta: peor };
}

const golpe = Clip.ejemploGolpe();
const resp = Clip.ejemploRespiracion();
medidas.clavesGolpe = clavesExactas(golpe);
medidas.clavesRespiracion = clavesExactas(resp);

// ---------------------------------------------------------------- 2. linear
const lin = { nombre: 'lin', fps: 30, duracion: 1, bucle: false,
              canales: { x: [[0, 2, 'linear'], [1, 6, 'linear']] } };
const medioLin = Clip.muestrear(lin, 0.5).x;
medidas.linearMedio = { valor: medioLin, esperado: 4, delta: Math.abs(medioLin - 4) };
comprobar('linear: punto medio = media exacta', Math.abs(medioLin - 4) < 1e-9, medioLin);

// ---------------------------------------------------------------- 3. suave
const sua = { nombre: 'sua', fps: 30, duracion: 1, bucle: false,
              canales: { x: [[0, 0, 'suave'], [1, 1, 'suave']] } };
const medioSuave = Clip.muestrear(sua, 0.5).x;
const f = t => Clip.muestrear(sua, t).x;
const h = 1e-3;
const dIni = (f(h) - f(0)) / h;
const dFin = (f(1) - f(1 - h)) / h;
medidas.suave = { medio: medioSuave, deltaMedio: Math.abs(medioSuave - 0.5),
                  derivadaInicio: dIni, derivadaFin: dFin };
comprobar('suave: punto medio = media', Math.abs(medioSuave - 0.5) < 1e-9, medioSuave);
comprobar('suave: derivada ~0 en el inicio (t+-1e-3)', Math.abs(dIni) < 1e-2, dIni);
comprobar('suave: derivada ~0 en el fin (t+-1e-3)', Math.abs(dFin) < 1e-2, dFin);

// ---------------------------------------------------------------- 4. extremos
const antes = Clip.muestrear(golpe, -5), despues = Clip.muestrear(golpe, 5);
const nan = Object.values(antes).concat(Object.values(despues)).some(v => !isFinite(v));
const primera = Object.keys(golpe.canales).every(c => antes[c] === golpe.canales[c][0][1]);
const ultima = Object.keys(golpe.canales).every(c => despues[c] === golpe.canales[c].at(-1)[1]);
medidas.fueraDeRango = { igualPrimera: primera, igualUltima: ultima, hayNaN: nan };
comprobar('t<0 devuelve la primera clave', primera);
comprobar('t>duracion devuelve la ultima clave', ultima);
comprobar('fuera de rango sin NaN', !nan);

// ---------------------------------------------------------------- 5. bucle
const ini = Clip.muestrear(resp, 0), fin = Clip.muestrear(resp, resp.duracion);
let peorBucle = 0;
for (const c of Object.keys(resp.canales)) peorBucle = Math.max(peorBucle, Math.abs(ini[c] - fin[c]));
const probResp = Clip.validar(resp);
medidas.bucle = { canales: Object.keys(ini).length, peorDelta: peorBucle, problemas: probResp };
comprobar('bucle: muestrear(0) == muestrear(duracion)', peorBucle < 1e-12, peorBucle);
comprobar('respiracion valida sin problemas', probResp.length === 0, probResp.join(' | '));

// ---------------------------------------------------------------- 6. validador
const malo = {
  nombre: 'malo', fps: 30, duracion: 1, bucle: true,
  canales: {
    x: [[0, 0], [2, 1, 'linear']],          // fuera de [0,1]
    y: [[0.5, 1], [0.4, 2]],                // tiempos no crecientes
    z: [[0, 0], [1, Infinity]],             // valor no finito
    w: [[0, 0], [1, 1]],                    // bucle abierto (0 != 1)
    q: []                                   // sin claves
  }
};
const probMalo = Clip.validar(malo);
medidas.validador = { detectados: probMalo.length, problemas: probMalo };
comprobar('validador: detecta los 5 defectos', probMalo.length >= 5, probMalo.join(' | '));
comprobar('validador: golpe sin problemas', Clip.validar(golpe).length === 0,
          Clip.validar(golpe).join(' | '));

// ---------------------------------------------------------------- 7. canales
const m = Clip.muestrear({ nombre: 'x', duracion: 1, bucle: false,
                           canales: { x: [[0, 1, 'linear'], [1, 2]] } }, 0.25);
medidas.canalSinClaves = { claves: Object.keys(m), ausente: m.y === undefined };
comprobar('canal sin claves no aparece en la salida', m.y === undefined && Object.keys(m).length === 1);

// ------------------------------------------------- 8. semántica de los easings
const curva = (modo) => Clip.muestrear({ nombre: 'e', duracion: 1, bucle: false,
  canales: { x: [[0, 0, modo], [1, 1, modo]] } }, 0.5).x;
comprobar('easing salida es cuadrática', Math.abs(curva('salida') - 0.75) < 1e-12, curva('salida'));
comprobar('easing suave es smoothstep', Math.abs(curva('suave') - 0.5) < 1e-12, curva('suave'));
comprobar('easing entrada es cuadrática', Math.abs(curva('entrada') - 0.25) < 1e-12, curva('entrada'));
comprobar('easing linear es recta', Math.abs(curva('linear') - 0.5) < 1e-12, curva('linear'));

const informe = { ok: fallos.length === 0, fallos, medidas };
console.log(JSON.stringify(informe, null, 2));
process.exit(fallos.length ? 1 : 0);
