/* Editor de poses del banco de pruebas.
   Se agarra una articulación del muñeco y se arrastra; el banco escribe los
   CANALES de pose que ya conoce (POSE_BASE), no cuaterniones libres. Lo que se
   toca sale como la pose que el juego entiende, sin traducción.

   No se guarda nada sin permiso: primero se copia o se guarda en poses.json
   del laboratorio, y de ahí se exporta a mano al juego. */

(function () {
  'use strict';
  // THREE llega por import (no es global): se toma del objeto que publica la
  // plantilla. El Proxy permite escribir T.Vector3 sin resolverlo al cargar,
  // porque __anim todavía no existe en este instante.
  const T = new Proxy({}, { get: (_, k) => window.__anim.THREE[k] });

  // canal -> grupo que mueve, y qué se mide para calibrar el arrastre
  const CANALES = [
    { c: 'cadL',  g: 'cadL',  nombre: 'cadera izq.' },
    { c: 'cadR',  g: 'cadR',  nombre: 'cadera der.' },
    { c: 'rodL',  g: 'rodL',  nombre: 'rodilla izq.' },
    { c: 'rodR',  g: 'rodR',  nombre: 'rodilla der.' },
    { c: 'tobL',  g: 'tobL',  nombre: 'tobillo izq.' },
    { c: 'tobR',  g: 'tobR',  nombre: 'tobillo der.' },
    { c: 'homLx', g: 'homL',  nombre: 'hombro izq. (adelante)' },
    { c: 'homLz', g: 'homL',  nombre: 'hombro izq. (abre)' },
    { c: 'homRx', g: 'homR',  nombre: 'hombro der. (adelante)' },
    { c: 'homRz', g: 'homR',  nombre: 'hombro der. (abre)' },
    { c: 'codL',  g: 'codL',  nombre: 'codo izq.' },
    { c: 'codR',  g: 'codR',  nombre: 'codo der.' },
    { c: 'munR',  g: 'munR',  nombre: 'muñeca der. (espada)' },
    { c: 'torsoX', g: 'torso', nombre: 'torso (inclina)' },
    { c: 'torsoY', g: 'torso', nombre: 'torso (gira)' },
    { c: 'torsoZ', g: 'torso', nombre: 'torso (ladea)' },
  ];

  let m = null;                 // la marioneta que se está posando
  let ganancia = {};            // px por unidad de canal, MEDIDOS
  let asas = null;              // esferas para agarrar
  let lista = [];               // poses guardadas
  let activo = null, agarre = null;

  const px = v => {
    const p = v.clone().project(window.__anim.camera);
    const cv = document.querySelector('canvas');
    return { x: (p.x * 0.5 + 0.5) * cv.clientWidth, y: (-p.y * 0.5 + 0.5) * cv.clientHeight };
  };

  // Punta del hueso: un punto EN EL ESPACIO LOCAL del grupo, 2,2 por debajo.
  // Restar en coordenadas de mundo no vale: ese punto no gira con el grupo y la
  // calibración sale a cero (el arrastre pediría 1.500 unidades de canal).
  function punta(canal) {
    const g = canal.grupo || m[canal.g];
    if (!g) return null;
    g.updateWorldMatrix(true, false);
    const v = new T.Vector3(0, -2.2, 0);
    g.localToWorld(v);
    return px(v);
  }

  function aplicarTodo() {
    m.pose = { ...m.pose };
    m.aplicar(m.pose);
    m.root.updateMatrixWorld(true);
  }

  /* La ganancia se mide, no se supone: se empuja cada canal +0,2 y se ve
     cuántos píxeles se mueve la punta del hueso en pantalla. Así el arrastre
     sigue al ratón en cualquier personaje, sin tabla de signos a mano. */
  function calibrar() {
    ganancia = {};
    const base = { ...m.pose };
    for (const can of CANALES) {
      const p0 = punta(can);
      m.pose = { ...base, [can.c]: (base[can.c] || 0) + 0.2 };
      aplicarTodo();
      const p1 = punta(can);
      if (p0 && p1) {
        ganancia[can.c] = { x: (p1.x - p0.x) / 0.2, y: (p1.y - p0.y) / 0.2 };
      }
    }
    m.pose = { ...base };
    aplicarTodo();
  }

  function construirAsas() {
    if (asas) { window.__anim.scene.remove(asas); asas = null; }
    asas = new T.Group(); asas.name = 'asas_pose';
    const geo = new T.SphereGeometry(0.55, 12, 10);
    const mat = new T.MeshBasicMaterial({ color: 0xe2b95f, transparent: true, opacity: 0.95, depthTest: false });
    const vistos = new Set();
    for (const can of CANALES) {
      const g = m[can.g];
      if (!g || vistos.has(can.g)) continue;
      vistos.add(can.g);
      const s = new T.Mesh(geo, mat);
      s.position.copy(g.position);
      s.userData.canal = can;
      s.renderOrder = 999;
      asas.add(s);
      can.grupo = g;
    }
    // las asas viven dentro de 'cuerpo' para seguir la escala del muñeco
    m.cuerpo.add(asas);
  }

  // ---------------------------------------------------------------- UI
  function panel() {
    if (document.getElementById('pose-panel')) return;
    const d = document.createElement('div');
    d.id = 'pose-panel';
    d.innerHTML = `
      <style>
        #pose-panel { position: fixed; right: 14px; bottom: 14px; width: 292px; z-index: 50;
          background: rgba(14,18,26,.96); border: 1px solid #3d4a63; border-radius: 10px;
          font: 12.5px/1.45 ui-monospace, Menlo, monospace; color: #e6e9ef;
          box-shadow: 0 10px 30px rgba(0,0,0,.45); }
        #pose-panel h4 { margin: 0; padding: 10px 12px; font-size: 12px; letter-spacing: .05em;
          text-transform: uppercase; color: #8fa0bd; border-bottom: 1px solid #2b3446;
          display: flex; justify-content: space-between; align-items: center; }
        #pose-panel .cuerpo { padding: 10px 12px 12px; }
        #pose-panel button { background: #222c3d; color: #e6e9ef; border: 1px solid #3d4a63;
          border-radius: 6px; padding: 6px 10px; font: inherit; cursor: pointer; }
        #pose-panel button:hover { background: #2b3850; }
        #pose-panel .fila { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
        #pose-panel .canales { max-height: 132px; overflow: auto; margin: 8px 0 0;
          border: 1px solid #23303f; border-radius: 6px; padding: 6px 8px; background: #0b0f15; }
        #pose-panel .canales div { display: flex; justify-content: space-between; gap: 10px; }
        #pose-panel .v { color: #e2b95f; }
        #pose-panel .vac { color: #5f6a80; }
        #pose-panel select { flex: 1; background: #0b0f15; color: #e6e9ef; border: 1px solid #3d4a63;
          border-radius: 6px; padding: 5px; font: inherit; }
        #pose-panel small { color: #7c8aa5; display: block; margin-top: 8px; }
      </style>
      <h4><span>posar</span><span id="pose-estado" style="color:#5f6a80">—</span></h4>
      <div class="cuerpo">
        <div style="color:#a7b3c9">Arrastra un nudo dorado: cambia solo los canales de esa articulación.</div>
        <div class="canales" id="pose-canales"><div class="vac">sin tocar todavía</div></div>
        <div class="fila">
          <button id="pose-copiar">Copiar pose</button>
          <button id="pose-guardar">Guardar en poses.json</button>
          <button id="pose-reset">Neutra</button>
        </div>
        <div class="fila">
          <select id="pose-lista"><option value="">— poses guardadas —</option></select>
          <button id="pose-cargar">Cargar</button>
        </div>
        <small id="pose-msg"></small>
      </div>`;
    document.body.appendChild(d);

    document.getElementById('pose-reset').onclick = () => {
      m.pose = { ...POSE_NEUTRA };
      aplicarTodo(); refrescar();
    };
    document.getElementById('pose-copiar').onclick = async () => {
      const txt = JSON.stringify(diferencias(), null, 2);
      try { await navigator.clipboard.writeText(txt); msg('pose copiada al portapapeles'); }
      catch (e) { msg('no se pudo copiar: ' + e.message); }
    };
    document.getElementById('pose-guardar').onclick = async () => {
      const nombre = prompt('Nombre de la pose', 'pose_' + (lista.length + 1));
      if (!nombre) return;
      const r = await fetch('/poses', {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ nombre, pose: diferencias() })
      });
      msg(r.ok ? 'guardada: ' + nombre : 'error al guardar');
      cargarLista();
    };
    document.getElementById('pose-cargar').onclick = () => {
      const sel = document.getElementById('pose-lista');
      const p = lista.find(x => x.nombre === sel.value);
      if (!p) return;
      m.pose = { ...POSE_NEUTRA, ...p.pose };
      aplicarTodo(); refrescar(); msg('cargada: ' + p.nombre);
    };
  }

  const POSE_NEUTRA = window.POSE_NEUTRA || { cadL:0, cadR:0, rodL:0, rodR:0, tobL:0, tobR:0,
    homLx:0, homLz:-0.30, homRx:0, homRz:0.16, codL:-0.42, codR:-0.90,
    torsoX:0, torsoY:0, torsoZ:0, bob:0, sway:0 };

  // solo lo que se aparta del reposo: una pose son 6 números, no 17
  function diferencias() {
    const o = {};
    for (const k of Object.keys(m.pose)) {
      if (typeof m.pose[k] !== 'number') continue;
      if (Math.abs((m.pose[k] || 0) - (POSE_NEUTRA[k] || 0)) > 0.005) o[k] = +m.pose[k].toFixed(3);
    }
    return o;
  }

  function refrescar() {
    const caja = document.getElementById('pose-canales');
    const d = diferencias();
    const claves = Object.keys(d);
    caja.innerHTML = claves.length
      ? claves.map(k => `<div><span>${k}</span><span class="v">${d[k].toFixed(2)}</span></div>`).join('')
      : '<div class="vac">sin tocar todavía</div>';
    document.getElementById('pose-estado').textContent = claves.length + ' canales';
  }

  function msg(t) { document.getElementById('pose-msg').textContent = t; }

  async function cargarLista() {
    try {
      const r = await fetch('/poses.json', { cache: 'no-store' });
      lista = r.ok ? await r.json() : [];
    } catch (e) { lista = []; }
    const sel = document.getElementById('pose-lista');
    sel.innerHTML = '<option value="">— ' + lista.length + ' guardadas —</option>' +
      lista.map(p => `<option value="${p.nombre}">${p.nombre}</option>`).join('');
  }

  // ---------------------------------------------------------------- arrastre
  function montar() {
    const a = window.__anim;
    if (!a || !a.gente || !a.gente.length) { setTimeout(montar, 400); return; }
    m = a.SEL && a.SEL.quien ? (a.gente.find(g => g.tipo === a.SEL.quien) || a.gente[0]) : a.gente[0];
    // los grupos son propiedades de la marioneta (m.cadL, m.rodL…), no un mapa
    if (!m || !m.rodL || typeof m.aplicar !== 'function') { setTimeout(montar, 400); return; }

    panel();
    construirAsas();
    calibrar();
    cargarLista();
    refrescar();
    m.poserLibre = true;                 // congelado: el bucle no pisa lo que toco

    const cv = document.querySelector('canvas');
    const ray = new T.Raycaster();
    const v2 = new T.Vector2();

    cv.addEventListener('pointerdown', ev => {
      const r = cv.getBoundingClientRect();
      v2.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(v2, a.camera);
      const hit = ray.intersectObjects(asas.children, false)[0];
      if (!hit) return;
      activo = hit.object.userData.canal;
      agarre = { x: ev.clientX, y: ev.clientY, base: m.pose[activo.c] || 0 };
      cv.style.cursor = 'grabbing';
      ev.stopPropagation();
    }, true);

    cv.addEventListener('pointermove', ev => {
      if (!activo) return;
      const dx = ev.clientX - agarre.x, dy = ev.clientY - agarre.y;
      const g = ganancia[activo.c];
      if (!g) return;
      // mínimos cuadrados: qué incremento de canal mueve la punta justo ahí
      const d = (dx * g.x + dy * g.y) / Math.max(1e-6, g.x * g.x + g.y * g.y);
      m.pose = { ...m.pose, [activo.c]: +(agarre.base + d).toFixed(3) };
      aplicarTodo(); refrescar();
      ev.stopPropagation();
    }, true);

    const soltar = () => { if (activo) { activo = null; cv.style.cursor = 'default'; } };
    cv.addEventListener('pointerup', soltar, true);
    cv.addEventListener('pointercancel', soltar, true);

    window.__pose = {
      canales: () => diferencias(),
      pose: () => m.pose,
      ganancia: () => ganancia,
      fijar: (c, v) => { m.pose = { ...m.pose, [c]: v }; aplicarTodo(); refrescar(); return diferencias(); },
      punta: n => { const v = new T.Vector3(); m[n].getWorldPosition(v); return px(v); },
      recargarLista: cargarLista
    };
  }

  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', () => setTimeout(montar, 1200));
  else setTimeout(montar, 1200);
})();
