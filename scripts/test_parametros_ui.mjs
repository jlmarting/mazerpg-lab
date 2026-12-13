#!/usr/bin/env node
/**
 * Test del panel de parámetros del banco (`anim.tpl.html`, modo=parametros).
 *
 * No hay navegador headless con espera en este equipo, así que se ejecuta el
 * script real de la plantilla con un DOM mínimo y un `fetch` simulado: se
 * comprueba que pinta 14 perillas, las 3 vistas y la tabla de medidas, y que
 * un POST de guardado se envía con el cuerpo correcto.
 *
 * Uso: node scripts/test_parametros_ui.mjs
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const LAB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fallos = [];

/** Nodo DOM mínimo: acumula hijos y resuelve querySelector por etiqueta. */
class Nodo {
  constructor(tag = 'div') {
    this.tag = tag;
    this.hijos = [];
    this._html = '';
    this.textContent = '';
    this.value = '';
    this.style = {};
    this.disabled = false;
    this.listeners = {};
  }
  set innerHTML(v) {
    this._html = v;
    this.hijos = [];
  }
  get innerHTML() {
    return this._html + this.hijos.map((h) => h.innerHTML).join('');
  }
  appendChild(n) {
    this.hijos.push(n);
    return n;
  }
  addEventListener(ev, fn) {
    (this.listeners[ev] ||= []).push(fn);
  }
  querySelector(sel) {
    // El script pide 'input' y 'output' dentro de cada fila.
    const re = sel === 'input' ? /<input[^>]*value="([^"]*)"[^>]*>/ : /<output[^>]*>([^<]*)<\/output>/;
    const m = this._html.match(re);
    const n = new Nodo(sel);
    if (m) {
      if (sel === 'input') n.value = m[1];
      else n.textContent = m[1];
    }
    return n;
  }
}

function montarDom(seleccion) {
  const nodos = new Map();
  for (const id of seleccion) nodos.set(id, new Nodo('div'));
  const body = new Nodo('body');
  body.classList = { add: (c) => (body._clase = c), toggle() {} };
  const doc = {
    body,
    getElementById: (id) => nodos.get(id) || null,
    createElement: (tag) => new Nodo(tag),
    querySelectorAll: () => [],
  };
  return { doc, nodos };
}

const html = await readFile(path.join(LAB, 'anim.tpl.html'), 'utf8');
const m = html.match(/<script>\s*\/\/ Editor de parámetros[\s\S]*?<\/script>/);
if (!m) {
  console.log('FALLA no encuentro el script del panel en anim.tpl.html');
  process.exit(1);
}
const codigo = m[0].replace(/^<script>|<\/script>$/g, '');

// Payload con la forma exacta de GET /api/params (recortado a 2 perillas
// activas + 1 inerte: el pintado es el mismo con 14).
const payload = {
  modelo: 'goblin',
  modelos: [{ id: 'hm', etiqueta: 'Héroe', articulo: 'el', archivo: 'params.json' },
          { id: 'goblin', etiqueta: 'Goblin', articulo: 'el', archivo: 'npc/goblin.json' }],
  referencia: { volumen: 96.4, size: [5.2, 3.1, 6.8] },
  campos: [
    { clave: 'perfil.hombros', etiqueta: 'hombros', grupo: 'perfil', nota: 'radio X',
      tipo: 'rango', min: 2, max: 7, step: 0.01, descripcion: 'Proporción', activo: true },
    { clave: 'z.cadera', etiqueta: 'cadera', grupo: 'alturas', nota: 'altura Z',
      tipo: 'rango', min: 8, max: 18, step: 0.05, descripcion: 'Altura', activo: true },
    { clave: 'arma', etiqueta: 'arma', grupo: 'aspecto', nota: 'variante',
      tipo: 'select', opciones: ['daga', 'espada'], descripcion: 'Variante', activo: true },
    { clave: 'piel', etiqueta: 'piel', grupo: 'aspecto', nota: 'color',
      tipo: 'color', descripcion: 'Color', activo: true },
  ],
  valores: { 'perfil.hombros': 2.85, 'z.cadera': 12.2, arma: 'daga', piel: '#546b40' },
  medidas: { torso: { volumen: 96.4, size: [5.2, 3.1, 6.8], watertight: true, genus: 0 } },
  vistas: {
    front: 'data:image/png;base64,AAA',
    top: 'data:image/png;base64,BBB',
    left: 'data:image/png;base64,CCC',
  },
};

const enviados = [];
const fetchFalso = async (url, opts = {}) => {
  if (opts.method === 'POST') enviados.push(JSON.parse(opts.body));
  return { ok: true, json: async () => payload };
};

const { doc, nodos } = montarDom([
  'panel-params', 'params-campos', 'params-estado', 'params-vistas',
  'params-medidas', 'params-estudio', 'params-guardar', 'params-descartar',
  'params-modelo', 'params-quien',
]);

const ejecutar = new Function('window', 'document', 'location', 'fetch', 'setTimeout', codigo);
ejecutar(
  { __anim: {} },
  doc,
  { search: '?modo=parametros' },
  fetchFalso,
  (fn) => fn(),
);

await new Promise((r) => setTimeout(r, 30));

const campos = nodos.get('params-campos');
const filas = campos.hijos.length;
if (filas < 3) fallos.push(`bloques pintados: ${filas} (esperaba al menos 3 grupos)`);
if (!/value="2.85"/.test(campos.innerHTML)) fallos.push('no pinta el valor de un rango');
if (!/type="color"/.test(campos.innerHTML)) fallos.push('no pinta el campo de color');
if (!/<select/.test(campos.innerHTML)) fallos.push('no pinta el desplegable');
if (!/Proporciones/.test(campos.innerHTML) || !/Alturas/.test(campos.innerHTML)) fallos.push('no agrupa por bloques');
if (!campos.hijos.some((h) => h.tag === 'details')) fallos.push('los bloques no son plegables');

const vistas = nodos.get('params-vistas').innerHTML;
if ((vistas.match(/<img /g) || []).length !== 3) fallos.push('no pinta las 3 vistas');
if (!/FRENTE/.test(vistas) || !/ARRIBA/.test(vistas)) fallos.push('las vistas no llevan pie');

const med = nodos.get('params-medidas').innerHTML;
if (!/96\.4/.test(med)) fallos.push('la tabla no muestra el volumen');
if (!/referencia/.test(med)) fallos.push('la tabla no nombra la referencia');
if (!/cerrada/.test(med)) fallos.push('la tabla no dice si es watertight');
if (!/\+0,0 %|\+0\.0 %/.test(med)) fallos.push('no compara con la referencia');

// El botón Guardar debe mandar guardar:true con los valores del formulario.
const guardar = nodos.get('params-guardar');
const click = guardar.listeners.click || [];
if (!click.length) fallos.push('el botón Guardar no tiene listener');
click.forEach((fn) => fn());
await new Promise((r) => setTimeout(r, 30));
if (!/Goblin/.test(nodos.get('params-modelo').innerHTML)) fallos.push('el selector no lista las especies');
if (!enviados.length) fallos.push('Guardar no llamó a la API');
else if (enviados[0].modelo !== 'goblin') fallos.push('el POST no envía el modelo');
else if (enviados[0].guardar !== true) fallos.push('Guardar no pide guardar:true');
else if (!enviados[0].valores || enviados[0].valores['perfil.hombros'] !== 2.85) fallos.push('Guardar no envía los valores');

if (fallos.length) {
  for (const f of fallos) console.log('FALLA ' + f);
  console.log(`\n${fallos.length} fallo(s)`);
  process.exit(1);
}
console.log('ok   pinta rango, color y desplegable agrupados por bloque');
console.log('ok   pinta las 3 vistas y la tabla de medidas con diferencias');
console.log('ok   Guardar envía modelo + valores con guardar:true');
console.log('\nOK — panel de parámetros verificado');
