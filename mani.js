/* Maniquí de posado del banco de pruebas.
   Un esqueleto esquemático en su propio lienzo: se agarra un nudo, se mueve, y
   el personaje seleccionado sigue. Se dibuja con la TABLA DE ARTICULACIONES del
   personaje, así que está bien puesto por construcción: no hay que adivinar
   pivotes desde la malla. Escribe los canales de POSE_BASE, no cuaterniones:
   lo que se toca sale como la pose que entiende el juego. */

(function () {
  'use strict';

  const HUESOS = {
    tronco: { color: '#7fc79a', nombre: 'tronco' },
    clavicula: { color: '#8fb8e0', nombre: 'clavícula' },
    brazo: { color: '#e2b95f', nombre: 'brazo' },
    pierna: { color: '#b99ccc', nombre: 'pierna' },
    cabeza: { color: '#e6e9ef', nombre: 'cabeza' },
    pelvis: { color: '#79cbb0', nombre: 'pelvis' },
  };

  let J = null;            // tabla de articulaciones del personaje en curso
  let m = null;            // marioneta seleccionada
  let pose = {};           // canales
  // zoomF es la razón que deja al personaje en el 80% del lienzo, sea el panel
  // grande o pequeño: f = H*1,25 y alto*f/d = 0,8*H => d = alto*1,5625
  let yaw = -0.55, pitch = 0.22, zoomF = 1.5625;
  let activo = null, arrastre = null, hover = null;
  let lista = [];
  const cv = () => document.getElementById('mani-canvas');

  const NEUTRA = { cadL: 0, cadR: 0, rodL: 0, rodR: 0, tobL: 0, tobR: 0,
    homLx: 0, homLz: -0.30, homRx: 0, homRz: 0.16, codL: -0.42, codR: -0.90,
    torsoX: 0, torsoY: 0, torsoZ: 0, bob: 0, sway: 0 };

  const RX = (v, a) => [v[0], v[1] * Math.cos(a) - v[2] * Math.sin(a), v[1] * Math.sin(a) + v[2] * Math.cos(a)];
  const RY = (v, a) => [v[0] * Math.cos(a) + v[2] * Math.sin(a), v[1], -v[0] * Math.sin(a) + v[2] * Math.cos(a)];
  const RZ = (v, a) => [v[0] * Math.cos(a) - v[1] * Math.sin(a), v[0] * Math.sin(a) + v[1] * Math.cos(a), v[2]];
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];

  /* Cinemática directa: la misma que aplicar(), pero calculable.
     Cada tramo es (0,-1,0) girado por la suma de ángulos de su cadena.
     Milímetros, suelo en y=0, z hacia el frente. */
  function esqueleto() {
    const p = pose, n = {};
    const cadera = J.z.cadera, cintura = J.z.cintura, hombro = J.z.hombro,
          cuello = J.z.cuello, codo = J.z.codo, muneca = J.z.muneca,
          rodilla = J.z.rodilla, tobillo = J.z.tobillo;
    // El tronco gira en la ESPINA (junta lumbar, 0,3 sobre la cadera), no en el
    // punto estrecho de la cintura: es el eje real del cuerpo y el que usa el
    // rig. Fallback para joints viejos sin la clave.
    const espina = J.z.espina != null ? J.z.espina : cadera + 0.30;

    const gT = v => RZ(RX(v, p.torsoX || 0), p.torsoZ || 0);
    // La cintura es el nudo que hace de pivote: centro de la barra de las
    // caderas, a la altura del eje. De ahí sube el tronco.
    const cint = [0, espina, 0];
    n.cintura = cint;
    n.cuello = add(cint, mul(gT([0, 1, 0]), cuello - espina));
    // El cráneo cuelga del cuello y se INCLINA con cuelloX: es el nudo que
    // orienta la cara (antes la cabeza era un punto fijo y no se podía tocar).
    n.cabeza = add(n.cuello, mul(gT(RX([0, 1, 0], p.cuelloX || 0)), 2.8));

    for (const lado of ['L', 'R']) {
      const sg = (lado === 'L' ? -1 : 1);
      const homb = add(cint, gT([sg * J.hombro_x, hombro - espina, 0]));
      n['hombro' + lado] = homb;

      // brazo: el hombro gira en X y en Z; el codo solo en X
      const aH = (p['hom' + lado + 'x'] || 0), zH = (p['hom' + lado + 'z'] || 0);
      let dB = gT(RZ(RX([0, -1, 0], aH), zH));
      const codoP = add(homb, mul(dB, hombro - codo));
      n['codo' + lado] = codoP;
      const dB2 = gT(RZ(RX([0, -1, 0], aH + (p['cod' + lado] || 0)), zH));
      n['muneca' + lado] = add(codoP, mul(dB2, codo - muneca));

      // mano: el PUÑO gira respecto del antebrazo. Derecha = munR (la muñeca que
      // orienta la hoja); izquierda = giroL (giro) y giroLz (ladeo), que en el
      // rig mueven escudoG. Antes muñeca y mano eran el mismo nudo.
      const aM = aH + (p['cod' + lado] || 0) + (lado === 'R' ? (p.munR || 0) : (p.giroL || 0));
      const zM = zH + (lado === 'R' ? 0 : (p.giroLz || 0));
      n['mano' + lado] = add(n['muneca' + lado], mul(gT(RZ(RX([0, -1, 0], aM), zM)), 1.5));

      // pierna: cadera -> rodilla -> tobillo -> puntera
      const zP = p['cad' + lado + 'z'] || 0;      // apertura lateral del muslo
      const dirP = a => RZ(RX([0, -1, 0], a), zP);
      const hip = [sg * J.cadera_x, cadera, 0];
      n['cadera' + lado] = hip;
      const aP = p['cad' + lado] || 0;
      const rodP = add(hip, mul(dirP(aP), cadera - rodilla));
      n['rodilla' + lado] = rodP;
      const aR = aP + (p['rod' + lado] || 0);
      const tobP = add(rodP, mul(dirP(aR), rodilla - tobillo));
      n['tobillo' + lado] = tobP;
      // El pie es un vector RÍGIDO (0,−1,4 / 1,3) girado por el tobillo: así el
      // arrastre se puede invertir (antes la punta mezclaba un 1,3 fijo con el
      // seno del ángulo y la puntera no giraba como un hueso).
      const aT = aR + (p['tob' + lado] || 0);
      n['pie' + lado] = add(tobP, RZ(RX([0, -1.4, 1.3], aT), zP));
    }
    return n;
  }

  const SEGMENTOS = [
    // pelvis: la barra que une las dos caderas (cada extremo es a la vez nudo
    // de arrastre y pivote de su muslo). SIN las dos diagonales a la cintura:
    // hacían un triángulo con el vértice en el pivote viejo y se leían como un
    // hueso que no existe. El tronco sube desde el nudo de la cintura, en el
    // centro de la barra y a la altura del eje.
    ['caderaL', 'caderaR', 'pelvis'],
    ['cintura', 'cuello', 'tronco'],
    ['cuello', 'cabeza', 'cabeza'],
    ['cuello', 'hombroL', 'clavicula'], ['cuello', 'hombroR', 'clavicula'],
    ['hombroL', 'codoL', 'brazo'], ['codoL', 'munecaL', 'brazo'], ['munecaL', 'manoL', 'brazo'],
    ['hombroR', 'codoR', 'brazo'], ['codoR', 'munecaR', 'brazo'], ['munecaR', 'manoR', 'brazo'],
    ['caderaL', 'rodillaL', 'pierna'], ['rodillaL', 'tobilloL', 'pierna'],
    ['tobilloL', 'pieL', 'pierna'],
    ['caderaR', 'rodillaR', 'pierna'], ['rodillaR', 'tobilloR', 'pierna'],
    ['tobilloR', 'pieR', 'pierna'],
  ];

  // nudo agarrable -> canales que lo mueven y de qué hueso es el eje.
  //   canales: 1 canal = bisagra (grados en el plano del hueso); 2 canales =
  //            giro + ladeo (como homLx/homLz en el codo).
  //   seg:     [pivote, punta] — se resuelve el ángulo del hueso con esa punta.
  //   padre:   canales que ya giran ese hueso (se restan para no contar dos veces).
  //   base:    ángulo de reposo del hueso en el plano (y,z). π = cuelga; 0 = sube.
  //   r:       radio de agarre en px (menor en nudos pegados a otro).
  const BASE_ABAJO = Math.PI;                 // hueso que cuelga: (0,−1,0)
  const BASE_PIE = Math.atan2(1.3, -1.4);     // la puntera apunta al frente

  const AGARRES = {
    rodillaL: { canales: ['cadL', 'cadLz'], seg: ['caderaL', 'rodillaL'], padre: null },
    rodillaR: { canales: ['cadR', 'cadRz'], seg: ['caderaR', 'rodillaR'], padre: null },
    tobilloL: { canales: ['rodL'], seg: ['rodillaL', 'tobilloL'], padre: ['cadL'] },
    tobilloR: { canales: ['rodR'], seg: ['rodillaR', 'tobilloR'], padre: ['cadR'] },
    // punta del pie: dobla el TOBILLO (tobL/tobR), distinta del nudo del tobillo
    pieL: { canales: ['tobL'], seg: ['tobilloL', 'pieL'], padre: ['cadL', 'rodL'], base: BASE_PIE, r: 16, lim: [[-1.2, 1.2]] },
    pieR: { canales: ['tobR'], seg: ['tobilloR', 'pieR'], padre: ['cadR', 'rodR'], base: BASE_PIE, r: 16, lim: [[-1.2, 1.2]] },
    codoL: { canales: ['homLx', 'homLz'], seg: ['hombroL', 'codoL'], padre: null },
    codoR: { canales: ['homRx', 'homRz'], seg: ['hombroR', 'codoR'], padre: null },
    // MUÑECA: el antebrazo se dobla por el codo (codL/codR)
    munecaL: { canales: ['codL'], seg: ['codoL', 'munecaL'], padre: ['homLx'], r: 20 },
    munecaR: { canales: ['codR'], seg: ['codoR', 'munecaR'], padre: ['homRx'], r: 20 },
    // MANO: el puño gira sobre la muñeca (giroL/giroLz izq., munR der.)
    manoL: { canales: ['giroL', 'giroLz'], seg: ['munecaL', 'manoL'], padre: ['homLx', 'codL'], r: 15, lim: [[-1.6, 1.6], [-1.2, 1.2]] },
    manoR: { canales: ['munR'], seg: ['munecaR', 'manoR'], padre: ['homRx', 'codR'], r: 15, lim: [[-1.6, 1.6]] },
    // Cabeza: inclina el cráneo sobre el cuello (cuelloX). El cuello sube, por eso
    // base 0 y no π: antes el nudo del cuello usaba la fórmula del hueso que
    // cuelga y arrastrarlo volcaba el tronco hacia abajo.
    cabeza: { canales: ['cuelloX'], seg: ['cuello', 'cabeza'], padre: null, base: 0, r: 22, lim: [[-0.9, 0.9]] },
    // el tronco no tiene articulación intermedia: gira en la cintura, y se
    // agarra por su extremo (el cuello). 'pecho' no era un punto de giro.
    cuello: { canales: ['torsoX', 'torsoZ'], seg: ['cintura', 'cuello'], padre: null, base: 0 },
    cintura: { canales: ['torsoX', 'torsoZ'], seg: ['cintura', 'cuello'], padre: null, soloLectura: true },
  };

  // nombres cortos para las etiquetas del lienzo
  const ET = { rodillaL: 'rod L', rodillaR: 'rod R', tobilloL: 'tob L', tobilloR: 'tob R',
    pieL: 'pie L', pieR: 'pie R', codoL: 'codo L', codoR: 'codo R',
    munecaL: 'muñ L', munecaR: 'muñ R', manoL: 'mano L', manoR: 'mano R',
    cabeza: 'cabeza', cuello: 'cuello' };

  // ---- proyección ---------------------------------------------------------
  function camara() {
    // el encuadre se calcula del ALTO del personaje: el goblin mide 22 y el
    // héroe 25, y con una distancia fija uno salía cortado y el otro diminuto
    const alto = (J ? J.z.cuello : 21.9) + 3.6;
    const obj = [0, alto * 0.50, 0];
    const dir = [Math.cos(pitch) * Math.cos(yaw), Math.sin(pitch), Math.cos(pitch) * Math.sin(yaw)];
    const ojo = add(obj, mul(dir, alto * zoomF));
    const fwd = mul(dir, -1);
    const c0 = [fwd[1] * 0 - fwd[2] * 1, fwd[2] * 0 - fwd[0] * 0, fwd[0] * 1 - fwd[1] * 0];
    const l0 = Math.hypot(c0[0], c0[1], c0[2]) || 1;
    const der = [c0[0] / l0, c0[1] / l0, c0[2] / l0];
    const arr = [der[1] * fwd[2] - der[2] * fwd[1], der[2] * fwd[0] - der[0] * fwd[2], der[0] * fwd[1] - der[1] * fwd[0]];
    return { ojo, fwd, der, arr };
  }

  function proy(p, cam, W, H) {
    const v = [p[0] - cam.ojo[0], p[1] - cam.ojo[1], p[2] - cam.ojo[2]];
    const d = v[0] * cam.fwd[0] + v[1] * cam.fwd[1] + v[2] * cam.fwd[2];
    if (d < 2) return null;
    const f = H * 1.25;
    return { x: W / 2 + (v[0] * cam.der[0] + v[1] * cam.der[1] + v[2] * cam.der[2]) * f / d,
             y: H / 2 - (v[0] * cam.arr[0] + v[1] * cam.arr[1] + v[2] * cam.arr[2]) * f / d, d };
  }

  // ---- dibujo -------------------------------------------------------------
  function dibujar() {
    const c = cv(); if (!c || !J) return;
    const ctx = c.getContext('2d');
    const W = c.clientWidth, H = c.clientHeight;
    const dpr = window.devicePixelRatio || 1;
    const wa = Math.round(W * dpr), ha = Math.round(H * dpr);
    if (c.width !== wa || c.height !== ha) { c.width = wa; c.height = ha; }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    const cam = camara(), n = esqueleto(), P = {};
    for (const k in n) P[k] = proy(n[k], cam, W, H);

    ctx.strokeStyle = 'rgba(124,138,165,.18)'; ctx.lineWidth = 1;
    for (let i = -3; i <= 3; i++) {
      const a = proy([i * 3.4, 0, -7], cam, W, H), b = proy([i * 3.4, 0, 7], cam, W, H);
      if (a && b) { ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
    }

    const segs = [];
    for (const [a, b, cad] of SEGMENTOS) {
      if (!P[a] || !P[b]) continue;
      segs.push({ a: P[a], b: P[b], cad, d: (P[a].d + P[b].d) / 2 });
    }
    segs.sort((x, y) => y.d - x.d);
    ctx.lineCap = 'round';
    for (const s of segs) {
      const w = Math.max(2.2, (s.cad === 'tronco' ? 200 : s.cad === 'clavicula' ? 130 : 150) / s.d);
      ctx.strokeStyle = HUESOS[s.cad].color;
      ctx.lineWidth = s.cad === 'tronco' ? w * 1.3 : w;
      ctx.globalAlpha = .92;
      ctx.beginPath(); ctx.moveTo(s.a.x, s.a.y); ctx.lineTo(s.b.x, s.b.y); ctx.stroke();
    }
    ctx.globalAlpha = 1;

    for (const k of Object.keys(AGARRES)) {
      const p = P[k]; if (!p) continue;
      const cfgN = AGARRES[k];
      if (cfgN.soloLectura) {
        // la cintura es el PIVOTE del tronco, no un agarre: se marca hueca
        ctx.strokeStyle = 'rgba(226,185,95,.9)'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(p.x, p.y, 5.5, 0, 7); ctx.stroke();
        ctx.fillStyle = 'rgba(226,185,95,.9)';
        ctx.font = '12px ui-monospace, Menlo, monospace';
        // la etiqueta del pivote se salía por la derecha del lienzo (se leía
        // 'cintura · pi'): si no cabe a la derecha, va a la izquierda del nudo
        const tp = 'cintura · pivote', wp = ctx.measureText(tp).width;
        let xp = p.x + 10;
        if (xp + wp > W - 6) xp = Math.max(4, p.x - 10 - wp);
        ctx.fillText(tp, xp, p.y + 4);
        continue;
      }
      const esA = k === activo, esH = k === hover;
      // nudos pegados a otro (mano/cuello del pie) se dibujan algo menores
      const rb = cfgN.r && cfgN.r < 20 ? 4.4 : 5.6;
      ctx.fillStyle = esA ? '#ffffff' : esH ? '#f0d089' : '#dfe6f3';
      ctx.strokeStyle = '#4a5770'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(p.x, p.y, esA ? rb + 1.4 : rb, 0, 7); ctx.fill(); ctx.stroke();
      if (esA || esH) { ctx.strokeStyle = 'rgba(240,208,137,.55)'; ctx.beginPath(); ctx.arc(p.x, p.y, 12, 0, 7); ctx.stroke(); }
    }

    // etiqueta tenue de cada asa: sin ella, tres nudos en el brazo se leen igual.
    // Si dos etiquetas se pisan (muñeca/mano), se deja la primera: texto encima
    // de texto no se lee y es peor que no ponerlo. 12,5 px: por debajo de eso el
    // usuario no lee el nombre del hueso en un panel normal.
    ctx.font = '12.5px ui-monospace, Menlo, monospace';
    ctx.fillStyle = 'rgba(186,197,216,.8)';
    const cajas = [], puestas = [];
    // la leyenda del pivote se dibuja antes: su caja ya ocupa sitio, o las
    // etiquetas de codo/mano se le montan encima (se veía 'codo L' encima)
    for (const k of Object.keys(AGARRES)) {
      if (!AGARRES[k].soloLectura || !P[k]) continue;
      const wp0 = ctx.measureText('cintura · pivote').width;
      let xp0 = P[k].x + 10;
      if (xp0 + wp0 > W - 6) xp0 = Math.max(4, P[k].x - 10 - wp0);
      cajas.push({ x: xp0, y: P[k].y - 9, w: wp0, h: 18 });
    }
    for (const k of Object.keys(AGARRES)) {
      const p = P[k]; if (!p || AGARRES[k].soloLectura || k === activo) continue;
      if (p.y > H - 58) continue;   // no pisar la leyenda del pie del lienzo
      // nudos a menos de 16 px (muñeca/mano, tobillo/punta) comparten sitio: se
      // etiqueta uno; el otro se lee al tocarlo
      if (puestas.some(q => Math.hypot(q.x - p.x, q.y - p.y) < 16)) continue;
      const t = ET[k] || k, w = ctx.measureText(t).width;
      const caja = { x: p.x + 8, y: p.y - 9, w, h: 18 };
      if (cajas.some(o => caja.x < o.x + o.w + 6 && o.x < caja.x + caja.w + 6 &&
                          caja.y < o.y + o.h && o.y < caja.y + caja.h)) continue;
      cajas.push(caja); puestas.push(p);
      ctx.fillText(t, caja.x, p.y + 4);
    }

    ctx.font = '12.5px ui-monospace, Menlo, monospace';
    // leyenda en filas: en un panel de 350 px las seis cadenas no caben en una
    // sola línea y las dos últimas (cabeza, pelvis) se salían del lienzo
    let x = 10, ly = H - 19;
    for (const k in HUESOS) {
      const wEt = ctx.measureText(HUESOS[k].nombre).width;
      if (x + 16 + wEt > W - 8 && x > 10) { x = 10; ly -= 16; }
      ctx.fillStyle = HUESOS[k].color; ctx.fillRect(x, ly, 12, 3);
      ctx.fillStyle = 'rgba(196,206,222,.95)'; ctx.fillText(HUESOS[k].nombre, x + 16, ly + 5);
      x += 16 + wEt + 13;
    }
    if (activo && P[activo]) {
      ctx.fillStyle = '#f0d089';
      const wa = ctx.measureText(activo).width;
      ctx.fillText(activo, Math.max(4, Math.min(W - wa - 6, P[activo].x + 12)), Math.max(15, P[activo].y - 12));
    }
  }

  // ---- arrastre -----------------------------------------------------------
  function puntoDeRaton(pt) {
    const c = cv(), cam = camara();
    const W = c.clientWidth, H = c.clientHeight, f = H * 1.25;
    const v = add(add(mul(cam.fwd, f), mul(cam.der, pt.x - W / 2)), mul(cam.arr, -(pt.y - H / 2)));
    const l = Math.hypot(v[0], v[1], v[2]);
    return mul(v, 1 / l);
  }

  const sumaCanales = ks => (ks || []).reduce((s, k) => s + (pose[k] || 0), 0);

  function resolver(k, pt) {
    const cfg = AGARRES[k], n = esqueleto(), cam = camara();
    const d = puntoDeRaton(pt), piv = n[cfg.seg[0]];
    const den = d[0] * cam.fwd[0] + d[1] * cam.fwd[1] + d[2] * cam.fwd[2];
    if (Math.abs(den) < 1e-6) return;
    const t = ((piv[0] - cam.ojo[0]) * cam.fwd[0] + (piv[1] - cam.ojo[1]) * cam.fwd[1] + (piv[2] - cam.ojo[2]) * cam.fwd[2]) / den;
    const objetivo = add(cam.ojo, mul(d, t));
    const nuevo = [objetivo[0] - piv[0], objetivo[1] - piv[1], objetivo[2] - piv[2]];
    const ln = Math.hypot(nuevo[0], nuevo[1], nuevo[2]);
    if (ln < 0.05) return;
    const u = mul(nuevo, 1 / ln);

    // Ángulo del hueso en el plano (y,z), medido desde su reposo: atan2(z,y) y
    // se le resta la base del hueso (π si cuelga, 0 si sube, BASE_PIE la puntera).
    const x = Math.atan2(u[2], u[1]) - (cfg.base !== undefined ? cfg.base : BASE_ABAJO);
    const padre = sumaCanales(cfg.padre);
    // Tope articular por asa: los huesos cortos (pie 1,9 · mano 1,5) giran casi
    // el ángulo entero con 20 px, y el tobillo/puño no pasan de ~±1,2 rad en un
    // cuerpo real. Sin tope el nudo se iba a 4 rad y no había forma de posar.
    const tope = (i, v) => {
      const l = cfg.lim && cfg.lim[i];
      return l ? Math.max(l[0], Math.min(l[1], v)) : v;
    };
    if (cfg.canales.length === 1) {
      pose[cfg.canales[0]] = +tope(0, x - padre).toFixed(3);
    } else {
      const z = Math.atan2(u[0], Math.max(0.08, Math.hypot(u[1], u[2])));
      pose[cfg.canales[0]] = +tope(0, x - padre).toFixed(3);
      pose[cfg.canales[1]] = +tope(1, z).toFixed(3);
    }
  }

  function aplicarAlModelo() {
    if (!m) return;
    m.poserLibre = true;
    m.pose = { ...NEUTRA, ...pose };
    m.aplicar(m.pose);
  }

  function fijarModelo() {
    const a = window.__anim;
    if (!a) return false;
    // __anim.marioneta es el objeto DIBUJADO (getter de gente[0]). Se lee de ahí
    // y no de `gente`, que se confundía con el dato del manifiesto.
    const sel = a.marioneta || (a.gente && a.gente[0]);
    if (!sel) return false;
    if (sel === m) return false;
    m = sel;
    const tabla = (window.__anim.NPC || window.NPC || {})[m.tipo]?.joints;
    J = tabla || { z: { cadera: 13.9, cintura: 16.9, hombro: 21.7, cuello: 21.9,
                        codo: 16.3, muneca: 14.0, rodilla: 7.6, tobillo: 1.05 },
                   hombro_x: 4.13, cadera_x: 3.4 };
    pose = { ...NEUTRA };
    aplicarAlModelo();
    refrescar();
    return true;
  }

  // ---- panel --------------------------------------------------------------
  function panel() {
    if (document.getElementById('mani-panel')) return;
    const d = document.createElement('div');
    d.id = 'mani-panel';
    d.innerHTML = `
      <style>
        #mani-panel { position: fixed; right: 14px; bottom: 14px; width: 356px; height: 608px;
          min-width: 300px; min-height: 320px; resize: both; overflow: hidden;
          display: flex; flex-direction: column; z-index: 60;
          background: rgba(12,16,23,.97); border: 1px solid #3d4a63; border-radius: 12px;
          font: 15px/1.4 ui-monospace, Menlo, monospace; color: #e6e9ef;
          max-width: calc(100vw - 28px); max-height: calc(100vh - 28px);
          box-shadow: 0 14px 40px rgba(0,0,0,.5); }
        #mani-panel h4 { cursor: grab; user-select: none; margin: 0; padding: 10px 13px; font-size: 15px; letter-spacing: .05em;
          text-transform: uppercase; color: #9fb0cc; border-bottom: 1px solid #232e3f;
          display: flex; justify-content: space-between; align-items: center; gap: 8px; }
        #mani-canvas { width: 100%; flex: 1 1 auto; min-height: 150px; display: block; touch-action: none;
          cursor: default; background: radial-gradient(circle at 50% 38%, #16202c, #0b131b 72%); }
        #mani-panel .cuerpo { padding: 10px 12px 12px; flex: 0 0 auto; }
        #mani-panel button { background: #222c3d; color: #e6e9ef; border: 1px solid #3d4a63;
          border-radius: 6px; padding: 6px 10px; font: inherit; font-size: 15px; cursor: pointer; }
        #mani-panel button:hover { background: #2b3850; border-color: #55708f; }
        #mani-panel .fila { display: flex; gap: 7px; margin-top: 8px; flex-wrap: wrap; align-items: center; }
        #mani-panel .canales { max-height: 120px; overflow: auto; margin-top: 8px; padding: 6px 8px;
          border: 1px solid #23303f; border-radius: 6px; background: #0a0f16; font-size: 15px; }
        #mani-panel .canales div { display: flex; justify-content: space-between; gap: 8px; }
        #mani-panel .v { color: #e2b95f; }
        #mani-panel .vac { color: #7d8aa3; }
        #mani-panel select { flex: 1; min-width: 110px; background: #0a0f16; color: #e6e9ef;
          border: 1px solid #3d4a63; border-radius: 6px; padding: 5px; font: inherit; font-size: 15px; }
        #mani-panel small { color: #95a3bd; display: block; margin-top: 8px; font-size: 15px; line-height: 1.35; }
        #mani-panel .zoom { display: flex; gap: 4px; align-items: center; color: #95a3bd; }
        @media (max-width: 820px) {
          #mani-panel { width: min(320px, calc(100vw - 28px)); height: 62vh; min-height: 300px;
            bottom: 104px; }
        }
      </style>
      <h4><span>maniquí</span><span id="mani-quien" style="color:#e2b95f">—</span></h4>
      <canvas id="mani-canvas"></canvas>
      <div class="cuerpo">
        <div class="fila">
          <span class="zoom"><button id="mani-menos">−</button><button id="mani-mas">+</button> zoom</span>
          <button id="mani-orbitar">girar 90°</button>
        </div>
        <div class="canales" id="mani-canales"><div class="vac">sin tocar</div></div>
        <div class="fila">
          <button id="mani-copiar">Copiar</button>
          <button id="mani-guardar">Guardar</button>
          <button id="mani-neutra">Neutra</button>
        </div>
        <div class="fila">
          <select id="mani-lista"><option value="">— guardadas —</option></select>
          <button id="mani-cargar">Cargar</button>
        </div>
        <small id="mani-msg">Arrastra un nudo: mueve ese hueso. El fondo, para girar.</small>
      </div>`;
    document.body.appendChild(d);

    document.getElementById('mani-mas').onclick = () => { zoomF = Math.max(1.05, zoomF * 0.88); dibujar(); };
    document.getElementById('mani-menos').onclick = () => { zoomF = Math.min(4.2, zoomF / 0.88); dibujar(); };
    document.getElementById('mani-orbitar').onclick = () => { yaw += Math.PI / 2; dibujar(); };
    document.getElementById('mani-neutra').onclick = () => { pose = { ...NEUTRA }; aplicarAlModelo(); refrescar(); dibujar(); };
    document.getElementById('mani-copiar').onclick = async () => {
      try { await navigator.clipboard.writeText(JSON.stringify(dif(), null, 2)); msg('pose copiada'); }
      catch (e) { msg('no se pudo copiar'); }
    };
    document.getElementById('mani-guardar').onclick = async () => {
      const nombre = prompt('Nombre de la pose', 'pose_' + (lista.length + 1));
      if (!nombre) return;
      const r = await fetch('/poses', { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ nombre, pose: dif() }) });
      msg(r.ok ? 'guardada: ' + nombre : 'error al guardar'); cargarLista();
    };
    document.getElementById('mani-cargar').onclick = () => {
      const sel = document.getElementById('mani-lista');
      const p = lista.find(x => x.nombre === sel.value); if (!p) return;
      pose = { ...NEUTRA, ...p.pose }; aplicarAlModelo(); refrescar(); dibujar(); msg('cargada');
    };

    const c = cv();
    new ResizeObserver(() => dibujar()).observe(c);
    // arrastrar el panel por la cabecera; la esquina inferior derecha lo estira
    const cab = d.querySelector('h4');
    cab.addEventListener('pointerdown', ev => {
      const r = d.getBoundingClientRect();
      d.style.left = r.left + 'px'; d.style.top = r.top + 'px';
      d.style.right = 'auto'; d.style.bottom = 'auto';
      const ini = { x: ev.clientX - r.left, y: ev.clientY - r.top };
      cab.setPointerCapture(ev.pointerId);
      cab.style.cursor = 'grabbing';
      const mover = e => {
        d.style.left = Math.max(0, Math.min(innerWidth - 120, e.clientX - ini.x)) + 'px';
        d.style.top = Math.max(0, Math.min(innerHeight - 60, e.clientY - ini.y)) + 'px';
      };
      const soltar = () => { cab.removeEventListener('pointermove', mover);
        cab.removeEventListener('pointerup', soltar); cab.style.cursor = 'grab'; dibujar(); };
      cab.addEventListener('pointermove', mover);
      cab.addEventListener('pointerup', soltar);
      ev.preventDefault();
    });

    c.addEventListener('pointerdown', ev => {
      const r = c.getBoundingClientRect();
      const pt = { x: ev.clientX - r.left, y: ev.clientY - r.top };
      const k = buscar(pt);
      try { c.setPointerCapture(ev.pointerId); } catch (e) {}
      if (k) { activo = k; arrastre = { tipo: 'nudo', k }; c.style.cursor = 'grabbing'; }
      else { arrastre = { tipo: 'orbita', x: pt.x, y: pt.y, yaw, pitch }; }
      dibujar();
    });
    c.addEventListener('pointermove', ev => {
      const r = c.getBoundingClientRect();
      const pt = { x: ev.clientX - r.left, y: ev.clientY - r.top };
      if (!arrastre) {
        const k = buscar(pt);
        if (k !== hover) { hover = k; c.style.cursor = k ? 'grab' : 'default'; dibujar(); }
        return;
      }
      if (arrastre.tipo === 'orbita') {
        yaw = arrastre.yaw + (pt.x - arrastre.x) * 0.01;
        pitch = Math.max(-0.45, Math.min(1.15, arrastre.pitch + (pt.y - arrastre.y) * 0.008));
      } else {
        resolver(arrastre.k, pt); aplicarAlModelo(); refrescar();
      }
      dibujar();
    });
    const fin = () => { arrastre = null; activo = null; c.style.cursor = 'default'; dibujar(); };
    c.addEventListener('pointerup', fin);
    c.addEventListener('pointercancel', fin);
    // zoom propio y fino, y el evento NO se escapa a OrbitControls
    // Zoom proporcional al delta, no un factor fijo por evento: un raton manda
    // 5-8 eventos por muesca y con factor fijo una vuelta pasaba de maximo a
    // minimo. Aqui cada evento aporta como mucho un 4% sea cual sea el delta.
    let ruedaLigada = false;
    if (!ruedaLigada) {
      ruedaLigada = true;
      c.addEventListener('wheel', ev => {
        ev.preventDefault(); ev.stopPropagation();
        const dy = ev.deltaMode === 1 ? ev.deltaY * 16 : ev.deltaY;
        const paso = Math.max(-0.02, Math.min(0.02, dy * 0.0002));
        zoomF = Math.max(1.05, Math.min(4.2, zoomF * (1 + paso)));
        dibujar();
      }, { passive: false });
    }
  }

  function buscar(pt) {
    const c = cv(), n = esqueleto(), cam = camara();
    const P = {}; for (const k in n) P[k] = proy(n[k], cam, c.clientWidth, c.clientHeight);
    let mejor = null, dmin = Infinity;
    for (const k of Object.keys(AGARRES)) {
      const cfg = AGARRES[k], p = P[k];
      if (!p || cfg.soloLectura) continue;
      const r = cfg.r || 24;
      const d = Math.hypot(p.x - pt.x, p.y - pt.y);
      // gana el MÁS CERCANO que esté dentro de SU radio: con la mano a 15 px de
      // la muñeca, un radio único de 24 px dejaba elegir el nudo equivocado
      if (d <= r && d < dmin) { dmin = d; mejor = k; }
    }
    return mejor;
  }

  const dif = () => {
    const o = {};
    for (const k in pose) if (typeof pose[k] === 'number' &&
      Math.abs((pose[k] || 0) - (NEUTRA[k] || 0)) > 0.005) o[k] = +pose[k].toFixed(3);
    return o;
  };

  function refrescar() {
    const caja = document.getElementById('mani-canales'); if (!caja) return;
    const d = dif(), ks = Object.keys(d);
    caja.innerHTML = ks.length
      ? ks.map(k => `<div><span>${k}</span><span class="v">${d[k].toFixed(2)}</span></div>`).join('')
      : '<div class="vac">sin tocar</div>';
    const q = document.getElementById('mani-quien');
    if (q) q.textContent = (m ? m.tipo : '—') + ' · ' + ks.length;
  }

  function msg(t) { const e = document.getElementById('mani-msg'); if (e) e.textContent = t; }

  async function cargarLista() {
    try { const r = await fetch('/poses.json', { cache: 'no-store' }); lista = r.ok ? await r.json() : []; }
    catch (e) { lista = []; }
    const sel = document.getElementById('mani-lista'); if (!sel) return;
    sel.innerHTML = `<option value="">— ${lista.length} guardadas —</option>` +
      lista.map(p => `<option value="${p.nombre}">${p.nombre}</option>`).join('');
  }

  function montar() {
    if (!window.__anim) { setTimeout(montar, 500); return; }
    panel();
    fijarModelo();
    cargarLista();
    dibujar();
    // al cambiar de personaje el banco reconstruye la marioneta: hay que volver
    // a engancharse o el maniquí se queda hablando con el modelo que ya no está
    setInterval(() => { if (fijarModelo()) { aplicarAlModelo(); dibujar(); } }, 600);
    window.__mani = { pose: () => pose, dif, esqueleto, fijarModelo, nudos, buscar,
      zoom: () => zoomF, fijarZoom: z => { zoomF = z; dibujar(); },
      arrastrar: (k, pt) => { resolver(k, pt); aplicarAlModelo(); refrescar(); dibujar(); return dif(); },
      poner: (c, v) => { pose = { ...pose, [c]: v }; aplicarAlModelo(); refrescar(); dibujar(); return dif(); } };
  }

  // posiciones en pantalla de cada asa, para comprobar el agarre por medida
  function nudos() {
    const c = cv(); if (!c || !J) return {};
    const n = esqueleto(), cam = camara(), o = {};
    for (const k of Object.keys(AGARRES)) o[k] = proy(n[k], cam, c.clientWidth, c.clientHeight);
    return o;
  }

  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', () => setTimeout(montar, 900));
  else setTimeout(montar, 900);
})();
