/* valida.js — validador de MOVIMIENTO de un clip de claves (banco de mazerpg).
 *
 * Un clip puede tener los angulos bien y aun asi ser malo: los pies patinan,
 * atraviesan el suelo o el cuerpo flota. Eso no se ve mirando y no depende de
 * los fps. Este modulo reconstruye el esqueleto (cinematica directa desde la
 * tabla de articulaciones + los canales) y MIDE:
 *
 *   a) PATINAJE     cm/s de desplazamiento horizontal de un pie EN APOYO
 *   b) PENETRACION  cm de la Y minima de cualquier pie (negativa = bajo el suelo)
 *   c) FLOTACION    fraccion del clip sin ningun pie en apoyo
 *   d) APOYO        fraccion con 1 o 2 pies en el suelo (y con los dos)
 *   e) CENTRO DE MASA  cm que el punto medio caderas+hombros sale de la base
 *   f) BUCLE        validar(clip) + derivada de los canales en el empalme
 *
 * CONVENCIONES (las del rig, verificadas contra `aplicar()` de la plantilla)
 *   eje X = lateral (sway), eje Y = arriba (bob), eje Z = adelante (+Z).
 *   Un hueso que cuelga de su padre va en (0,-L,0): con angulo positivo se va
 *   hacia -Z (atras). Asi "rodilla hacia atras = rotacion positiva".
 *   Un hijo que esta POR ENCIMA del pivote (cuello, hombros, cintura) se va
 *   hacia +Z con torsoX positivo: el tronco se inclina adelante.
 *
 * Sin dependencias. En node: require('./valida.js') (necesita clip.js al lado).
 * En el navegador: window.Valida (se carga DESPUES de clip.js).
 */
(function (raiz, fabrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabrica(require('./clip.js'));
  else raiz.Valida = fabrica(raiz.Clip);
})(typeof globalThis !== 'undefined' ? globalThis : this, function (Clip) {
  'use strict';

  // ------------------------------------------------------------- constantes
  // PIE: medido en hf.glb — la suela (bota_l_suela) va de z=-2 a z=+3 y su
  // planta esta 1,05 bajo el tobillo (J.z.tobillo). La bota cuelga del grupo
  // tobL, asi que en reposo el punto mas bajo cae exactamente en y=0.
  var PIE = { talon: -2.0, puntera: 3.0 };
  var ALTO_DEF = 27.6;          // alto del cuerpo humano, unidades de forja
  var ALTO_CM_DEF = 175;        // ... y su equivalente real: 1 u = 6,34 cm
  var UMBRAL_APOYO = 0.03;      // "en apoyo" = punto mas bajo < 3 % del alto

  var PATINA_AVISO = 5;         // cm/s
  var PATINA_GRAVE = 20;        // cm/s
  var PEN_AVISO = 0.5;          // cm bajo el suelo
  var PEN_GRAVE = 2.0;
  var FLOTA_AVISO = 0.20;       // 20 % del clip sin apoyo
  var FLOTA_GRAVE = 0.60;
  var APOYA_AVISO = 0.80;       // apoyo por debajo del 80 %
  var COM_AVISO = 10;           // cm fuera de la base de apoyo
  var COM_GRAVE = 25;
  var TIRON_AVISO = 0.5;        // salto de derivada en el empalme (u/s o rad/s)
  var TIRON_GRAVE = 2.0;

  // Tabla de articulaciones del humano (hf.joints.json). Se puede pisar con
  // opts.J: el banco pasa la del personaje en curso.
  var J_DEF = {
    suelo: 0, tobillo: 1.05, rodilla: 7.60, cadera: 13.90, espina: 14.20,
    cintura: 16.90, pecho: 19.30, hombro: 21.70, cuello: 21.90,
    codo: 16.30, muneca: 11.90, hombro_x: 2.832, cadera_x: 2.31
  };

  // POSE_BASE de la plantilla: lo que el clip no trae vale esto, igual que
  // `poseCompleta()` en el banco. Si no, el codo del golpe se mediria recto.
  var BASE = {
    cadL: 0, cadR: 0, rodL: 0, rodR: 0, tobL: 0, tobR: 0,
    homLx: 0, homLz: -0.30, homRx: 0, homRz: 0.16, codL: -0.42, codR: -0.90,
    torsoX: 0, torsoY: 0, torsoZ: 0, bob: 0, sway: 0
  };

  // Canales que existen en la pose. Uno que no este aqui es un nombre mal
  // escrito: no mueve nada y el clip parece medido cuando no lo esta.
  var CANALES = ['cadL', 'cadR', 'cadLz', 'cadRz', 'rodL', 'rodR', 'tobL', 'tobR',
    'homLx', 'homLz', 'homRx', 'homRz', 'codL', 'codR', 'torsoX', 'torsoY', 'torsoZ',
    'bob', 'sway', 'munR', 'munL', 'cuelloX', 'giroL', 'giroLz', 'hoja', 'caida'];

  // ---------------------------------------------------------------- helpers
  function juntar(a, b) {
    var o = {}, k;
    for (k in a) if (Object.prototype.hasOwnProperty.call(a, k)) o[k] = a[k];
    if (b) for (k in b) if (Object.prototype.hasOwnProperty.call(b, k) && b[k] !== undefined) o[k] = b[k];
    return o;
  }
  function n(v, def) { return (typeof v === 'number' && isFinite(v)) ? v : (def || 0); }
  function red(v, d) { var f = Math.pow(10, d === undefined ? 3 : d); return Math.round(v * f) / f; }

  // -------------------------------------------------------- cinematica directa
  // Rotaciones de three: Euler 'XYZ' compone M = Rx·Ry·Rz, o sea que se aplica
  // primero Rz y despues Rx. Verificado contra el rig del banco: con
  // torsoX 0,30 · homRz -0,55 · codR -0,25, el codo sale en (0,652, 16,967,
  // 0,856) y la muneca en (-1,576, 13,173, 0,822) — y esto da lo mismo.
  function rx(v, a) {
    var c = Math.cos(a), s = Math.sin(a);
    return { x: v.x, y: v.y * c - v.z * s, z: v.y * s + v.z * c };
  }
  function ry(v, a) {
    var c = Math.cos(a), s = Math.sin(a);
    return { x: v.x * c + v.z * s, y: v.y, z: -v.x * s + v.z * c };
  }
  function rz(v, a) {
    var c = Math.cos(a), s = Math.sin(a);
    return { x: v.x * c - v.y * s, y: v.x * s + v.y * c, z: v.z };
  }
  function mas(a, b) { return { x: a.x + b.x, y: a.y + b.y, z: a.z + b.z }; }
  /** Rx(tX)·Ry(tY)·Rz(tZ), la rotacion del tronco tal cual la pone el rig. */
  function tronco(v, tX, tY, tZ) { return rx(ry(rz(v, tZ), tY), tX); }

  /**
   * postura(clip|null, t, J, base) -> articulaciones.
   * x lleva el sway del cuerpo (unico desplazamiento lateral ademas de las
   * aperturas); y y z salen de la cadena. `clip` puede ser null: es la base.
   * No se modela el giro de cintura (torsoY) ni el de pelvis: son YAW.
   */
  function postura(clip, t, J, base) {
    var j = juntar(J_DEF, J || {});
    var p = juntar(base || BASE, clip ? Clip.muestrear(clip, t) : null);

    var bob = n(p.bob), sway = n(p.sway);
    var cadera = j.cadera, espina = (j.espina != null ? j.espina : cadera + 0.30);
    var tX = n(p.torsoX), tY = n(p.torsoY), tZ = n(p.torsoZ);

    // Punto del eje del tronco a la altura `alt`: el tronco pivota en la ESPINA.
    function eje(alt) {
      var d = alt - espina;
      var v = tronco({ x: 0, y: d, z: 0 }, tX, tY, tZ);
      return { x: sway + v.x, y: bob + espina + v.y, z: v.z };
    }

    function pierna(lado) {
      var cad = n(p[lado === 'L' ? 'cadL' : 'cadR']);
      var cadz = n(p[lado === 'L' ? 'cadLz' : 'cadRz']);
      var rod = n(p[lado === 'L' ? 'rodL' : 'rodR']);
      var tob = n(p[lado === 'L' ? 'tobL' : 'tobR']);
      var hipX = (lado === 'L' ? -1 : 1) * n(j.cadera_x, 2.31);
      var L1 = cadera - j.rodilla, L2 = j.rodilla - j.tobillo;
      // cadL: rotation.set(cad, 0, cadz) -> Rx(cad)·Rz(cadz)
      var hip = { x: sway + hipX, y: bob + cadera, z: 0 };
      var rodilla = mas(hip, rx(rz({ x: 0, y: -L1, z: 0 }, cadz), cad));
      var tobillo = mas(rodilla, rx(rz(rx({ x: 0, y: -L2, z: 0 }, rod), cadz), cad));
      // el pie cuelga del tobillo y suma su angulo; su planta esta 1,05 bajo el
      // tobillo y va de talon (-2) a puntera (+3), medido en el GLB
      var aPie = rod + tob;
      var suela = function (dz) {
        var v = { x: 0, y: -j.tobillo, z: dz };
        return mas(tobillo, rx(rz(rx(v, aPie), cadz), cad));
      };
      var talon = suela(PIE.talon), punta = suela(PIE.puntera);
      var baja = Math.min(talon.y, punta.y);
      return {
        cadera: hip, rodilla: rodilla, tobillo: tobillo,
        talon: talon, puntera: punta,
        baja: baja, apoyo_z: (talon.y <= punta.y) ? talon.z : punta.z,
        angulo: aPie
      };
    }

    function brazo(lado) {
      var hx = n(p[lado === 'L' ? 'homLx' : 'homRx']);
      var hz = n(p[lado === 'L' ? 'homLz' : 'homRz']);
      var cd = n(p[lado === 'L' ? 'codL' : 'codR']);
      var hombro = eje(j.hombro);
      hombro.x = sway + (lado === 'L' ? -1 : 1) * n(j.hombro_x, 2.832);
      var L1 = j.hombro - j.codo, L2 = j.codo - j.muneca;
      // hombro: rotation.set(hx, 0, hz); codo: rotation.x = cd
      var alTronco = function (v) { return tronco(rx(rz(v, hz), hx), tX, tY, tZ); };
      var codo = mas(hombro, alTronco({ x: 0, y: -L1, z: 0 }));
      var muneca = mas(codo, alTronco(rx({ x: 0, y: -L2, z: 0 }, cd)));
      return { hombro: hombro, codo: codo, muneca: muneca, homZ: hz };
    }

    var L = pierna('L'), R = pierna('R'), bL = brazo('L'), bR = brazo('R');
    return {
      caderaL: L.cadera, caderaR: R.cadera,
      rodillaL: L.rodilla, rodillaR: R.rodilla,
      tobilloL: L.tobillo, tobilloR: R.tobillo,
      pieL: L, pieR: R,
      cintura: eje(j.cintura), pecho: eje(j.pecho), cuello: eje(j.cuello),
      hombroL: bL.hombro, hombroR: bR.hombro,
      codoL: bL.codo, codoR: bR.codo,
      munecaL: bL.muneca, munecaR: bR.muneca,
      sway: sway, bob: bob, torsoX: tX, canales: p
    };
  }

  // ----------------------------------------------------------------- medidas
  function problema(tipo, gravedad, valor, umbral, texto) {
    return { tipo: tipo, gravedad: gravedad, valor: red(valor, 3), umbral: umbral, texto: texto };
  }

  /**
   * Ventanas de deslizamiento INTENCIONADO del clip, por pie: {L: [[t0,t1]], R: [...]}.
   * Un moonwalk desliza a proposito: el pie de apoyo va plano y se arrastra.
   * Eso no es patinaje, pero TAMPOCO se puede declarar y olvidarse: el
   * validador sigue midiendo la velocidad y la reporta aparte, y fuera de las
   * ventanas el patinaje cuenta igual que siempre.
   * Forma aceptada: [[t0,t1],...] (los dos pies) o {izq:[...], der:[...]}.
   */
  var NOMBRE_PIE = { izq: 'L', izquierda: 'L', l: 'L', L: 'L', der: 'R', derecha: 'R', r: 'R', R: 'R' };
  function ventanasDe(clip) {
    var v = { L: [], R: [] };
    if (!clip || !clip.deslizamiento) return v;
    var d = clip.deslizamiento;
    if (Array.isArray(d)) { v.L = d.slice(); v.R = d.slice(); return v; }
    if (typeof d !== 'object') return v;
    for (var k in d) {
      if (!Object.prototype.hasOwnProperty.call(d, k)) continue;
      var pie = NOMBRE_PIE[k];
      if (pie && Array.isArray(d[k])) v[pie] = d[k].slice();
    }
    return v;
  }
  function enVentana(ventanas, t) {
    for (var i = 0; i < ventanas.length; i++) {
      var w = ventanas[i];
      if (Array.isArray(w) && t >= w[0] && t <= w[1]) return true;
    }
    return false;
  }

  /** Salto de derivada de cada canal en el empalme del bucle. */
  function tironBucle(clip) {
    var dur = clip.duracion, h = Math.min(dur / 50, 0.02);
    var peor = { canal: null, delta: 0, vIni: 0, vFin: 0 };
    for (var canal in clip.canales) {
      if (!Object.prototype.hasOwnProperty.call(clip.canales, canal)) continue;
      var uno = { nombre: 'x', fps: clip.fps, duracion: dur, bucle: false, canales: {} };
      uno.canales[canal] = clip.canales[canal];
      var vIni = (Clip.muestrear(uno, h)[canal] - Clip.muestrear(uno, 0)[canal]) / h;
      var vFin = (Clip.muestrear(uno, dur)[canal] - Clip.muestrear(uno, dur - h)[canal]) / h;
      var d = Math.abs(vFin - vIni);
      if (!isFinite(d)) d = Infinity;
      if (d > peor.delta) peor = { canal: canal, delta: d, vIni: vIni, vFin: vFin };
    }
    return peor;
  }

  /**
   * analizar(clip, opts) -> { ok, problemas:[...], medidas:{...} }
   * opts: { J, base, alto, altoCm, umbralApoyo }
   */
  function analizar(clip, opts) {
    opts = opts || {};
    var problemas = [], medidas = {};
    var J = juntar(J_DEF, opts.J || {});
    var base = opts.base || BASE;
    var alto = n(opts.alto, ALTO_DEF);
    var escala = n(opts.altoCm, ALTO_CM_DEF) / alto;          // cm por unidad
    var umbralApoyo = n(opts.umbralApoyo, UMBRAL_APOYO) * alto;

    // 0. estructura: lo que ya sabe el validador de clips
    var deClip = (Clip && Clip.validar) ? Clip.validar(clip) : ['valida.js: falta clip.js'];
    for (var i0 = 0; i0 < deClip.length; i0++) {
      problemas.push(problema('estructura', 'grave', 0, 0, deClip[i0]));
    }
    if (!clip || !clip.canales || !isFinite(clip.duracion) || clip.duracion <= 0) {
      medidas.error = 'clip sin duracion o sin canales: no se puede medir el movimiento';
      return { ok: false, problemas: problemas, medidas: medidas, escala_cm_unidad: red(escala, 3) };
    }
    for (var canal in clip.canales) {
      if (!Object.prototype.hasOwnProperty.call(clip.canales, canal)) continue;
      if (CANALES.indexOf(canal) < 0) {
        problemas.push(problema('estructura', 'aviso', 0, 0,
          'canal ' + canal + ': no existe en la pose, no mueve nada'));
      }
    }

    // 1. muestreo del clip
    var dur = clip.duracion, fps = n(clip.fps, 30) || 30;
    var pasos = Math.max(24, Math.round(dur * Math.max(60, fps * 2)));
    var dt = dur / pasos;
    var bucle = clip.bucle === true;
    var nPuntos = bucle ? pasos : pasos + 1;       // el bucle no repite el extremo
    var P = [], k;
    for (k = 0; k < nPuntos; k++) {
      var t = k * dt;
      if (bucle) t = Math.min(t, dur - 1e-12);
      var q = postura(clip, t, J, base);
      P.push({ t: (k === nPuntos - 1 && !bucle) ? dur : t, q: q });
    }

    // 2. apoyo y patinaje, pie a pie. El deslizamiento DENTRO de las ventanas
    //    declaradas por el clip (moonwalk) se mide, pero aparte: no es defecto.
    //    Fuera de ellas, cada cm/s cuenta como siempre.
    var ventanas = ventanasDe(clip);
    var pies = { L: [], R: [] }, contacto = [];
    for (k = 0; k < P.length; k++) {
      var qk = P[k].q;
      var cL = qk.pieL.baja < umbralApoyo, cR = qk.pieR.baja < umbralApoyo;
      pies.L.push(cL); pies.R.push(cR); contacto.push(cL || cR);
    }
    var porPie = {};
    ['L', 'R'].forEach(function (lado) {
      var arr = P.map(function (f) { return f.q['pie' + lado]; });
      var maxV = 0, maxT = 0, total = 0, nApoyo = 0, maxPar = null;
      var maxI = 0, maxIT = 0, totalI = 0, nInt = 0;
      for (var i = 1; i < arr.length; i++) {
        if (!(pies[lado][i] && pies[lado][i - 1])) continue;
        var dx = arr[i].tobillo.x - arr[i - 1].tobillo.x;
        var dz = arr[i].tobillo.z - arr[i - 1].tobillo.z;
        var d = Math.sqrt(dx * dx + dz * dz);
        var v = d / dt;
        nApoyo++;
        var tm = 0.5 * (P[i].t + P[i - 1].t);
        if (enVentana(ventanas[lado], tm)) {      // intencionado: se reporta aparte
          totalI += d; nInt++;
          if (v > maxI) { maxI = v; maxIT = P[i].t; }
          continue;
        }
        total += d;
        if (v > maxV) { maxV = v; maxT = P[i].t; maxPar = [arr[i - 1], arr[i]]; }
      }
      porPie[lado] = {
        apoyoS: red(nApoyo * dt, 3),
        max_cm_s: red(maxV * escala, 2),
        total_cm: red(total * escala, 2),
        t_max: red(maxT, 3),
        dx_par: maxPar ? red((maxPar[1].tobillo.x - maxPar[0].tobillo.x) * escala, 3) : 0,
        dz_par: maxPar ? red((maxPar[1].tobillo.z - maxPar[0].tobillo.z) * escala, 3) : 0,
        intencionado_cm_s: red(maxI * escala, 2),
        intencionado_cm: red(totalI * escala, 2),
        t_intencionado: red(maxIT, 3),
        apoyoS_intencionado: red(nInt * dt, 3)
      };
    });
    var maxPatinaje = Math.max(porPie.L.max_cm_s, porPie.R.max_cm_s);
    var totalPatinaje = porPie.L.total_cm + porPie.R.total_cm;
    medidas.patinaje = {
      max_cm_s: red(maxPatinaje, 2),
      pie: porPie.L.max_cm_s >= porPie.R.max_cm_s ? 'L' : 'R',
      total_cm: red(totalPatinaje, 2),
      porPie: porPie
    };
    var maxInt = Math.max(porPie.L.intencionado_cm_s, porPie.R.intencionado_cm_s);
    var totalInt = porPie.L.intencionado_cm + porPie.R.intencionado_cm;
    medidas.deslizamiento = {
      max_cm_s: red(maxInt, 2),
      pie: porPie.L.intencionado_cm_s >= porPie.R.intencionado_cm_s ? 'L' : 'R',
      total_cm: red(totalInt, 2),
      porPie: { izq: { max_cm_s: porPie.L.intencionado_cm_s, total_cm: porPie.L.intencionado_cm },
                der: { max_cm_s: porPie.R.intencionado_cm_s, total_cm: porPie.R.intencionado_cm } },
      ventanas: { izq: ventanas.L, der: ventanas.R },
      // fraccion del tiempo en apoyo que el clip declara deslizamiento: si es 1,
      // el clip se esta declarando entero y el validador no ve nada
      fraccion_apoyo: red((porPie.L.apoyoS_intencionado + porPie.R.apoyoS_intencionado) /
                          Math.max(1e-9, porPie.L.apoyoS + porPie.R.apoyoS), 3)
    };
    if (maxPatinaje > PATINA_AVISO) {
      problemas.push(problema('patinaje', maxPatinaje > PATINA_GRAVE ? 'grave' : 'aviso',
        maxPatinaje, PATINA_GRAVE,
        'el pie ' + medidas.patinaje.pie + ' patina a ' + red(maxPatinaje, 1) + ' cm/s' +
        ' (aviso >' + PATINA_AVISO + ', grave >' + PATINA_GRAVE + '); total ' +
        red(totalPatinaje, 1) + ' cm deslizados' +
        (maxInt > 0 ? ' FUERA de las ventanas de deslizamiento declaradas' : '')));
    }

    // 3. penetracion: la Y minima de cualquier pie
    var minY = Infinity, minPie = null, minT = 0;
    for (k = 0; k < P.length; k++) {
      var yL = P[k].q.pieL.baja, yR = P[k].q.pieR.baja;
      if (yL < minY) { minY = yL; minPie = 'L'; minT = P[k].t; }
      if (yR < minY) { minY = yR; minPie = 'R'; minT = P[k].t; }
    }
    medidas.penetracion_cm = red(minY * escala, 2);
    medidas.penetracion = { cm: red(minY * escala, 2), pie: minPie, t: red(minT, 3),
                            y: red(minY, 4) };
    if (minY * escala < -PEN_AVISO) {
      problemas.push(problema('penetracion', (-minY * escala) > PEN_GRAVE ? 'grave' : 'aviso',
        minY * escala, -PEN_AVISO,
        'el pie ' + minPie + ' atraviesa el suelo ' + red(-minY * escala, 2) + ' cm en t=' +
        red(minT, 2) + ' s'));
    }

    // 4. flotacion y apoyo
    var conApoyo = 0, conDos = 0;
    for (k = 0; k < P.length; k++) {
      if (pies.L[k] || pies.R[k]) conApoyo++;
      if (pies.L[k] && pies.R[k]) conDos++;
    }
    var flotacion = 1 - conApoyo / P.length;
    var apoyo = conApoyo / P.length;
    medidas.flotacion = red(flotacion, 4);
    medidas.apoyo = red(apoyo, 4);
    medidas.dos_pies = red(conDos / P.length, 4);
    medidas.apoyo_s = red(apoyo * dur, 3);
    if (flotacion > FLOTA_AVISO) {
      problemas.push(problema('flotacion', flotacion > FLOTA_GRAVE ? 'grave' : 'aviso',
        flotacion, FLOTA_AVISO,
        (flotacion >= 0.999 ? 'el personaje flota: ' : 'sin ningun pie en el suelo el ') +
        red(flotacion * 100, 1) + ' % del clip'));
    }
    if (apoyo < APOYA_AVISO) {
      problemas.push(problema('apoyo', 'aviso', apoyo, APOYA_AVISO,
        'solo el ' + red(apoyo * 100, 1) + ' % del clip tiene un pie en el suelo'));
    }

    // 5. centro de masa fuera de la base de apoyo
    var peorFuera = 0, peorT = 0, peorFirma = null;
    for (k = 0; k < P.length; k++) {
      var f = P[k].q;
      if (!(pies.L[k] || pies.R[k])) continue;
      var baseMin = Infinity, baseMax = -Infinity;
      if (pies.L[k]) {
        baseMin = Math.min(baseMin, f.pieL.talon.z, f.pieL.puntera.z);
        baseMax = Math.max(baseMax, f.pieL.talon.z, f.pieL.puntera.z);
      }
      if (pies.R[k]) {
        baseMin = Math.min(baseMin, f.pieR.talon.z, f.pieR.puntera.z);
        baseMax = Math.max(baseMax, f.pieR.talon.z, f.pieR.puntera.z);
      }
      var comZ = 0.5 * ((f.caderaL.z + f.caderaR.z) / 2 + (f.hombroL.z + f.hombroR.z) / 2);
      var fuera = Math.max(0, comZ - baseMax, baseMin - comZ);
      if (fuera > peorFuera) {
        peorFuera = fuera; peorT = P[k].t;
        peorFirma = { com_z_cm: red(comZ * escala, 2), base_cm: [red(baseMin * escala, 2), red(baseMax * escala, 2)] };
      }
    }
    medidas.centro_masa = {
      fuera_cm: red(peorFuera * escala, 2),
      t: red(peorT, 3),
      detalle: peorFirma
    };
    if (peorFuera * escala > COM_AVISO) {
      problemas.push(problema('centro', (peorFuera * escala) > COM_GRAVE ? 'grave' : 'aviso',
        peorFuera * escala, COM_AVISO,
        'el centro de masa sale ' + red(peorFuera * escala, 1) + ' cm de la base de apoyo en t=' +
        red(peorT, 2) + ' s'));
    }

    // 6. cierre de bucle: valores (validar) + derivada en el empalme
    var tir = bucle ? tironBucle(clip) : null;
    medidas.bucle = {
      bucle: bucle,
      problemasValores: deClip.filter(function (t) { return t.indexOf('bucle') === 0; }).length,
      tiron: tir ? { canal: tir.canal, delta: red(tir.delta, 4),
                     v_ini: red(tir.vIni, 3), v_fin: red(tir.vFin, 3) } : null
    };
    if (tir && tir.delta > TIRON_AVISO) {
      problemas.push(problema('bucle', tir.delta > TIRON_GRAVE ? 'grave' : 'aviso',
        tir.delta, TIRON_AVISO,
        'el bucle pega un tiron en ' + tir.canal + ': la derivada salta ' + red(tir.delta, 2) +
        ' u/s (acaba a ' + red(tir.vFin, 2) + ', arranca a ' + red(tir.vIni, 2) + ')'));
    }

    medidas.escala_cm_unidad = red(escala, 3);
    medidas.alto = alto;
    medidas.muestras = P.length;
    medidas.dt = red(dt, 5);
    medidas.umbral_apoyo_cm = red(umbralApoyo * escala, 2);
    medidas.duracion = dur;

    return { ok: problemas.length === 0, problemas: problemas, medidas: medidas };
  }

  /** Informe de una linea, para la consola o el pie de un panel. */
  function resumen(informe) {
    var m = informe.medidas;
    if (m.error) return 'sin medidas: ' + m.error;
    return (informe.ok ? 'OK' : 'NO') +
      ' · patina ' + m.patinaje.max_cm_s + ' cm/s (total ' + m.patinaje.total_cm + ')' +
      (m.deslizamiento && m.deslizamiento.max_cm_s > 0
        ? ' · desliza a proposito ' + m.deslizamiento.max_cm_s + ' cm/s (total ' +
          m.deslizamiento.total_cm + ')' : '') +
      ' · suelo ' + m.penetracion_cm + ' cm' +
      ' · apoyo ' + Math.round(m.apoyo * 100) + ' %' +
      ' · flota ' + Math.round(m.flotacion * 100) + ' %' +
      ' · com fuera ' + m.centro_masa.fuera_cm + ' cm';
  }

  return {
    version: 1,
    PIE: PIE,
    J: J_DEF,
    BASE: BASE,
    umbrales: {
      apoyo: UMBRAL_APOYO, patinaje_aviso: PATINA_AVISO, patinaje_grave: PATINA_GRAVE,
      penetracion_aviso: PEN_AVISO, penetracion_grave: PEN_GRAVE,
      flotacion_aviso: FLOTA_AVISO, apoyo_min: APOYA_AVISO,
      centro_aviso: COM_AVISO, centro_grave: COM_GRAVE, tiron_aviso: TIRON_AVISO
    },
    postura: postura,
    analizar: analizar,
    ventanasDe: ventanasDe,
    resumen: resumen
  };
});
