/* banco/proto.js — pegamento entre el banco y el runtime compartido.
 *
 * Sin imports: el runtime entra como argumento. Así el mismo módulo vale
 * servido por `servir.py` y dentro del `anim.html` autocontenido (módulo
 * `data:`), y en node para los tests.
 */

/** `joints.json` del banco (unidades de forja) → `EsqueletoClase` del runtime. */
export function esqueletoDe(joints, variantes = { pelo: 'corto' }, url = '') {
  if (!joints || !joints.z) throw new Error('joints.json sin z: no hay esqueleto');
  return {
    url,
    hombroX: joints.hombro_x,
    caderaX: joints.cadera_x,
    variantes,
    joints: joints.z,
  };
}

/** Escenas del GLB → `Proto`. La primera es el cuerpo y fija las medidas. */
export function construir(runtime, escenas, esqueleto, fusionar) {
  return runtime.fusionarModelo(escenas, esqueleto, fusionar);
}

/** Piezas que el proto no puede montar; el banco lo enseña en el HUD. */
export function informePiezas(runtime, escenas, esqueleto) {
  return runtime.inspeccionarPiezas(escenas, esqueleto);
}

/** Texto corto del informe para el HUD (los grupos vacíos van en el informe). */
export function resumenPiezas(informe) {
  const lista = (nombres) => nombres.length <= 3
    ? nombres.join(', ')
    : `${nombres.slice(0, 3).join(', ')} +${nombres.length - 3}`;
  const partes = [];
  if (informe.sinGrupo.length) partes.push(`sin grupo: ${lista(informe.sinGrupo)}`);
  if (informe.porVariante.length) partes.push(`otra variante: ${lista(informe.porVariante)}`);
  return partes.length ? partes.join(' · ') : 'todas las piezas montadas';
}
