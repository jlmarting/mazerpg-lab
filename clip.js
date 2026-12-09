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

    // deslizamiento: ventanas de deslizamiento INTENCIONADO (moonwalk y demas).
    // Forma: [[t0,t1], ...] para los dos pies, o {izq:[[...]], der:[[...]]}.
    // Se valida aqui, con el clip, porque es parte del FORMATO: si las ventanas
    // estan mal, el validador de movimiento no puede dar nada por bueno.
    if (clip.deslizamiento !== undefined && clip.deslizamiento !== null) {
      var dl = clip.deslizamiento, grupos = [];
      if (Array.isArray(dl)) grupos.push(['', dl]);
      else if (typeof dl === 'object') {
        for (var pk in dl) if (Object.prototype.hasOwnProperty.call(dl, pk)) grupos.push([pk + ' ', dl[pk]]);
      } else {
        fallos.push('deslizamiento: tiene que ser [[t0,t1], ...] o {izq:[...], der:[...]}');
      }
      for (var g = 0; g < grupos.length; g++) {
        var nom = grupos[g][0], lista = grupos[g][1];
        if (!Array.isArray(lista)) { fallos.push('deslizamiento ' + nom.trim() + ': no es una lista de ventanas'); continue; }
        for (var w = 0; w < lista.length; w++) {
          var vn = lista[w];
          if (!Array.isArray(vn) || vn.length !== 2 || !isFinite(vn[0]) || !isFinite(vn[1])) {
            fallos.push('deslizamiento ' + nom + 'ventana ' + w + ': no es [t0, t1] con numeros');
            continue;
          }
          if (!(vn[0] < vn[1])) fallos.push('deslizamiento ' + nom + 'ventana ' + w + ': t0 (' + vn[0] + ') tiene que ser menor que t1 (' + vn[1] + ')');
          if (isFinite(dur) && (vn[0] < 0 || vn[1] > dur)) {
            fallos.push('deslizamiento ' + nom + 'ventana ' + w + ': fuera de [0, ' + dur + ']');
          }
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

  // ---------------------------------------------------------------- moonwalk
  // El moonwalk ES un deslizamiento INTENCIONADO: el pie de apoyo va plano y
  // se arrastra hacia atras mientras el otro se levanta con la rodilla doblada
  // y vuelve a posarse. Visto de frente, el cuerpo se queda en el sitio y los
  // pies se van hacia atras: eso es el baile, no un defecto. Por eso el clip lo
  // DECLARA (`deslizamiento`, ventanas por pie) y el validador mide ese tramo
  // aparte; fuera de las ventanas, patinaje sigue siendo patinaje.
  //
  // Los angulos no se escriben a mano: salen de IK de dos huesos contra la
  // tabla de articulaciones, porque la planta tiene que quedar JUSTO en el
  // suelo mientras la cadera se mueve. Con la tabla del humano vale para el
  // humano; `ejemploMoonwalk(J)` lo adapta a la pierna del bicho que lo baila
  // (el goblin mide 11,15 de pierna, no 12,85).
  var MW_J = { tobillo: 1.05, rodilla: 7.60, cadera: 13.90 };   // hf / orco / balrog
  var MW = {
    zancada: 2.10,   // media zancada en z (u): 4,20 u por paso = 26,6 cm
    bob: -0.45,      // cadera baja: sin esto el pie no alcanza atras
    bobOsc: 0.05,
    alto1: 1.45,     // puntera del tramo vertical (u) — umbral de apoyo 0,83
    altoMax: 2.45,   // pico del vuelo con la rodilla doblada
    punta: 0.30,     // puntera del pie libre en el aire (rad)
    rampa: 0.15,     // rampa de aceleracion del arrastre
    espera: 0.07,    // el pie libre sigue apoyado antes de despegar
    sube: 0.26,      // ... sube recto hasta aqui
    finVuelo: 0.68,  // ... vuela hasta aqui y baja recto
    finBaja: 0.90,   // ... y se queda plantado hasta el final
    sway: 0.22, torso: 0.07, brazo: 0.35, cod: 0.12
  };

  function mw01(v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }
  function mwSuave(u) { u = mw01(u); return u * u * (3 - 2 * u); }
  /** 0 -> 1 con rampa de aceleracion y meseta: velocidad 0 en los dos extremos. */
  function mwTrapecio(u, r) {
    u = mw01(u);
    var v = 1 / (1 - r);
    if (u < r) return 0.5 * v * u * u / r;
    if (u > 1 - r) return 1 - 0.5 * v * (1 - u) * (1 - u) / r;
    return 0.5 * v * r + v * (u - r);
  }
  /** IK de dos huesos en el plano sagital: tobillo a (z, y) -> {cad, rod}. */
  function mwIk(z, y, bob, J) {
    var L1 = J.cadera - J.rodilla, L2 = J.rodilla - J.tobillo;
    var dy = y - (J.cadera + bob), dz = z;
    var d = Math.sqrt(dz * dz + dy * dy);
    d = Math.min(d, (L1 + L2) * 0.9995);
    var cos = (d * d - L1 * L1 - L2 * L2) / (2 * L1 * L2);
    var rod = Math.acos(Math.max(-1, Math.min(1, cos)));
    var psi = Math.atan2(-dz, -dy);                              // 0 = recto abajo
    var delta = Math.atan2(L2 * Math.sin(rod), L1 + L2 * Math.cos(rod));
    return { cad: psi - delta, rod: rod };
  }
  /** Pie libre: {z, alto de la PUNTERA, aPie}. Sube recto, vuela, baja recto. */
  function mwVuelo(u, P) {
    var A = P.zancada;
    if (u <= P.espera) return { z: -A, alto: 0, aPie: 0 };
    if (u < P.sube) {
      var k = mwSuave((u - P.espera) / (P.sube - P.espera));
      return { z: -A, alto: P.alto1 * k, aPie: P.punta * k };
    }
    if (u < P.finVuelo) {
      var uu = (u - P.sube) / (P.finVuelo - P.sube);
      return { z: -A + 2 * A * mwTrapecio(uu, P.rampa),
               alto: P.alto1 + (P.altoMax - P.alto1) * Math.sin(Math.PI * uu), aPie: P.punta };
    }
    if (u < P.finBaja) {
      var kb = mwSuave((u - P.finVuelo) / (P.finBaja - P.finVuelo));
      return { z: A, alto: P.alto1 * (1 - kb), aPie: P.punta * (1 - kb) };
    }
    return { z: A, alto: 0, aPie: 0 };
  }
  /** Pose del ciclo en t: media vuelta apoya la derecha, media la izquierda. */
  function mwPose(t, J, P) {
    P = P || MW;
    var T = 1.60, mitad = T / 2;
    var tm = ((t % T) + T) % T;
    var pie = Math.floor(tm / mitad) % 2;               // 0: apoya la derecha
    var u = (tm % mitad) / mitad;
    var w = 2 * Math.PI * tm / T;
    var bob = P.bob + P.bobOsc * Math.cos(w);
    var zAp = P.zancada - 2 * P.zancada * mwTrapecio(u, P.rampa);   // apoyo: atras
    var v = mwVuelo(u, P);
    var kAp = mwIk(zAp, J.tobillo, bob, J);
    // la puntera manda: al apuntar el pie, el tobillo sube lo que baja la punta
    var kLb = mwIk(v.z, J.tobillo + v.alto + 3 * Math.sin(v.aPie), bob, J);
    var tobAp = -(kAp.cad + kAp.rod);                   // planta plana en el suelo
    var tobLb = v.aPie - (kLb.cad + kLb.rod);
    var kD = pie === 0 ? kAp : kLb, kI = pie === 0 ? kLb : kAp;
    var tD = pie === 0 ? tobAp : tobLb, tI = pie === 0 ? tobLb : tobAp;
    var bal = Math.sin(w);
    return {
      bob: bob, sway: P.sway * Math.cos(w),
      torsoX: P.torso + 0.03 * Math.sin(2 * w), torsoZ: -0.10 * Math.cos(w),
      cadR: kD.cad, rodR: kD.rod, tobR: tD, cadL: kI.cad, rodL: kI.rod, tobL: tI,
      homRx: P.brazo * bal, homLx: -P.brazo * bal,
      homRz: 0.16 + 0.10 * bal, homLz: -0.30 - 0.10 * bal,
      codR: -0.90 + P.cod * bal, codL: -0.42 - P.cod * bal
    };
  }

  /** Moonwalk de 1,6 s en bucle: dos pasos, un pie arrastrando siempre.
   *  `J` opcional: tabla de articulaciones plana ({tobillo,rodilla,cadera}) o
   *  el .joints.json del bicho ({z:{...}}). Sin `J`, la del humano. */
  function ejemploMoonwalk(J) {
    var crudo = (J && (J.z || J)) || MW_J;
    var j = {
      tobillo: (typeof crudo.tobillo === 'number') ? crudo.tobillo : MW_J.tobillo,
      rodilla: (typeof crudo.rodilla === 'number') ? crudo.rodilla : MW_J.rodilla,
      cadera: (typeof crudo.cadera === 'number') ? crudo.cadera : MW_J.cadera
    };
    var T = 1.60, dt = 0.02, n = Math.round(T / dt);
    var canales = {};
    Object.keys(mwPose(0, j)).forEach(function (c) { canales[c] = []; });
    for (var i = 0; i <= n; i++) {
      var t = Math.round(T * i / n * 1e6) / 1e6;      // tiempos redondos: clave exacta
      var p = mwPose(t, j);
      for (var c in p) if (Object.prototype.hasOwnProperty.call(p, c)) {
        canales[c].push([t, p[c], 'linear']);
      }
    }
    return {
      nombre: 'moonwalk', fps: 30, duracion: T, bucle: true, canales: canales,
      // ventanas de deslizamiento INTENCIONADO (segundos): el pie que apoya va
      // plano y arrastrando; el que vuela no cuenta y el validador no lo mira.
      deslizamiento: { izq: [[0.80, 1.60]], der: [[0.00, 0.80]] }
    };
  }

  return {
    version: 1,
    easings: EASINGS.slice(),
    easing: easing,
    muestrear: muestrear,
    validar: validar,
    ejemploGolpe: ejemploGolpe,
    ejemploRespiracion: ejemploRespiracion,
    ejemploPatinaje: ejemploPatinaje,
    ejemploMoonwalk: ejemploMoonwalk
  };
});
