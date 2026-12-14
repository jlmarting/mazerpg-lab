#!/usr/bin/env node
/**
 * Test de la página de modelado (`app/modelado.html`).
 *
 * Ejecuta el script real con un DOM mínimo y un `fetch` simulado: comprueba que
 * Generar manda la petición, que la traza y las medidas se pintan, que el botón
 * de guardar solo se habilita con una pieza y que la aprobación hace su POST.
 *
 * Uso: node scripts/test_modelado_ui.mjs
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const LAB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fallos = [];

class Nodo {
  constructor(id) {
    this.id = id;
    this.value = '';
    this.textContent = '';
    this._html = '';
    this.disabled = false;
    this.atributos = {};
    this.listeners = {};
  }
  set innerHTML(v) {
    this._html = v;
  }
  get innerHTML() {
    return this._html;
  }
  addEventListener(ev, fn) {
    (this.listeners[ev] ||= []).push(fn);
  }
  setAttribute(k, v) {
    this.atributos[k] = v;
  }
  removeAttribute(k) {
    delete this.atributos[k];
  }
}

function montarDom() {
  const nodos = new Map();
  const doc = {
    getElementById(id) {
      if (!nodos.has(id)) nodos.set(id, new Nodo(id));
      return nodos.get(id);
    },
    querySelectorAll: () => [],
    createElement: (tag) => new Nodo(tag),
  };
  return { doc, nodos };
}

const html = await readFile(path.join(LAB, 'app', 'modelado.html'), 'utf8');
const m = html.match(/<script>\s*\/\/ Modelado agéntico[\s\S]*?<\/script>/);
if (!m) {
  console.log('FALLA no encuentro el script de la página en app/modelado.html');
  process.exit(1);
}
const codigo = m[0].replace(/^<script>|<\/script>$/g, '');

const medidas = {
  tuerca: { volumen: 614.426, size: [15.01, 13.0, 6.5], watertight: true, genus: 1 },
};
const entregado = {
  id: 'run1',
  peticion: 'tuerca hexagonal M8',
  estado: 'entregado',
  traza: [
    { n: 1, tokens: 100, ok: false, error: 'line 1: unknown op', codigo: 'tuerca = box(' },
    { n: 2, tokens: 120, ok: true, error: null, entrega: 'tuerca', codigo: 'units("mm")' },
  ],
  medidas,
  vistas: { front: '/preview/agente/run1/front.png', top: '/preview/agente/run1/top.png' },
  glb: '/preview/agente/run1/pieza.glb',
};

const enviados = [];
let paso = 0;
const fetchFalso = async (url, opts = {}) => {
  if (url === '/api/agente' && opts.method === 'POST') {
    enviados.push(JSON.parse(opts.body));
    return { ok: true, status: 202, json: async () => ({ id: 'run1' }) };
  }
  if (url === '/api/agente/aprobar') {
    enviados.push({ aprobar: true, cuerpo: JSON.parse(opts.body) });
    return { ok: true, status: 200, json: async () => ({ ok: true, pieza: 'tuerca' }) };
  }
  paso += 1;
  if (paso === 1) {
    return { ok: true, status: 200, json: async () => ({ estado: 'vacio' }) };
  }
  if (paso === 2) {
    return {
      ok: true, status: 200,
      json: async () => ({
        estado: 'corriendo',
        traza: [{ n: 1, tokens: 100, ok: false, error: 'line 1: unknown op' }],
        medidas: null, vistas: {},
      }),
    };
  }
  return { ok: true, status: 200, json: async () => entregado };
};

const { doc, nodos } = montarDom();
const cargados = [];
const ventana = { __visor: { cargar: async (url) => { cargados.push(url); } } };
const ejecutar = new Function('window', 'document', 'location', 'fetch', 'setTimeout', codigo);
ejecutar(ventana, doc, { search: '' }, fetchFalso, (fn) => fn());

const esperar = () => new Promise((r) => setTimeout(r, 10));
await esperar();

const el = (id) => doc.getElementById(id);
el('mdl-peticion').value = 'tuerca hexagonal M8';
el('mdl-modelo').value = '';
el('mdl-turnos').value = '10';
el('mdl-generar').listeners.click[0]();
await esperar();
await esperar();
await esperar();

if (!enviados.length) fallos.push('Generar no hizo POST /api/agente');
else {
  const cuerpo = enviados[0];
  if (cuerpo.peticion !== 'tuerca hexagonal M8') fallos.push(`petición mal enviada: ${cuerpo.peticion}`);
  if (cuerpo.turnos !== 10) fallos.push(`turnos mal enviados: ${cuerpo.turnos}`);
  if ('modelo' in cuerpo) fallos.push('manda modelo vacío');
}

const traza = el('mdl-traza').innerHTML;
if (!/turno 1/.test(traza) || !/turno 2/.test(traza)) fallos.push('no pinta los dos turnos');
if (!/unknown op/.test(traza)) fallos.push('no pinta el error del primer turno');
if (!/entregado tuerca/.test(traza)) fallos.push('no marca la entrega');

const tabla = el('mdl-medidas').innerHTML;
if (!/tuerca/.test(tabla) || !/614\.43/.test(tabla)) fallos.push('no pinta volumen');
if (!/cerrada/.test(tabla)) fallos.push('no pinta el estado de malla');
if ((el('mdl-vistas').innerHTML.match(/<img /g) || []).length !== 2) fallos.push('no pinta las 2 vistas');

if (el('mdl-guardar').disabled) fallos.push('Guardar sigue deshabilitado con pieza entregada');
if (!/entregada/.test(el('mdl-estado').textContent)) fallos.push('el estado no anuncia la entrega');
if (!cargados.includes('/preview/agente/run1/pieza.glb')) {
  fallos.push(`el visor 3D no recibió el GLB: ${cargados.join(', ') || 'nada'}`);
}
if (ventana.__glbPendiente !== '/preview/agente/run1/pieza.glb') {
  fallos.push(`no deja el GLB pendiente para el visor: ${ventana.__glbPendiente}`);
}

el('mdl-guardar').listeners.click[0]();
await esperar();
const aprobacion = enviados.find((x) => x.aprobar);
if (!aprobacion) fallos.push('Guardar no hizo POST /api/agente/aprobar');
if (!/Guardada en la biblioteca: tuerca/.test(el('mdl-estado').textContent)) {
  fallos.push(`el estado no confirma el guardado: ${el('mdl-estado').textContent}`);
}

if (fallos.length) {
  for (const f of fallos) console.log(`FALLA ${f}`);
  console.log(`\n${fallos.length} fallo(s)`);
  process.exit(1);
}
console.log('OK — página de modelado verificada');
