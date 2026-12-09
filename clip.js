/* clip.js — clips de claves con TIEMPO para el banco de mazerpg.
 *
 * Un clip NO es una pose ni un suavizado: es una lista de claves con instante.
 * El muelle (`mezclar(pose, objetivo, dt/0.085)`) nunca alcanza el objetivo de
 * forma exacta; aquí cada clave se pisa en su t y el golpe llega a la pose.
 *
 * FORMATO
 *   { nombre, fps, duracion, bucle,
 *     canales: { torsoX: [[t, valor, easing], ...], ... } }
 *
 *   t en segundos, dentro de [0, duracion].
 *   easing de la clave de ORIGEN del tramo:
 *     'linear' | 'suave' (smoothstep) | 'entrada' (t²) | 'salida' (1-(1-t)²)
 *   Una clave sin easing hereda 'suave'.
 *
 * REGLAS DE MUESTREO
 *   antes de la primera clave  -> valor de la primera
 *   despues de la ultima       -> valor de la ultima
 *   entre dos claves           -> interpolacion con el easing de la de origen
 *   canal sin claves           -> NO aparece (manda la pose base)
 *
 * Modulo independiente: ni three, ni DOM, ni dependencias. En el navegador
 * queda en `window.Clip`; en node, en `module.exports`.
 */
(function (raiz, fabrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabrica();
  else raiz.Clip = fabrica();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var EASINGS = ['linear', 'suave', 'entrada', 'salida'];
  var TOL_BUCLE = 1e-9;

  /** Curva de easing normalizada: u en [0,1] -> [0,1]. */
  function easing(u, modo) {
    switch (modo) {
      case 'linear':  return u;
      case 'entrada': return u * u;                       // arranca lento
      case 'salida':  return 1 - (1 - u) * (1 - u);       // arranca rapido
      case 'suave':                                    // smoothstep
      default:        return u * u * (3 - 2 * u);
    }
  }

  /** Valor de un canal en t. Los extremos se devuelven TAL CUAL (exactos). */
  function muestrearCanal(claves, t) {
    var n = claves.length;
    if (!n) return undefined;
    // busqueda binaria: ultima clave con t_clave <= t
    var lo = 0, hi = n - 1, i = -1;
    while (lo <= hi) {
      var m = (lo + hi) >> 1;
      if (claves[m][0] <= t) { i = m; lo = m + 1; } else { hi = m - 1; }
    }
    if (i < 0) return claves[0][1];              // antes de la primera
    if (i >= n - 1) return claves[n - 1][1];     // despues de la ultima
    var a = claves[i], b = claves[i + 1];
    var u = (t - a[0]) / (b[0] - a[0]);
    // clave exacta (o t fuera del tramo por redondeo): valor exacto, sin easing
    if (!(u > 0)) return a[1];
    if (u >= 1) return b[1];
    var e = easing(u, a[2] || 'suave');
    if (e === 0) return a[1];
    if (e === 1) return b[1];
    return a[1] + (b[1] - a[1]) * e;
  }

  /** Pose de canales en el instante t (segundos). */
  function muestrear(clip, t) {
    var salida = {};
    if (!clip || !clip.canales) return salida;
    if (typeof t !== 'number' || !isFinite(t)) t = (t > 0) ? clip.duracion : 0;
    for (var canal in clip.canales) {
      if (!Object.prototype.hasOwnProperty.call(clip.canales, canal)) continue;
      var claves = clip.canales[canal];
      if (!Array.isArray(claves) || !claves.length) continue;
      var v = muestrearCanal(claves, t);
      if (v !== undefined) salida[canal] = v;
    }
    return salida;
  }

  /** Lista de problemas del clip (vacia = valido). */
  function validar(clip) {
    var fallos = [];
    if (!clip || typeof clip !== 'object') return ['clip: no es un objeto'];
    if (typeof clip.nombre !== 'string' || !clip.nombre) fallos.push('clip: falta nombre');
    if (!isFinite(clip.duracion) || clip.duracion <= 0) fallos.push('clip: duracion no es un numero > 0');
    if (clip.fps !== undefined && (!isFinite(clip.fps) || clip.fps <= 0)) fallos.push('clip: fps no es un numero > 0');
    if (typeof clip.bucle !== 'boolean') fallos.push('clip: bucle tiene que ser booleano');
    if (!clip.canales || typeof clip.canales !== 'object') {
      fallos.push('clip: faltan canales');
      return fallos;
    }
    var dur = clip.duracion;
    var canales = Object.keys(clip.canales);
    if (!canales.length) fallos.push('clip: no tiene ningun canal');

    for (var k = 0; k < canales.length; k++) {
      var canal = canales[k];
      var claves = clip.canales[canal];
      if (!Array.isArray(claves) || !claves.length) { fallos.push('canal ' + canal + ': sin claves'); continue; }
      var anterior = -Infinity;
      for (var i = 0; i < claves.length; i++) {
        var c = claves[i];
        if (!Array.isArray(c) || c.length < 2) {
          fallos.push('canal ' + canal + ' clave ' + i + ': no es [t, valor, easing]');
          continue;
        }
        var t = c[0], v = c[1], ez = c[2];
        if (!isFinite(t)) fallos.push('canal ' + canal + ' clave ' + i + ': t no finito');
        else if (isFinite(dur) && (t < 0 || t > dur)) {
          fallos.push('canal ' + canal + ' clave ' + i + ': t=' + t + ' fuera de [0, ' + dur + ']');
        }
        if (!isFinite(v)) fallos.push('canal ' + canal + ' clave ' + i + ': valor no finito');
        if (ez !== undefined && EASINGS.indexOf(ez) < 0) {
          fallos.push('canal ' + canal + ' clave ' + i + ': easing desconocido "' + ez + '"');
        }
        if (isFinite(t)) {
          if (t <= anterior) fallos.push('canal ' + canal + ' clave ' + i + ': tiempos no crecientes (t=' + t + ')');
          anterior = t;
        }
      }
    }

    // bucle: en t=duracion cada canal tiene que valer lo mismo que en t=0
    if (clip.bucle === true && isFinite(dur)) {
      var ini = muestrear(clip, 0), fin = muestrear(clip, dur);
      for (var j = 0; j < canales.length; j++) {
        var cn = canales[j];
        if (!(cn in ini) || !(cn in fin)) continue;
        var d = Math.abs(ini[cn] - fin[cn]);
        if (!(d <= TOL_BUCLE)) {
          fallos.push('bucle abierto en ' + cn + ': t=0 da ' + ini[cn] + ', t=' + dur + ' da ' + fin[cn] +
                      ' (delta ' + d + ')');
        }
      }
    }
    return fallos;
  }

  // ---------------------------------------------------------------- ejemplos
  // Los clips NO se escriben a mano: salen de una tabla de FASES y se generan
  // por canal. Cambiar el golpe es cambiar la tabla, no reescribir 25 claves.

  // Reposo = POSE_BASE para los canales que toca el golpe. munR no esta en
  // POSE_BASE; -2,19 es el valor implicito de `aplicar()` (0.30 + (-2.19)).
  // codR -0,55 es el reposo REAL de poseQuieto(): si el clip arrancase en
  // -0,90 (POSE_BASE) habria un salto de 0,35 rad ya en el primer fotograma.
  var REPOSO = { torsoX: 0, homRz: 0.16, codR: -0.55, munR: -2.19, giroL: 0 };

  // anticipo (0-0,25) -> golpe (0,25-0,45) con impacto en 0,35 -> recuperacion
  // homRz barre el brazo por fuera (+0,70) y lo CRUZA al golpear (-0,55); munR
  // es el snap de la muneca: -0,60 deja la hoja horizontal al frente (misma
  // receta que poseTajo), no colgando del antebrazo.
  var FASES_GOLPE = [
    { t: 0.00, torsoX: 0,     homRz: 0.16,  codR: -0.55, munR: -2.19, giroL: 0,     ease: 'suave'  },
    { t: 0.25, torsoX: -0.16, homRz: 0.70,  codR: -2.10, munR: 0.16,  giroL: 0.40,  ease: 'salida' },
    { t: 0.35, torsoX: 0.30,  homRz: -0.55, codR: -0.25, munR: -0.60, giroL: -0.35, ease: 'suave'  },
    { t: 0.45, torsoX: 0.20,  homRz: -0.30, codR: -0.40, munR: -0.50, giroL: -0.22, ease: 'suave'  },
    { t: 0.90, torsoX: 0,     homRz: 0.16,  codR: -0.55, munR: -2.19, giroL: 0,     ease: 'suave'  }
  ];

  /** Golpe de espada de 0,9 s: anticipacion, impacto y recuperacion. */
  function ejemploGolpe() {
    var canales = {};
    Object.keys(REPOSO).forEach(function (canal) {
      canales[canal] = FASES_GOLPE.map(function (f) { return [f.t, f[canal], f.ease]; });
    });
    return { nombre: 'golpe de espada', fps: 30, duracion: 0.90, bucle: false, canales: canales };
  }

  /** Respiracion de 1,2 s en bucle: bob y sway con ida y vuelta. */
  function ejemploRespiracion() {
    var duracion = 1.20, N = 4;                 // 5 claves: 0 · 0,3 · 0,6 · 0,9 · 1,2
    var canales = { bob: [], sway: [] };
    for (var i = 0; i <= N; i++) {
      var u = i / N;
      // la ultima clave se fuerza a 0: sin() en PI da 1,2e-16 y el bucle
      // tiene que cerrar EXACTO, no "casi"
      var ida = (i === N) ? 0 : Math.sin(Math.PI * u);
      var t = Math.round(duracion * u * 1e6) / 1e6;
      canales.bob.push([t, 0.016 * ida, 'suave']);   // sube al inspirar
      canales.sway.push([t, 0.012 * ida, 'suave']);
    }
    return { nombre: 'respiracion', fps: 30, duracion: duracion, bucle: true, canales: canales };
  }

  /** CLIP MALO A PROPOSITO: 1,2 s en bucle meciendo el cuerpo ±1,20 u en sway
   *  con las piernas quietas, o sea con los dos pies clavados en el suelo.
   *  Es el caso conocido del validador de movimiento: si no sale PATINAJE
   *  (>20 cm/s) es que el validador no mide nada. bob va de 0 a 0,10 (nunca
   *  negativo) para que el defecto sea UNO: desliza, no atraviesa el suelo. */
  function ejemploPatinaje() {
    var duracion = 1.20, N = 8;
    var canales = { sway: [], bob: [] };
    for (var i = 0; i <= N; i++) {
      var u = i / N;
      var t = Math.round(duracion * u * 1e6) / 1e6;
      var ida = (i === N) ? 0 : Math.sin(2 * Math.PI * u);
      var bob = (i === N) ? 0 : 0.05 * (1 - Math.cos(2 * Math.PI * u));
      canales.sway.push([t, 1.20 * ida, 'linear']);
      canales.bob.push([t, bob, 'linear']);
    }
    return { nombre: 'patinaje (malo a proposito)', fps: 30, duracion: duracion,
             bucle: true, canales: canales };
  }

  return {
    version: 1,
    easings: EASINGS.slice(),
    easing: easing,
    muestrear: muestrear,
    validar: validar,
    ejemploGolpe: ejemploGolpe,
    ejemploRespiracion: ejemploRespiracion,
    ejemploPatinaje: ejemploPatinaje
  };
});
