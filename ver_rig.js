// Render del rig del juego en un canvas aparte, para MIRAR lo medido.
// En la pestaña http://localhost:5173/?p3d=1, después de __medirRig():
//   window.__verRig({pose:{torsoX:0.61}, y:15, dist:22, ancho:520, alto:640})
// devuelve un dataURL PNG (o null si no hay rig). No toca la escena del juego:
// el rig se saca a una escena propia y se devuelve a su sitio al terminar.
(() => {
  // Agujeros DE VERDAD: render con fondo magenta y cuenta los píxeles de fondo
  // que quedan ENCERRADOS por la silueta (inundación desde el borde). Un 0
  // significa que no se ve el fondo a través del cuerpo desde esa cámara: es la
  // medida que corresponde a «no deja costura abierta». Los rayos hacia el eje
  // no sirven para esto: en las aristas del loft se escapan y contar aire donde
  // no lo hay da por roto un modelo sano.
  window.__contarAgujeros = (o = {}) => {
    const AN = o.ancho ?? 420, AL = o.alto ?? 560;
    const g = window.game.renderer;
    const rig = window.__rigProbe;
    if (!rig) return null;
    const R = g.webgl.constructor;
    const r2 = new R({ antialias: false, alpha: false, preserveDrawingBuffer: true });
    r2.setPixelRatio(1); r2.setSize(AN, AL, false);
    const sc = new (g.escena.constructor)();
    sc.background = new (g.escena.background.constructor)(0xff00ff);
    const amb = new (g.ambiental.constructor)(0xffffff, 2.6);
    sc.add(amb);
    const cam = new (g.camara.constructor)(o.fov ?? 26, AN / AL, 0.1, 500);
    const y = o.y ?? 15, dist = o.dist ?? 26;
    const ang = (o.giro ?? 0) * Math.PI / 180;
    cam.position.set(dist * Math.sin(ang), y + (o.altura ?? 0), dist * Math.cos(ang));
    cam.lookAt(0, y, 0);
    sc.add(rig.raiz);
    rig.raiz.position.set(0, 0, 0); rig.raiz.rotation.set(0, 0, 0); rig.raiz.scale.setScalar(1);
    const base = { torsoX: 0, torsoY: 0, torsoZ: 0, cadL: 0, cadR: 0, rodL: 0, rodR: 0,
                   tobL: 0, tobR: 0, homLx: 0, homLz: 0, homRx: 0, homRz: 0, codL: 0, codR: 0,
                   bob: 0, sway: 0, caida: 0 };
    rig.pose = Object.assign({}, base, o.pose ?? {});
    rig.aplicarPose(rig.pose);
    rig.raiz.updateMatrixWorld(true);
    r2.render(sc, cam);
    // readPixels, no getContext('2d'): el canvas YA tiene contexto WebGL y
    // getContext('2d') devuelve null.
    const gl = r2.getContext();
    const d = new Uint8Array(AN * AL * 4);
    gl.readPixels(0, 0, AN, AL, gl.RGBA, gl.UNSIGNED_BYTE, d);
    const fondo = (i) => Math.abs(d[i] - 255) < 12 && d[i + 1] < 12 && Math.abs(d[i + 2] - 255) < 12;
    const visto = new Uint8Array(AN * AL);
    const pila = [];
    for (let x = 0; x < AN; x++) { pila.push([x, 0], [x, AL - 1]); }
    for (let yy = 0; yy < AL; yy++) { pila.push([0, yy], [AN - 1, yy]); }
    while (pila.length) {
      const [x, yy] = pila.pop();
      if (x < 0 || yy < 0 || x >= AN || yy >= AL) continue;
      const k = yy * AN + x;
      if (visto[k]) continue;
      if (!fondo(k * 4)) continue;
      visto[k] = 1;
      pila.push([x + 1, yy], [x - 1, yy], [x, yy + 1], [x, yy - 1]);
    }
    let agujero = 0, cuerpo = 0, fondoLibre = 0;
    for (let k = 0; k < AN * AL; k++) {
      if (fondo(k * 4)) { if (visto[k]) fondoLibre++; else agujero++; } else cuerpo++;
    }
    rig.raiz.removeFromParent();
    r2.dispose();
    return { px: AN * AL, cuerpo, fondo_libre: fondoLibre, agujero,
             agujero_pct_cuerpo: +(100 * agujero / Math.max(1, cuerpo)).toFixed(2) };
  };

  window.__verRig = (o = {}) => {
    const g = window.game.renderer;
    const rig = window.__rigProbe;
    if (!rig) return null;
    const AN = o.ancho ?? 520, AL = o.alto ?? 640;
    const R = g.webgl.constructor;
    const r2 = new R({ antialias: true, alpha: false });
    r2.setPixelRatio(1);
    r2.setSize(AN, AL, false);
    const sc = new (g.escena.constructor)();
    sc.background = new (g.escena.background.constructor)(0x2a2f3a);
    const amb = new (g.ambiental.constructor)(0xffffff, 1.5);
    const dir = new (g.direccional.constructor)(0xfff2e0, 2.0);
    dir.position.set(3, 9, 6);
    const dir2 = new (g.direccional.constructor)(0x88aaff, 0.9);
    dir2.position.set(-5, 3, -6);
    sc.add(amb, dir, dir2, dir.target);

    const cam = new (g.camara.constructor)(o.fov ?? 26, AN / AL, 0.1, 500);
    const y = o.y ?? 16.5, dist = o.dist ?? 26;
    const ang = (o.giro ?? 0) * Math.PI / 180;
    cam.position.set(dist * Math.sin(ang), y + (o.altura ?? 0), dist * Math.cos(ang));
    cam.lookAt(0, y, 0);

    const padre = rig.raiz.parent;
    rig.raiz.position.set(0, 0, 0);
    rig.raiz.rotation.set(0, 0, 0);
    rig.raiz.scale.setScalar(1);
    sc.add(rig.raiz);
    // pose
    const base = { torsoX: 0, torsoY: 0, torsoZ: 0, cadL: 0, cadR: 0, rodL: 0, rodR: 0,
                   tobL: 0, tobR: 0, homLx: 0, homLz: 0, homRx: 0, homRz: 0, codL: 0, codR: 0,
                   bob: 0, sway: 0, caida: 0 };
    rig.pose = Object.assign({}, base, o.pose ?? {});
    rig.aplicarPose(rig.pose);
    rig.raiz.updateMatrixWorld(true);
    r2.render(sc, cam);
    const url = r2.domElement.toDataURL('image/png');

    if (padre) padre.add(rig.raiz); else rig.raiz.removeFromParent();
    rig.raiz.scale.setScalar(1);
    r2.dispose();
    return url;
  };
  return 'visor listo';
})()
