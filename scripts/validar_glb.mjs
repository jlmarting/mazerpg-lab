#!/usr/bin/env node
/**
 * Valida GLB con el validador de Khronos.
 *
 *   node scripts/validar_glb.mjs archivo.glb [más.glb...]
 *   node scripts/validar_glb.mjs --dir dist/personajes/0.1.0
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { validateBytes } from 'gltf-validator';

function glbsDe(dir) {
  const out = [];
  for (const nombre of readdirSync(dir)) {
    const ruta = join(dir, nombre);
    if (statSync(ruta).isDirectory()) out.push(...glbsDe(ruta));
    else if (extname(nombre).toLowerCase() === '.glb') out.push(ruta);
  }
  return out;
}

const args = process.argv.slice(2);
const rutas = args.includes('--dir')
  ? glbsDe(resolve(args[args.indexOf('--dir') + 1]))
  : args.filter((a) => !a.startsWith('--')).map((a) => resolve(a));

if (rutas.length === 0) {
  console.error('uso: node scripts/validar_glb.mjs [--dir DIR] [archivo.glb...]');
  process.exit(2);
}

let errores = 0;
let avisos = 0;
for (const ruta of rutas.sort()) {
  const bytes = new Uint8Array(readFileSync(ruta));
  const informe = await validateBytes(bytes, { uri: ruta });
  const e = informe.issues.numErrors;
  const w = informe.issues.numWarnings;
  errores += e;
  avisos += w;
  if (e > 0) {
    console.error(`FALLA ${ruta}: ${e} errores, ${w} avisos`);
    for (const m of informe.issues.messages.filter((m) => m.severity === 0).slice(0, 5)) {
      console.error(`  - ${m.code}: ${m.message}`);
    }
  } else {
    console.log(`ok ${ruta} (${e} errores, ${w} avisos)`);
  }
}
console.log(`[validator] ${rutas.length} GLB, ${errores} errores, ${avisos} avisos`);
process.exit(errores === 0 ? 0 : 1);
