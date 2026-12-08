// Arnés de medida del rig del juego — SIN jugar.
// En la pestaña http://localhost:5173/?p3d=1:
//   await window.__medirRig()                    -> medidas del guerrero m
//   await window.__medirRig({clase:'mago',genero:'f'})
//
// Mide sobre el PROTOTIPO REAL (prepararEquipo → protos) montado en un Rig real,
// con la pose aplicada por aplicarPose() (no por update(): update mezcla y se
// come el ángulo).
//
// Reglas que se respetan aquí (y que costaron una iteración cada una):
//  - Las cajas se calculan recorriendo vértices con matrixWorld: THREE no es
//    global en el juego y __THREE__ no expone Box3.
//  - La pose necesita TODOS los canales (bob/sway/caida incluidos): si falta
//    uno, cuerpo.position.x = undefined y la matriz de mundo sale NaN, con lo
//    que todas las cajas vuelven vacías sin ningún error.
//  - La entidad del rig se reutiliza: el mapa de rigs va por identidad de
//    objeto y con una entidad nueva por llamada se mide un rig viejo.
//  - La caja de un grupo es la de SUS mallas, no la de sus descendientes: la
//    pelvis arrastra torso, muslos, espinillas y pies.
(() => {
  const Z = { tobillo: 1.05, rodilla: 7.6, cadera: 13.9, cintura: 16.9 };

  const mallasDe = (obj) => obj.children.filter((o) => o.isMesh && o.visible !== false);

  // Caja (mm, unidades de forja) de las mallas montadas EN el grupo.
  const caja = (obj) => {
    let mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9], n = 0;
    obj.updateWorldMatrix(true, true);
    for (const o of mallasDe(obj)) {
      const p = o.geometry.getAttribute('position'), e = o.matrixWorld.elements, v = p.array;
      for (let i = 0; i < p.count; i++) {
        const x = v[i * 3], y = v[i * 3 + 1], z = v[i * 3 + 2];
        const w = [e[0] * x + e[4] * y + e[8] * z + e[12],
                   e[1] * x + e[5] * y + e[9] * z + e[13],
                   e[2] * x + e[6] * y + e[10] * z + e[14]];
        for (let k = 0; k < 3; k++) { if (w[k] < mn[k]) mn[k] = w[k]; if (w[k] > mx[k]) mx[k] = w[k]; }
        n++;
      }
    }
    if (!n) return null;
    return { min: mn.map((x) => +x.toFixed(3)), max: mx.map((x) => +x.toFixed(3)), n };
  };

  // Vértices (mundo) de las mallas del grupo que quedan a <= tol del borde
  // inferior o superior: son las RIMAS de la costura.
  const rima = (obj, lado, tol = 0.35) => {
    const b = caja(obj);
    if (!b) return [];
    const ref = lado === 'abajo' ? b.min[1] : b.max[1];
    const pts = [];
    obj.updateWorldMatrix(true, true);
    for (const o of mallasDe(obj)) {
      const p = o.geometry.getAttribute('position'), e = o.matrixWorld.elements, v = p.array;
      for (let i = 0; i < p.count; i++) {
        const x = v[i * 3], y = v[i * 3 + 1], z = v[i * 3 + 2];
        const w = [e[0] * x + e[4] * y + e[8] * z + e[12],
                   e[1] * x + e[5] * y + e[9] * z + e[13],
                   e[2] * x + e[6] * y + e[10] * z + e[14]];
        if (Math.abs(w[1] - ref) <= tol) pts.push(w);
      }
    }
    return pts;
  };

  // Triángulos (mundo) de las mallas de uno o varios grupos. Recorre en
  // PROFUNDIDAD: las mallas cuelgan de los grupos, y una raíz pasada aquí no
  // tiene mallas hijas directas (con children.filter daba 0 triángulos y el
  // test de aire contaba como agujero todo).
  const triangulos = (...objs) => {
    const tris = [];
    for (const obj of objs) {
      obj.updateWorldMatrix(true, true);
      obj.traverse((o) => {
        if (!o.isMesh || o.visible === false) return;
        const idx = o.geometry.getIndex(), p = o.geometry.getAttribute('position');
        const e = o.matrixWorld.elements, v = p.array;
        const w = (i) => {
          const x = v[i * 3], y = v[i * 3 + 1], z = v[i * 3 + 2];
          return [e[0] * x + e[4] * y + e[8] * z + e[12],
                  e[1] * x + e[5] * y + e[9] * z + e[13],
                  e[2] * x + e[6] * y + e[10] * z + e[14]];
        };
        const c = idx ? idx.count : p.count;
        for (let i = 0; i < c; i += 3) {
          tris.push([w(idx ? idx.getX(i) : i), w(idx ? idx.getX(i + 1) : i + 1), w(idx ? idx.getX(i + 2) : i + 2)]);
        }
      });
    }
    return tris;
  };

  // ¿El punto está DENTRO de la malla? Paridad de cruces con 3 rayos torcidos;
  // mayoría de 3 (uno solo falla en los bordes).
  const DIRS = [[0.5773, 0.5773, 0.5773], [-0.7071, 0.4082, 0.5773], [0.3015, -0.9045, 0.3015]];
  const dentro = (pt, tris) => {
    let votos = 0;
    for (const d of DIRS) {
      let cruces = 0;
      for (const [a, b, c] of tris) {
        const e1x = b[0] - a[0], e1y = b[1] - a[1], e1z = b[2] - a[2];
        const e2x = c[0] - a[0], e2y = c[1] - a[1], e2z = c[2] - a[2];
        const hxx = d[1] * e2z - d[2] * e2y;
        const hxy = d[2] * e2x - d[0] * e2z;
        const hxz = d[0] * e2y - d[1] * e2x;
        const det = e1x * hxx + e1y * hxy + e1z * hxz;
        if (Math.abs(det) < 1e-9) continue;
        const inv = 1 / det;
        const sx = pt[0] - a[0], sy = pt[1] - a[1], sz = pt[2] - a[2];
        const u = (sx * hxx + sy * hxy + sz * hxz) * inv;
        if (u < 0 || u > 1) continue;
        const qx = sy * e1z - sz * e1y, qy = sz * e1x - sx * e1z, qz = sx * e1y - sy * e1x;
        const vv = (d[0] * qx + d[1] * qy + d[2] * qz) * inv;
        if (vv < 0 || u + vv > 1) continue;
        const t = (e2x * qx + e2y * qy + e2z * qz) * inv;
        if (t > 0) cruces++;
      }
      if (cruces % 2 === 1) votos++;
    }
    return votos >= 2;
  };

  // % de puntos de la rima que quedan CUBIERTOS (dentro de la otra pieza).
  const cubierto = (pts, tris) => {
    if (!pts.length) return null;
    let n = 0;
    for (const p of pts) if (dentro(p, tris)) n++;
    return { cubiertos: n, total: pts.length, pct: +(100 * n / pts.length).toFixed(1) };
  };

  // Rayos horizontales hacia el eje desde N direcciones: cuántos NO tocan
  // nada. Sirve para el aire de la ENTREPIERNA en reposo (un agujero de verdad);
  // en una pose inclinada el aire de al lado del torso es normal y no se mide.
  // El desfase 0,4137 no es decorativo: el loft tiene 24 segmentos radiales y
  // con 24 rayos a 15° justos cada rayo cae en la ARISTA entre dos quads y se
  // escapa por los dos (u+v>1) — contaba medio cuerpo como agujero.
  const R = 9;
  const DIRS_AIRE = 36;
  const agujeros = (tris, y0, alto) => {
    const fallos = [];
    for (let k = 0; k < DIRS_AIRE; k++) {
      const th = ((k + 0.4137) / DIRS_AIRE) * Math.PI * 2;
      const ox = R * Math.cos(th), oz = R * Math.sin(th);
      const dx = -Math.cos(th), dz = -Math.sin(th);
      for (let j = -alto + 0.17; j <= alto + 1e-9; j += 0.5) {
        const y = y0 + j;
        let toca = false;
        for (const [a, b, c] of tris) {
          if ((a[1] < y && b[1] < y && c[1] < y) || (a[1] > y && b[1] > y && c[1] > y)) continue;
          const e1x = b[0] - a[0], e1y = b[1] - a[1], e1z = b[2] - a[2];
          const e2x = c[0] - a[0], e2y = c[1] - a[1], e2z = c[2] - a[2];
          const hxx = -dz * e2y, hxy = dz * e2x - dx * e2z, hxz = dx * e2y;
          const det = e1x * hxx + e1y * hxy + e1z * hxz;
          if (Math.abs(det) < 1e-9) continue;
          const inv = 1 / det, sx = ox - a[0], sy = y - a[1], sz = oz - a[2];
          const u = (sx * hxx + sy * hxy + sz * hxz) * inv;
          if (u < -1e-6 || u > 1 + 1e-6) continue;
          const qx = sy * e1z - sz * e1y, qy = sz * e1x - sx * e1z, qz = sx * e1y - sy * e1x;
          const vv = (dx * qy + dz * qz) * inv;
          if (vv < -1e-6 || u + vv > 1 + 1e-6) continue;
          if ((e2x * qx + e2y * qy + e2z * qz) * inv > 0) { toca = true; break; }
        }
        if (!toca) fallos.push(y.toFixed(2));
      }
    }
    return { n: fallos.length, alturas: [...new Set(fallos)].sort((a, b) => a - b) };
  };

  const esperarProto = async (p3, clave, ms = 9000) => {
    const t0 = performance.now();
    while (!p3.protos.has(clave) && performance.now() - t0 < ms) {
      await new Promise((r) => setTimeout(r, 80));
    }
    return p3.protos.get(clave);
  };

  window.__medirRig = async (opciones = {}) => {
    const clase = opciones.clase ?? 'guerrero';
    const genero = opciones.genero ?? 'm';
    const p3 = window.game.renderer.personajes3d;
    const clave = p3.prepararEquipo(clase, genero, []);
    const proto = await esperarProto(p3, clave);
    if (!proto) return { error: `no cargó el proto ${clave}`, fallos: [...p3.fallos] };

    if (!window.__entProbe || window.__entProbeClave !== `${clase}|${genero}`) {
      window.__entProbe = { id: 'probe-medida', apariencia: { genero, equipo3d: {} } };
      window.__entProbeClave = `${clase}|${genero}`;
    }
    const rig = p3.rigPara(window.__entProbe, clase, 1.8);
    window.__rigProbe = rig;
    if (!rig) return { error: 'rigPara devolvió null' };
    rig.raiz.scale.setScalar(1);            // unidades de forja
    rig.raiz.updateMatrixWorld(true);

    const base = { torsoX: 0, torsoY: 0, torsoZ: 0, cadL: 0, cadR: 0, rodL: 0, rodR: 0,
                   tobL: 0, tobR: 0, homLx: 0, homLz: 0, homRx: 0, homRz: 0, codL: 0, codR: 0,
                   bob: 0, sway: 0, caida: 0 };
    const posar = (parche) => {
      rig.pose = Object.assign({}, base, parche);
      rig.aplicarPose(rig.pose);
      rig.raiz.updateMatrixWorld(true);
    };

    const salida = { clase, genero, clave, altoMm: +proto.altoMm.toFixed(2),
                     gruposProto: Object.keys(proto.grupos).sort(),
                     pelvisEnProto: 'pelvis' in proto.grupos };

    // Modo A/B: `sinPelvis` apaga la malla para reproducir el estado anterior
    // (grupo sin malla) sin cambiar de build.
    const mallaPelvis = mallasDe(rig.pelvis)[0];
    if (mallaPelvis) mallaPelvis.visible = !opciones.sinPelvis;
    const pelvisVisible = !opciones.sinPelvis;

    // ── reposo
    posar({});
    const cT = caja(rig.torso), cP = caja(rig.pelvis);
    salida.reposo = {
      pelvis_mallas: pelvisVisible ? mallasDe(rig.pelvis).length : 0,
      torso_abajo: cT ? cT.min[1] : null,
      pelvis_arriba: cP ? cP.max[1] : null,
      pelvis_abajo: cP ? cP.min[1] : null,
      hueco_cintura: (cT && cP) ? +(cT.min[1] - cP.max[1]).toFixed(3) : null,
      // entrepierna: 11,2 .. 14,2 (justo donde va la pelvis)
      aire_entrepierna: agujeros(triangulos(rig.raiz), 12.6, 1.6),
    };

    // ── tronco 35°: la banda de la costura es la que va del borde de la pelvis
    // hacia arriba (14,2 .. 15,5). Ahí el aire SÍ es un corte: en reposo esa
    // banda la llenan el dobladillo del torso y la pelvis.
    posar({ torsoX: 35 * Math.PI / 180 });
    const t35 = caja(rig.torso), p35 = caja(rig.pelvis);
    const trisCintura = triangulos(rig.torso, rig.pelvis);
    salida.cintura35 = {
      torso_abajo: t35.min[1], torso_frente_z: t35.max[2], torso_atras_z: t35.min[2],
      pelvis_arriba: p35 ? p35.max[1] : null,
      hueco_cintura: p35 ? +(t35.min[1] - p35.max[1]).toFixed(3) : null,
      aire_cintura: agujeros(trisCintura, 14.8, 0.7),
      rima_dobladillo_cubierta: p35 ? cubierto(rima(rig.torso, 'abajo', 0.4), triangulos(rig.pelvis)) : null,
    };

    // ── cadera 25°
    posar({ cadL: 25 * Math.PI / 180, cadR: 25 * Math.PI / 180 });
    const pC = caja(rig.pelvis), mL = caja(rig.cadL);
    salida.cadera25 = {
      pelvis_abajo: pC ? pC.min[1] : null, muslo_arriba: mL ? mL.max[1] : null,
      hueco_cadera: pC ? +(pC.min[1] - mL.max[1]).toFixed(3) : null,
      aire_cadera: agujeros(triangulos(rig.torso, rig.pelvis, rig.cadL, rig.cadR), 13.4, 0.7),
      // la rima del muslo la tapa la pelvis O el dobladillo del torso: medir
      // solo contra la pelvis daba 0 % y no es un fallo (el muslo nace arriba).
      rima_muslo_cubierta: cubierto(rima(rig.cadL, 'arriba', 0.4), triangulos(rig.pelvis, rig.torso)),
    };

    // ── reverencia: tronco 60°, rodillas 20°
    posar({ torsoX: 60 * Math.PI / 180, rodL: 20 * Math.PI / 180, rodR: 20 * Math.PI / 180,
            cadL: -0.12, cadR: -0.12 });
    const t60 = caja(rig.torso), p60 = caja(rig.pelvis);
    salida.reverencia60 = {
      torso_abajo: t60.min[1], pelvis_arriba: p60 ? p60.max[1] : null,
      hueco_cintura: p60 ? +(t60.min[1] - p60.max[1]).toFixed(3) : null,
      aire_cintura: agujeros(triangulos(rig.torso, rig.pelvis), 14.8, 0.7),
      rima_dobladillo_cubierta: p60 ? cubierto(rima(rig.torso, 'abajo', 0.4), triangulos(rig.pelvis)) : null,
    };

    posar({});
    if (mallaPelvis) mallaPelvis.visible = true;
    return salida;
  };
  return 'arnes listo';
})()
