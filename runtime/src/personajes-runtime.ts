/**
 * personajes-runtime — núcleo compartido taller ↔ consumidor.
 *
 * Este módulo es el intérprete del contrato de personajes: recibe un `Proto`
 * (geometría ya fusionada por grupo) y devuelve un `Rig` articulado. No conoce
 * entidades, clases, celdas, ranuras ni perfiles de ningún juego; el host
 * traduce sus datos a `EsqueletoClase` + `Proto` y le pasa su propia altura.
 *
 * Unidades: las articulaciones (`Joints`) y el `Proto` están en unidades de
 * forja (milímetros); `Rig` escala la raíz para que la figura mida la altura
 * que pida el host. El tiempo entra siempre por `update(dt)`.
 */
import * as THREE from 'three';

export type EstadoPersonaje = 'idle' | 'walking' | 'attacking' | 'defending' | 'fallen';

export type GrupoRig =
  | 'pelvis'
  | 'torso' | 'cuello' | 'casco' | 'petoT' | 'escL' | 'armaR' | 'vaina' | 'espalda'
  | 'cadL' | 'cadR' | 'rodL' | 'rodR' | 'tobL' | 'tobR'
  | 'homL' | 'homR' | 'codL' | 'codR' | 'munL' | 'munR'
  // piezas de armadura con grupo propio: cuelgan del mismo hueso que el miembro
  // que cubren, para poder apagarlas sin quedarse sin brazo.
  | 'pelo'
  | 'homT' | 'homAL' | 'homAR' | 'guantL' | 'guantR'
  | 'bracL' | 'bracR' | 'faldL' | 'faldR'
  | 'grebL' | 'grebR' | 'botL' | 'botR' | 'mochila';

/** Articulaciones que el rig necesita, en unidades de forja. */
export interface Joints {
  tobillo: number; rodilla: number; cadera: number; espina: number;
  cintura: number; codo: number; hombro: number; muneca: number; cuello: number;
}

/** Alturas de las articulaciones, en unidades de forja (respaldo humano). */
export const Z: Joints = {
  // Esqueleto de 6,5 cabezas: las piernas son la mitad del cuerpo y el cuello
  // mide 0,3 cabezas. Tiene que coincidir EXACTAMENTE con la Z de la forja o
  // las piezas se separan de sus huesos.
  tobillo: 1.05, rodilla: 7.6, cadera: 13.9, espina: 14.2, cintura: 16.9, codo: 16.3,
  hombro: 21.7, muneca: 11.9, cuello: 21.9,
} as const;

export interface EsqueletoClase {
  /** Ruta del GLB del cuerpo; la resuelve el host, no el runtime. */
  readonly url: string;
  /** `hombro_x = hombros × 0,96` en la forja. */
  readonly hombroX: number;
  /** `cadera_x = cadera × 0,60` en la forja. */
  readonly caderaX: number;
  /** Variantes de rostro que se quedan; las que no se declaran no filtran nada. */
  readonly variantes: { pelo: string; nariz?: string; boca?: string };
  /** Articulaciones de la base; un goblin no comparte la Z del héroe. */
  readonly joints: Joints;
}

/** Zonas del avatar que el host deja pintar. */
export type ZonaColor = 'piel' | 'pelo' | 'torso' | 'piernas';

/** Tramo de vértices de un grupo que pertenece a una zona pintable. */
export interface RangoZona {
  desde: number;
  hasta: number;
  zona: ZonaColor | null;
}

export interface Proto {
  /** Altura del modelo en unidades de forja (el GLB entra ×1000 desde metros). */
  altoMm: number;
  hombroMm: number;
  caderaMm: number;
  grupos: Partial<Record<GrupoRig, THREE.BufferGeometry>>;
  /** Qué vértices de cada grupo son piel, pelo, ropa o piernas. */
  zonas: Partial<Record<GrupoRig, RangoZona[]>>;
}

/** Función de fusión de geometrías (normalmente `mergeGeometries` de three). */
export type FusionarGeometrias = (
  geometrias: THREE.BufferGeometry[],
  useGroups?: boolean,
) => THREE.BufferGeometry | null;

/**
 * `gltf-transform dedup` puede dejar los atributos intercalados
 * (`InterleavedBufferAttribute`). `mergeGeometries` no los soporta y devuelve
 * `null` sin avisar; se copian a atributos planos antes de fusionar. También
 * se dejan solo los atributos que el runtime usa, porque dos mallas con listas
 * distintas (una con UV y otra sin ella) tampoco se pueden fusionar.
 */
function normalizarGeometria(geo: THREE.BufferGeometry): void {
  for (const nombre of Object.keys(geo.attributes)) {
    const atributo = geo.attributes[nombre] as THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
    if ((atributo as THREE.InterleavedBufferAttribute).isInterleavedBufferAttribute) {
      const intercalado = atributo as THREE.InterleavedBufferAttribute;
      const plano = new Float32Array(intercalado.count * intercalado.itemSize);
      for (let i = 0; i < intercalado.count; i++) {
        for (let j = 0; j < intercalado.itemSize; j++) {
          const valor = j === 0 ? intercalado.getX(i)
            : j === 1 ? intercalado.getY(i)
            : j === 2 ? intercalado.getZ(i)
            : intercalado.getW(i);
          plano[i * intercalado.itemSize + j] = valor;
        }
      }
      geo.setAttribute(nombre, new THREE.BufferAttribute(plano, intercalado.itemSize, intercalado.normalized));
    }
  }
  for (const nombre of Object.keys(geo.attributes)) {
    if (nombre !== 'position' && nombre !== 'normal' && nombre !== 'color') geo.deleteAttribute(nombre);
  }
  if (!geo.getAttribute('normal')) geo.computeVertexNormals();
}

/** Colores del avatar, tal cual los guarda el host. */
export interface ZonasTinte {
  piel: string;
  pelo: string;
  torso: string;
  piernas: string;
}

/** Nombre del nodo del GLB → grupo del rig. `null` = no se dibuja. */
export function grupoDeNodo(
  nombre: string,
  variantes?: EsqueletoClase['variantes'],
): GrupoRig | null {
  if (nombre === 'peto') return 'petoT';
  // El lado va como token suelto: `bota_l_suela`, `hombrera_r_lame1`, `brazal_l`.
  const lado = (n: string): 'L' | 'R' => (n.split('_').includes('l') ? 'L' : 'R');
  if (nombre === 'gorjal') return 'casco';
  if (nombre === 'faldar') return 'petoT';
  if (nombre.startsWith('hombrera_')) return 'homT';
  if (nombre.startsWith('rerebrazal_')) return lado(nombre) === 'L' ? 'homAL' : 'homAR';
  if (nombre.startsWith('guantelete_')) return lado(nombre) === 'L' ? 'guantL' : 'guantR';
  if (nombre.startsWith('brazal_') || nombre.startsWith('codal_')) return lado(nombre) === 'L' ? 'bracL' : 'bracR';
  if (nombre.startsWith('quijote_') || nombre.startsWith('faldon_')
      || nombre.startsWith('escarcela_')) return lado(nombre) === 'L' ? 'faldL' : 'faldR';
  if (nombre.startsWith('greba_') || nombre.startsWith('rodillera_')) return lado(nombre) === 'L' ? 'grebL' : 'grebR';
  if (nombre.startsWith('bota_')) return lado(nombre) === 'L' ? 'botL' : 'botR';
  if (nombre.startsWith('mochila')) return 'mochila';
  if (nombre.startsWith('casco_')) return 'casco';
  // Items de tela y cuero: sin estas líneas el rig los descarta en silencio y
  // la pieza no llega a dibujarse (el personaje salía sin capirote ni túnica).
  if (nombre.startsWith('capirote') || nombre.startsWith('capucha')) return 'casco';
  if (nombre.startsWith('tunica')) return 'torso';
  // Gambesón (tela, ranura torso) y falchion (acero, ranura arma): sin estas
  // dos líneas el rig los descarta en silencio y el item no se dibuja.
  if (nombre.startsWith('gambeson')) return 'torso';
  if (nombre.startsWith('falchion')) return 'armaR';
  if (nombre.startsWith('cinturon')) return 'torso';
  if (nombre.startsWith('baston') || nombre.startsWith('arco')) return 'armaR';
  if (nombre.startsWith('carcaj')) return 'mochila';
  if (nombre.startsWith('espalda')) return 'espalda';
  if (nombre.startsWith('escudo')) return 'escL';
  if (nombre.startsWith('arma_') || nombre.startsWith('sword_')) return 'armaR';
  if (nombre === 'vaina' || nombre.startsWith('vaina_')) return 'vaina';

  if (nombre.startsWith('pelo_')) {
    // su propio grupo: con el casco puesto no puede asomar por la cúpula
    return !variantes || nombre.startsWith(`pelo_${variantes.pelo}__`) ? 'pelo' : null;
  }
  if (nombre.startsWith('nariz_')) {
    return !variantes?.nariz || nombre === `nariz_${variantes.nariz}` ? 'cuello' : null;
  }
  if (nombre.startsWith('boca_')) {
    return !variantes?.boca || nombre === `boca_${variantes.boca}` ? 'cuello' : null;
  }

  if (nombre === 'torso' || nombre.startsWith('costilla_') || nombre === 'columna'
    || nombre === 'cola' || nombre === 'borla' || nombre.startsWith('ala_')) return 'torso';

  if (nombre === 'cuello' || nombre === 'craneo' || nombre.startsWith('oreja_')
    || nombre.startsWith('ojo_') || nombre.startsWith('iris_') || nombre.startsWith('pupila_') || nombre.startsWith('labio_') || nombre.startsWith('brillo_') || nombre.startsWith('ceja_')
    || nombre === 'nariz' || nombre === 'boca' || nombre === 'hocico' || nombre === 'pelo'
    || nombre.startsWith('colmillo_') || nombre.startsWith('cuerno_')) return 'cuello';

  if (nombre === 'thigh_l') return 'cadL';
  if (nombre === 'thigh_r') return 'cadR';
  if (nombre === 'shin_l') return 'rodL';
  if (nombre === 'shin_r') return 'rodR';
  if (nombre === 'foot_l' || nombre === 'pezuna_l') return 'tobL';
  if (nombre === 'foot_r' || nombre === 'pezuna_r') return 'tobR';
  if (nombre === 'uparm_l') return 'homL';
  if (nombre === 'uparm_r') return 'homR';
  if (nombre === 'forearm_l') return 'codL';
  if (nombre === 'forearm_r') return 'codR';
  if (nombre === 'hand_l' || nombre === 'pulgar_l') return 'munL';
  if (nombre === 'hand_r' || nombre === 'pulgar_r') return 'munR';

  // Rótulas: la esfera va con el hueso PADRE para que tape la cuña del hijo.
  // la pieza que une las dos caderas. El rig no tiene grupo 'pelvis' en el
  // banco antiguo: aquí sí, o la pieza se descarta y el cuerpo aparece partido.
  if (nombre === 'pelvis') return 'pelvis';
  if (nombre === 'rotula_cuello' || nombre === 'rotula_cintura' || nombre.startsWith('rotula_cadera_')
    || nombre.startsWith('rotula_hombro_')) return 'torso';
  if (nombre.startsWith('rotula_rodilla_')) return nombre.endsWith('_l') ? 'cadL' : 'cadR';
  if (nombre.startsWith('rotula_tobillo_')) return nombre.endsWith('_l') ? 'rodL' : 'rodR';
  if (nombre.startsWith('rotula_codo_')) return nombre.endsWith('_l') ? 'homL' : 'homR';
  if (nombre.startsWith('rotula_muneca_')) return nombre.endsWith('_l') ? 'codL' : 'codR';
  return null;
}

/**
 * Material del GLB → zona del avatar. El equipo (acero, cuero, oro) no se
 * pinta: es del modelo, no del jugador.
 */
export function zonaDeMaterial(nombre: string): ZonaColor | null {
  const n = nombre.toLowerCase();
  if (n.startsWith('piel') || n === 'skin') return 'piel';
  if (n.startsWith('pelo') || n.startsWith('hair')) return 'pelo';
  if (n.startsWith('tela') || n.startsWith('ropa')) return 'torso';
  if (n.startsWith('pierna') || n.startsWith('pantalon')) return 'piernas';
  return null;
}

/** Origen del pivote en mm: la X la pone el esqueleto, la Y la altura del grupo. */
export function pivoteDe(
  grupo: GrupoRig,
  proto: Pick<Proto, 'hombroMm' | 'caderaMm'>,
  joints: Joints = Z,
): [number, number, number] {
  // Unidades de forja: la geometría ya viene ×1000 desde metros, así que aquí
  // no se vuelve a escalar (si se hace, las piezas se van a 19.000 unidades).
  const y = (n: number): number => n;
  // Cada pieza se centra en SU articulación, no en la del padre: si el
  // antebrazo se centrase en el hombro, la mano quedaría a 4,2 unidades.
  switch (grupo) {
    // El torso pivota en la ESPINA (la línea de la cadera, 0,3 sobre ella), no
    // en el punto estrecho de la cintura: ahí es donde dobla una espalda.
    case 'pelvis': return [0, y(joints.cadera), 0];
    case 'torso': case 'petoT': case 'espalda': return [0, y(joints.espina), 0];
    case 'cuello': case 'casco': case 'pelo': return [0, y(joints.cuello), 0];
    case 'cadL': return [-proto.caderaMm, y(joints.cadera), 0];
    case 'rodL': return [-proto.caderaMm, y(joints.rodilla), 0];
    case 'tobL': return [-proto.caderaMm, y(joints.tobillo), 0];
    case 'cadR': return [proto.caderaMm, y(joints.cadera), 0];
    case 'rodR': return [proto.caderaMm, y(joints.rodilla), 0];
    case 'tobR': return [proto.caderaMm, y(joints.tobillo), 0];
    case 'homL': return [-proto.hombroMm, y(joints.hombro), 0];
    case 'codL': return [-proto.hombroMm, y(joints.codo), 0];
    case 'munL': case 'escL': return [-proto.hombroMm, y(joints.muneca), 0];
    case 'homR': return [proto.hombroMm, y(joints.hombro), 0];
    case 'codR': return [proto.hombroMm, y(joints.codo), 0];
    case 'munR': case 'armaR': return [proto.hombroMm, y(joints.muneca), 0];
    // la vaina cuelga de la cadera: si pivotase en el pecho, al inclinarse
    // hacia delante saldría volando
    case 'vaina': return [0, y(joints.cadera), 0];
    // Todas las demás piezas van MONTADAS en el nodo de un miembro, así que su
    // pivote es el de ese nodo. Sin caso caían en el `default` [0,0,0]: la
    // geometría no se recentraba y la pieza aparecía desplazada hacia arriba
    // justo la altura del padre — el pelo salía flotando sobre la coronilla.
    case 'homT': case 'mochila': return [0, y(joints.espina), 0];
    case 'faldL': return [-proto.caderaMm, y(joints.cadera), 0];
    case 'faldR': return [proto.caderaMm, y(joints.cadera), 0];
    case 'grebL': return [-proto.caderaMm, y(joints.rodilla), 0];
    case 'grebR': return [proto.caderaMm, y(joints.rodilla), 0];
    case 'botL': return [-proto.caderaMm, y(joints.tobillo), 0];
    case 'botR': return [proto.caderaMm, y(joints.tobillo), 0];
    case 'bracL': return [-proto.hombroMm, y(joints.codo), 0];
    case 'bracR': return [proto.hombroMm, y(joints.codo), 0];
    case 'homAL': return [-proto.hombroMm, y(joints.hombro), 0];
    case 'homAR': return [proto.hombroMm, y(joints.hombro), 0];
    case 'guantL': return [-proto.hombroMm, y(joints.muneca), 0];
    case 'guantR': return [proto.hombroMm, y(joints.muneca), 0];
    default: return [0, 0, 0];
  }
}

/** Todos los grupos del rig, en el orden en que se montan. */
export const GRUPOS: readonly GrupoRig[] = [
  'pelvis', 'torso', 'cuello', 'casco', 'petoT', 'escL', 'armaR', 'vaina', 'espalda',
  'cadL', 'cadR', 'rodL', 'rodR', 'tobL', 'tobR', 'homL', 'homR', 'codL', 'codR',
  'munL', 'munR', 'pelo', 'homT', 'homAL', 'homAR', 'guantL', 'guantR',
  'bracL', 'bracR', 'faldL', 'faldR', 'grebL', 'grebR', 'botL', 'botR', 'mochila',
];

/** Informe de piezas que el proto no puede montar; lo enseña el host. */
export interface InformePiezas {
  /** Nombres que no mapean a ningún grupo. */
  sinGrupo: string[];
  /** Nombres que solo se descartan por no ser la variante pedida. */
  porVariante: string[];
  /** Grupos del rig sin geometría en este modelo. */
  gruposVacios: GrupoRig[];
}

function escenasDe(raiz: THREE.Object3D | readonly THREE.Object3D[]): readonly THREE.Object3D[] {
  return Array.isArray(raiz) ? raiz : [raiz as THREE.Object3D];
}

/**
 * Un mismo nodo se registra con su nombre y con el nombre saneado (`_N` fuera):
 * se agrupan por MESH para no fusionar dos veces ni avisar dos veces. La lista
 * de nombres conserva el orden: primero el original, luego los alias.
 */
function nombresPorMalla(
  escenas: readonly THREE.Object3D[],
): Map<THREE.Mesh, string[]> {
  const porMalla = new Map<THREE.Mesh, string[]>();
  const anotar = (nombre: string, malla: THREE.Mesh): void => {
    const lista = porMalla.get(malla);
    if (!lista) { porMalla.set(malla, [nombre]); return; }
    if (!lista.includes(nombre)) lista.push(nombre);
  };
  for (const escena of escenas) {
    escena.traverse((o) => {
      const malla = o as THREE.Mesh;
      if (!malla.isMesh) return;
      anotar(o.name, malla);
      const limpio = o.name.replace(/_\d+$/, '');
      if (limpio !== o.name) anotar(limpio, malla);
    });
  }
  return porMalla;
}

/** Grupo al que va una malla: el primero de sus nombres que mapee. */
function grupoDeMalla(
  nombres: readonly string[],
  variantes: EsqueletoClase['variantes'] | undefined,
): GrupoRig | null {
  for (const nombre of nombres) {
    const grupo = grupoDeNodo(nombre, variantes);
    if (grupo) return grupo;
  }
  return null;
}

/**
 * Qué piezas no se pueden montar y qué grupos quedan vacíos. No fusiona ni
 * toca la escena (excepto actualizar matrices). Lo usa `fusionarModelo` para
 * avisar y el host para enseñar el informe.
 */
export function inspeccionarPiezas(
  raiz: THREE.Object3D | readonly THREE.Object3D[],
  esq: EsqueletoClase,
): InformePiezas {
  const escenas = escenasDe(raiz);
  const mallas = nombresPorMalla(escenas);
  const informe: InformePiezas = { sinGrupo: [], porVariante: [], gruposVacios: [] };
  const conGrupo = new Set<GrupoRig>();
  for (const [malla, nombres] of mallas) {
    const grupo = grupoDeMalla(nombres, esq.variantes);
    if (grupo) { conGrupo.add(grupo); continue; }
    const nombre = malla.name || nombres[0];
    if (/^(pelo|nariz|boca)_/.test(nombre)) informe.porVariante.push(nombre);
    else informe.sinGrupo.push(nombre);
  }
  informe.gruposVacios = GRUPOS.filter((g) => !conGrupo.has(g));
  return informe;
}

/**
 * Fusiona una o varias escenas (la primera es el cuerpo y fija las medidas) en
 * un puñado de mallas, cada una relativa a su pivote.
 */
export function fusionarModelo(
  raiz: THREE.Object3D | readonly THREE.Object3D[],
  esq: EsqueletoClase,
  fusionar: FusionarGeometrias,
): Proto {
  const escenas = escenasDe(raiz);
  for (const escena of escenas) {
    escena.scale.setScalar(1000); // glTF exporta en metros, la forja trabaja en mm
    escena.updateMatrixWorld(true);
  }

  const caja = new THREE.Box3().setFromObject(escenas[0]);
  const proto: Proto = {
    altoMm: caja.max.y,
    hombroMm: esq.hombroX,
    caderaMm: esq.caderaX,
    grupos: {},
    zonas: {},
  };

  const informe = inspeccionarPiezas(escenas, esq);
  for (const nombre of informe.sinGrupo) {
    console.warn(`personajes-runtime: pieza sin grupo: ${nombre}`);
  }
  for (const nombre of informe.porVariante) {
    console.warn(`personajes-runtime: variante descartada: ${nombre}`);
  }

  const acumulado = new Map<GrupoRig, THREE.BufferGeometry[]>();
  for (const [malla, nombres] of nombresPorMalla(escenas)) {
    const grupo = grupoDeMalla(nombres, esq.variantes);
    if (!grupo) continue;
    const [px, py, pz] = pivoteDe(grupo, proto, esq.joints);
    const geo = malla.geometry.clone();
    geo.applyMatrix4(malla.matrixWorld);
    geo.translate(-px, -py, -pz);
    normalizarGeometria(geo);

    const material = malla.material as THREE.MeshStandardMaterial;
    const color = material.color ?? new THREE.Color(0.7, 0.6, 0.5);
    const n = geo.getAttribute('position').count;

    // `mergeGeometries` concatena en orden: el tramo de cada material se
    // calcula sobre esa misma cuenta, sin volver a mirar los vértices.
    const tramos = (proto.zonas[grupo] ??= []);
    const desde = tramos.length > 0 ? tramos[tramos.length - 1].hasta : 0;
    tramos.push({ desde, hasta: desde + n, zona: zonaDeMaterial(material.name) });
    const colores = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      colores[i * 3] = color.r;
      colores[i * 3 + 1] = color.g;
      colores[i * 3 + 2] = color.b;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(colores, 3));
    if (!acumulado.has(grupo)) acumulado.set(grupo, []);
    acumulado.get(grupo)!.push(geo);
  }

  for (const [grupo, lista] of acumulado) {
    const fusion = fusionar(lista, false);
    for (const geo of lista) geo.dispose();
    if (fusion) proto.grupos[grupo] = fusion;
    else console.warn(`personajes-runtime: no se pudo fusionar el grupo ${grupo}`);
  }
  return proto;
}

/**
 * Copia el proto pintando las zonas del avatar. El host decide si cachea el
 * resultado por paleta: dos personajes con el mismo aspecto comparten proto.
 */
export function tintar(proto: Proto, colores: ZonasTinte): Proto {
  const grupos: Partial<Record<GrupoRig, THREE.BufferGeometry>> = {};
  const cache = new Map<ZonaColor, THREE.Color>();
  for (const [clave, geo] of Object.entries(proto.grupos) as [GrupoRig, THREE.BufferGeometry][]) {
    const copia = geo.clone();
    const atributo = copia.getAttribute('color') as THREE.BufferAttribute | undefined;
    const tramos = proto.zonas[clave] ?? [];
    if (atributo && tramos.length > 0) {
      for (const tramo of tramos) {
        if (!tramo.zona) continue;
        let color = cache.get(tramo.zona);
        if (!color) {
          color = new THREE.Color(colores[tramo.zona]);
          cache.set(tramo.zona, color);
        }
        for (let i = tramo.desde; i < tramo.hasta; i++) atributo.setXYZ(i, color.r, color.g, color.b);
      }
      atributo.needsUpdate = true;
    }
    grupos[clave] = copia;
  }
  return { ...proto, grupos };
}

/** Una pose completa del esqueleto: ángulos en radianes y desplazamientos en unidades de forja. */
export interface Pose {
  cadL: number; cadR: number; rodL: number; rodR: number; tobL: number; tobR: number;
  homLx: number; homLz: number; homRx: number; homRz: number;
  /**
   * Giro del ESCUDO alrededor del antebrazo (no del brazo). Va montado en la
   * cara externa del antebrazo, así que al llevarlo su cara mira al costado;
   * para cubrir el torso hay que girarlo 90° sobre el eje del antebrazo.
   */
  giroL?: number;
  /** Segundo eje del giro del escudo (plano vertical). Medido junto con giroL. */
  giroLz?: number;
  codL: number; codR: number;
  torsoX: number; torsoY: number; torsoZ: number;
  bob: number; sway: number; caida: number;
  /** Giro extra de la muñeca (la empuñadura), cuando se quiere a mano. */
  munR?: number;
  /** Inclinación propia de la cabeza; si falta, se compensa el pecho. */
  cuelloX?: number;
  /** Apertura lateral de cada pierna (abducción); 0 = recta hacia abajo. */
  cadLz?: number;
  cadRz?: number;
  /**
   * Ángulo del MUNDO que debe llevar la hoja (0 = hacia abajo, π = hacia arriba).
   * Si está, la muñeca se calcula para cumplirlo.
   */
  hoja?: number;
}

/** Limita un valor a un rango. */
function acotar(v: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, v));
}

/** Celdas de suelo que recorre el pie plantado durante un apoyo (medido). */
const ZANCADA = 0.282;

/** Duración del giro del torbellino, igual que el efecto en el juego (800 ms). */
const DURACION_TORBELLINO = 0.8;

/** Giro de muñeca con el que se lleva el arma fuera del ataque. */
const MUNECA_ARMA = -2.19;

const POSE_QUIETA: Pose = {
  cadL: 0, cadR: 0, rodL: 0, rodR: 0, tobL: 0, tobR: 0,
  homLx: 0, homLz: 0.30, homRx: 0, homRz: -0.14,
  codL: -0.40, codR: -0.24,
  torsoX: 0, torsoY: 0, torsoZ: 0, bob: 0, sway: 0, caida: 0,
};

export function easeOutCubic(x: number): number {
  return 1 - Math.pow(1 - x, 3);
}

export function easeInQuad(x: number): number {
  return x * x;
}

/** Smoothstep: la curva por defecto de los clips del banco. */
export function easeSuave(x: number): number {
  return x * x * (3 - 2 * x);
}

/** Easing por nombre, el vocabulario que usan los clips de autoría. */
export const EASINGS = {
  lineal: (x: number): number => x,
  suave: easeSuave,
  entrada: easeInQuad,
  // Cuadrática, no cúbica: es la curva que ya usaban los clips del banco.
  salida: (x: number): number => 1 - (1 - x) * (1 - x),
} as const;

export type NombreEasing = keyof typeof EASINGS;

/** Easing por nombre; `linear` es alias de `lineal` y lo desconocido cae a `suave`. */
export function easingDe(nombre: string): FuncionEasing {
  const tabla = EASINGS as Record<string, FuncionEasing>;
  return tabla[nombre] ?? (nombre === 'linear' ? tabla.lineal : EASINGS.suave);
}

/** Interpola dos poses. Los canales opcionales se mezclan como 0 si faltan. */
export function mezclarPose(a: Pose, b: Pose, k: number): Pose {
  const m = (x: number, y: number): number => x + (y - x) * k;
  return {
    cadL: m(a.cadL, b.cadL), cadR: m(a.cadR, b.cadR),
    rodL: m(a.rodL, b.rodL), rodR: m(a.rodR, b.rodR),
    tobL: m(a.tobL, b.tobL), tobR: m(a.tobR, b.tobR),
    homLx: m(a.homLx, b.homLx), homLz: m(a.homLz, b.homLz),
    homRx: m(a.homRx, b.homRx), homRz: m(a.homRz, b.homRz),
    codL: m(a.codL, b.codL), codR: m(a.codR, b.codR),
    torsoX: m(a.torsoX, b.torsoX), torsoY: m(a.torsoY, b.torsoY),
    torsoZ: m(a.torsoZ, b.torsoZ),
    bob: m(a.bob, b.bob), sway: m(a.sway, b.sway), caida: m(a.caida, b.caida),
    giroL: m(a.giroL ?? 0, b.giroL ?? 0), giroLz: m(a.giroLz ?? 0, b.giroLz ?? 0),
    cadLz: m(a.cadLz ?? 0, b.cadLz ?? 0), cadRz: m(a.cadRz ?? 0, b.cadRz ?? 0),
    munR: m(a.munR ?? 0, b.munR ?? 0),
    cuelloX: b.cuelloX !== undefined ? m(a.cuelloX ?? 0, b.cuelloX) : a.cuelloX,
    hoja: b.hoja,
  };
}

export type FuncionEasing = (x: number) => number;

/** Una clave de un clip de pose por canales. */
export interface ClaveClip {
  /** Tiempo normalizado o absoluto, siempre monótono. */
  t: number;
  v: number;
  /** Nombre del easing del tramo que arranca en esta clave (por defecto `suave`). */
  e?: string;
}

/**
 * Evalúa un canal de clip por claves. Es la base para que el banco emita clips
 * con easing; F3a no cablea clips al `Rig` (deuda de F3b).
 */
export function evaluarClip(
  claves: readonly ClaveClip[],
  t: number,
  easing: FuncionEasing = (x) => x,
): number {
  if (claves.length === 0) return 0;
  if (t <= claves[0].t) return claves[0].v;
  const ultima = claves[claves.length - 1];
  if (t >= ultima.t) return ultima.v;
  for (let i = 1; i < claves.length; i++) {
    const b = claves[i];
    if (t > b.t) continue;
    const a = claves[i - 1];
    const tramo = b.t - a.t;
    const k = tramo > 0 ? (t - a.t) / tramo : 1;
    return a.v + (b.v - a.v) * easing(k);
  }
  return ultima.v;
}

/**
 * Muestrea un canal con easing POR CLAVE (el formato de los clips del banco:
 * `salida` del tramo que arranca en la clave). Es el muestreador único del
 * taller; `clip.js` adapta su formato a esta función.
 */
export function muestrearClaves(claves: readonly ClaveClip[], t: number): number {
  if (claves.length === 0) return 0;
  if (t <= claves[0].t) return claves[0].v;
  const ultima = claves[claves.length - 1];
  if (t >= ultima.t) return ultima.v;
  for (let i = 1; i < claves.length; i++) {
    const b = claves[i];
    if (t > b.t) continue;
    const a = claves[i - 1];
    const tramo = b.t - a.t;
    const u = tramo > 0 ? (t - a.t) / tramo : 1;
    if (!(u > 0)) return a.v;
    if (u >= 1) return b.v;
    const e = easingDe(a.e ?? 'suave')(u);
    if (e === 0) return a.v;
    if (e === 1) return b.v;
    return a.v + (b.v - a.v) * e;
  }
  return ultima.v;
}

/** Piezas visibles del equipo; el host traduce sus ranuras a estos booleanos. */
export interface EquipoVisible {
  casco: boolean; peto: boolean; escudo: boolean; arma: boolean;
  /** Sin indicarlo, la armadura del cuerpo va con el peto: son un juego. */
  hombros?: boolean; brazos?: boolean; faldon?: boolean; piernas?: boolean; mochila?: boolean;
}

/** Un personaje articulado. Las geometrías son compartidas: el rig es barato. */
export class Rig {
  readonly raiz = new THREE.Group();
  estado: EstadoPersonaje = 'idle';
  private proto: Proto;
  private joints: Joints;
  private material: THREE.MeshLambertMaterial;
  private t = 0;
  private fase = 0;
  private atk = 0;
  private variante = 0;
  private tCaida = 0;
  /** Hundimiento al tumbarse, medido una vez (ver `medirHundido`). */
  private hundido: number | null = null;
  private ultima: { x: number; z: number } | null = null;
  private giroY = 0;
  /** Giro de 360° del torbellino: progreso 0..1 y ángulo extra sobre el rumbo. */
  private girando = false;
  private tGiro = 0;
  private giroExtra = 0;
  /** Velocidad real de la entidad en celdas por segundo (se mide, no se supone). */
  private velocidad = 0;
  private dt = 0;
  private pose: Pose = { ...POSE_QUIETA };
  /** Qué lleva encima: decide si ataca con filo o con el puño, y cómo se defiende. */
  private equipo = { arma: true, escudo: false };
  /** Piezas de cada pie y sus cajas locales, para saber dónde tocan el suelo. */
  private pies: { grupo: THREE.Object3D; malla: THREE.Mesh }[] = [];
  /** Nodos del esqueleto por grupo, para introspección y pruebas. */
  private grupos = new Map<GrupoRig, THREE.Object3D>();

  private arma: THREE.Group;
  private cuerpo: THREE.Group;
  private pelvis: THREE.Group;
  private torso: THREE.Group;
  private cuello: THREE.Group;
  private cadL: THREE.Group; private cadR: THREE.Group;
  private rodL: THREE.Group; private rodR: THREE.Group;
  private tobL: THREE.Group; private tobR: THREE.Group;
  private homL: THREE.Group; private homR: THREE.Group;
  private codL: THREE.Group; private codR: THREE.Group;
  private vainaG: THREE.Group; private espaldaG: THREE.Group; private escudoG: THREE.Group;
  private clavePorte = '';

  constructor(proto: Proto, altoCeldas: number, joints: Joints = Z) {
    this.proto = proto;
    this.joints = joints;
    this.material = new THREE.MeshLambertMaterial({ vertexColors: true });
    this.raiz.scale.setScalar(altoCeldas / proto.altoMm);

    const mm = (v: number): number => v; // unidades de forja
    const grupo = (x: number, y: number, z: number, padre: THREE.Object3D): THREE.Group => {
      const g = new THREE.Group();
      g.position.set(x, y, z);
      padre.add(g);
      return g;
    };
    const montar = (padre: THREE.Object3D, clave: GrupoRig): void => {
      const geo = proto.grupos[clave];
      if (!geo) return;
      const malla = new THREE.Mesh(geo, this.material);
      malla.castShadow = true;
      malla.name = `rig:${clave}`;
      padre.add(malla);
      if (!this.grupos.has(clave)) this.grupos.set(clave, padre);
    };

    // cuerpo mueve el muñeco entero (subida y balanceo); la pelvis sostiene
    // piernas y columna; del torso cuelgan brazos y cabeza.
    this.cuerpo = grupo(0, 0, 0, this.raiz);
    this.pelvis = grupo(0, mm(this.joints.cadera), 0, this.cuerpo);
    montar(this.pelvis, 'pelvis');

    // El eje del tronco es la ESPINA (14,2), no la cintura estrecha (16,9).
    this.torso = grupo(0, -mm(this.joints.cadera - this.joints.espina), 0, this.pelvis);
    montar(this.torso, 'torso'); montar(this.torso, 'petoT');
    montar(this.torso, 'homT'); montar(this.torso, 'mochila');

    this.cuello = grupo(0, -mm(this.joints.espina - this.joints.cuello), 0, this.torso);
    montar(this.cuello, 'cuello'); montar(this.cuello, 'casco'); montar(this.cuello, 'pelo');

    this.espaldaG = grupo(0, 0, 0, this.torso);
    montar(this.espaldaG, 'espalda');

    this.vainaG = grupo(0, 0, 0, this.pelvis);
    montar(this.vainaG, 'vaina');

    this.cadL = grupo(-proto.caderaMm, 0, 0, this.pelvis);
    this.cadR = grupo(proto.caderaMm, 0, 0, this.pelvis);
    this.rodL = grupo(0, -mm(this.joints.cadera - this.joints.rodilla), 0, this.cadL);
    this.rodR = grupo(0, -mm(this.joints.cadera - this.joints.rodilla), 0, this.cadR);
    this.tobL = grupo(0, -mm(this.joints.rodilla - this.joints.tobillo), 0, this.rodL);
    this.tobR = grupo(0, -mm(this.joints.rodilla - this.joints.tobillo), 0, this.rodR);
    montar(this.cadL, 'cadL'); montar(this.cadR, 'cadR');
    montar(this.rodL, 'rodL'); montar(this.rodR, 'rodR');
    montar(this.tobL, 'tobL'); montar(this.tobR, 'tobR');
    // armadura de pierna: grupo propio, mismo hueso (se apaga por separado)
    montar(this.cadL, 'faldL'); montar(this.cadR, 'faldR');
    montar(this.rodL, 'grebL'); montar(this.rodR, 'grebR');
    montar(this.tobL, 'botL'); montar(this.tobR, 'botR');
    for (const g of [this.tobL, this.tobR]) {
      const malla = g.children.find((o): o is THREE.Mesh => (o as THREE.Mesh).isMesh === true);
      if (malla) { malla.geometry.computeBoundingBox(); this.pies.push({ grupo: g, malla }); }
    }

    this.homL = grupo(-proto.hombroMm, -mm(this.joints.espina - this.joints.hombro), 0, this.torso);
    this.homR = grupo(proto.hombroMm, -mm(this.joints.espina - this.joints.hombro), 0, this.torso);
    this.codL = grupo(0, -mm(this.joints.hombro - this.joints.codo), 0, this.homL);
    this.codR = grupo(0, -mm(this.joints.hombro - this.joints.codo), 0, this.homR);
    montar(this.homL, 'homL'); montar(this.homR, 'homR');
    montar(this.codL, 'codL'); montar(this.codR, 'codR');
    montar(this.codL, 'bracL'); montar(this.codR, 'bracR');
    montar(this.homL, 'homAL'); montar(this.homR, 'homAR');
    const munL = grupo(0, -mm(this.joints.codo - this.joints.muneca), 0, this.codL);
    const munR = grupo(0, -mm(this.joints.codo - this.joints.muneca), 0, this.codR);
    montar(munL, 'munL');
    montar(munL, 'guantL'); montar(munR, 'guantR');
    // El escudo va en un grupo propio para poder girarlo alrededor del antebrazo.
    this.escudoG = grupo(0, 0, 0, munL);
    montar(this.escudoG, 'escL');
    montar(munR, 'munR');
    // El arma cuelga del puño con su propio nodo: así se inclina hacia atrás y
    // la hoja no barre el suelo al andar.
    this.arma = grupo(0, 0, 0, munR);
    this.arma.rotation.x = 0.30;   // positiva = hoja hacia atrás
    montar(this.arma, 'armaR');
  }

  /** Nodo del esqueleto asociado a un grupo (o `null` si no se montó). */
  joint(grupo: GrupoRig): THREE.Object3D | null {
    return this.grupos.get(grupo) ?? null;
  }

  /** Copia de la pose actual, para inspección y pruebas. */
  poseActual(): Pose {
    return { ...this.pose };
  }

  /**
   * Aplica una pose de autoría tal cual: no avanza el reloj ni cambia el
   * estado. Es la puerta que usa el banco para pintar poses y clips.
   */
  setPose(p: Pose): void {
    this.pose = { ...p };
    this.aplicarPose(this.pose);
  }

  setEstado(estado: EstadoPersonaje): void {
    // El juego llama aquí en CADA fotograma: reiniciar el ataque sin comprobar
    // el cambio dejaba la animación clavada en el primer fotograma.
    if (estado === this.estado) return;
    const veniaDeCaido = this.estado === 'fallen';
    this.estado = estado;
    this.t = 0;
    this.atk = 0;
    this.tCaida = 0;
    if (estado === 'attacking') this.elegirVariante(this.equipo.arma ? 3 : 4);
    if (estado === 'defending') this.elegirVariante(2);
    if (veniaDeCaido && estado !== 'fallen') this.raiz.rotation.x = 0;
  }

  /** Mira hacia donde se mueve; si está quieto, mantiene la última orientación. */
  orientar(x: number, z: number): void {
    if (!this.ultima) { this.ultima = { x, z }; return; }
    const dx = x - this.ultima.x;
    const dz = z - this.ultima.z;
    const dist = Math.sqrt(dx * dx + dz * dz);
    if (dist > 1e-6) {
      this.giroY = Math.atan2(dx, dz);
      // Suavizado: el paso no debe latigar cuando el bucle va a saltos.
      const v = dist / Math.max(1e-3, this.dt);
      this.velocidad += (v - this.velocidad) * 0.35;
    } else {
      this.velocidad += (0 - this.velocidad) * 0.25;
    }
    this.ultima = { x, z };
    this.raiz.rotation.y = this.giroY + this.giroExtra;
  }

  /**
   * Torbellino: un golpe y un giro completo sobre el eje vertical. Se llama
   * cada fotograma mientras dura el efecto, así que arrancar es idempotente.
   */
  torbellino(): void {
    if (this.girando) return;
    this.girando = true;
    this.tGiro = 0;
    this.giroExtra = 0;
    // Reinicia el ataque aunque el personaje ya estuviera atacando.
    this.estado = 'attacking';
    this.t = 0;
    this.atk = 0;
    this.elegirVariante(this.equipo.arma ? 3 : 4);
  }

  /** Avanza la animación. Las poses se mezclan: nunca hay un salto seco. */
  update(dt: number): void {
    this.t += dt;
    this.dt = dt;
    const S = this.estado;
    // La cadencia sale de la zancada, no de un número elegido a ojo.
    if (S === 'walking') this.fase += dt * acotar((Math.PI * this.velocidad) / ZANCADA, 3.2, 21.0);
    // El juego marca el ataque 500 ms: la animación debe caber en esa ventana.
    if (S === 'attacking') this.atk = Math.min(1, this.atk + dt / 0.55);
    if (S === 'fallen') this.tCaida = Math.min(1, this.tCaida + dt / 0.55);

    // La caída gira la raíz entera; el resto se mezcla como cualquier pose.
    if (S === 'fallen') {
      const a = easeOutCubic(this.tCaida);
      this.raiz.rotation.x = -Math.PI * 0.5 * a;
      if (this.hundido === null) this.hundido = this.medirHundido();
      this.raiz.position.y += this.hundido * a;
    } else {
      this.raiz.rotation.x += (0 - this.raiz.rotation.x) * Math.min(1, dt / 0.12);
    }

    // Torbellino: 360° en el mismo tiempo que dura el efecto (0,8 s).
    if (this.girando) {
      this.tGiro = Math.min(1, this.tGiro + dt / DURACION_TORBELLINO);
      const t = this.tGiro;
      this.giroExtra = Math.PI * 2 * (t * t * (3 - 2 * t)); // entra y sale suave
      if (this.tGiro >= 1) {
        this.girando = false;
        this.giroExtra = 0;   // 2π ≡ 0: no hay salto al terminar
      }
      this.raiz.rotation.y = this.giroY + this.giroExtra;
    }

    const objetivo = this.poseObjetivo();
    const k = Math.min(1, dt / 0.085);
    this.pose = mezclarPose(this.pose, objetivo, k);
    this.aplicarPose(this.pose);
    if (S !== 'fallen') this.apoyarEnSuelo();
  }

  /**
   * Sin IK el pie es rígido: al girar el tobillo la puntera se hunde hasta un
   * 4 % de la altura. Se mide el punto más bajo de los dos pies y se sube el
   * cuerpo lo justo para que el que apoya quede a ras de suelo.
   */
  /**
   * Deja los pies en el suelo tras una pose de autoría. La llama el banco tras
   * `setPose`; el juego la usa dentro de `update`.
   */
  apoyarEnSuelo(): void {
    if (!this.pies.length) return;
    this.raiz.updateMatrixWorld(true);
    const v = new THREE.Vector3();
    let bajo = Infinity;
    for (const { grupo, malla } of this.pies) {
      const caja = malla.geometry.boundingBox;
      if (!caja) continue;
      for (let i = 0; i < 8; i++) {
        v.set(
          i & 1 ? caja.max.x : caja.min.x,
          i & 2 ? caja.max.y : caja.min.y,
          i & 4 ? caja.max.z : caja.min.z,
        );
        grupo.localToWorld(v);
        if (v.y < bajo) bajo = v.y;
      }
    }
    // `bajo` viene en unidades de mundo y `cuerpo` está escalado por la raíz.
    if (Number.isFinite(bajo)) this.cuerpo.position.y -= bajo / this.raiz.scale.y;
  }

  /**
   * Cuánto se hunde el cuerpo al tumbarse. Se mide UNA vez y se guarda:
   * midiéndolo en cada fotograma la corrección se realimentaba.
   */
  private medirHundido(): number {
    const antes = this.raiz.rotation.x;
    this.raiz.rotation.x = -Math.PI * 0.5;
    this.raiz.updateMatrixWorld(true);
    const v = new THREE.Vector3();
    let bajo = Infinity;
    this.cuerpo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const geo = o.geometry;
      if (!geo.boundingBox) geo.computeBoundingBox();
      const caja = geo.boundingBox;
      if (!caja) return;
      for (let i = 0; i < 8; i++) {
        v.set(
          i & 1 ? caja.max.x : caja.min.x,
          i & 2 ? caja.max.y : caja.min.y,
          i & 4 ? caja.max.z : caja.min.z,
        );
        o.localToWorld(v);
        if (v.y < bajo) bajo = v.y;
      }
    });
    this.raiz.rotation.x = antes;
    this.raiz.updateMatrixWorld(true);
    if (!Number.isFinite(bajo)) return 0;
    return Math.max(0, -bajo - this.raiz.position.y);
  }

  /** Pose que pide el estado actual, ya con su tiempo interno. */
  private poseObjetivo(): Pose {
    switch (this.estado) {
      case 'walking': return this.poseAndar();
      case 'attacking': return this.poseAtacar();
      case 'defending': return this.poseDefender();
      case 'fallen': return this.poseCaido();
      default: return this.poseQuieto();
    }
  }

  /**
   * Ciclo de andar: contacto, apoyo, empuje y vuelo. Cada pierna va media
   * fase por detrás de la otra, la rodilla flexiona en el vuelo, el pie rueda
   * de talón a puntera y el cuerpo sube dos veces por zancada.
   */
  private poseAndar(): Pose {
    const f = this.fase;
    const pierna = (theta: number): { cad: number; rod: number; tob: number } => {
      const cad = 0.44 * Math.sin(theta);
      const vuelo = Math.max(0, -Math.cos(theta));
      const rod = 0.10 + 1.05 * vuelo * vuelo;
      const tob = -0.22 + 0.34 * Math.max(0, Math.sin(theta - 0.5));
      return { cad, rod, tob };
    };
    const izq = pierna(f);
    const der = pierna(f + Math.PI);
    const dosFases = Math.cos(2 * f);
    return {
      cadL: izq.cad, cadR: der.cad,
      rodL: izq.rod, rodR: der.rod,
      tobL: izq.tob, tobR: der.tob,
      homLx: -0.55 * Math.sin(f), homLz: -0.30,
      homRx: -0.32 + 0.16 * Math.sin(f), homRz: 0.26,
      codL: -0.34 - 0.30 * Math.max(0, Math.sin(f)),
      codR: -0.88 - 0.14 * Math.max(0, -Math.sin(f)),
      torsoX: 0.05, torsoY: -0.09 * Math.sin(f), torsoZ: 0.02 * dosFases,
      bob: -0.80 * Math.abs(Math.sin(f)),
      sway: 0.30 * Math.sin(f),
      caida: 0,
    };
  }

  /**
   * El ataque depende del arma y rota entre variantes: con filo, tajo vertical,
   * tajo lateral y estocada; sin nada, jab, cruzado, gancho y patada. La
   * variante se elige al EMPEZAR el golpe, no cada fotograma.
   */
  private poseAtacar(): Pose {
    const vs = this.equipo.arma
      ? [this.poseTajo, this.poseTajoLateral, this.poseEstocada]
      : [this.poseJab, this.posePunetazo, this.poseGancho, this.posePatada];
    return vs[this.variante % vs.length].call(this);
  }

  /** Nombre de la variante en curso, para el banco de pruebas. */
  nombreVariante(): string {
    const arma = this.equipo.arma ? ['tajo', 'lateral', 'estocada']
                                  : ['jab', 'cruzado', 'gancho', 'patada'];
    const def = this.equipo.escudo ? ['escudo', 'escudo-alto'] : ['guardia', 'esquiva'];
    if (this.estado === 'attacking') return arma[this.variante % arma.length];
    if (this.estado === 'defending') return def[this.variante % def.length];
    return this.estado;
  }

  /**
   * Elige una variante distinta de la anterior, en ciclo. Es determinista a
   * propósito: la misma secuencia de estados produce siempre las mismas
   * matrices (nada de Math.random en el runtime).
   */
  private elegirVariante(n: number): void {
    if (n < 2) { this.variante = 0; return; }
    this.variante = (this.variante + 1) % n;
  }

  /**
   * Tajo: sube el arma por encima de la cabeza, golpea hacia delante y abajo y
   * acaba con el brazo EXTENDIDO, no colgando.
   */
  private poseTajo(): Pose {
    const a = this.atk;
    const arriba = easeOutCubic(Math.min(1, a / 0.30));
    const golpe = a > 0.30 ? easeInQuad(Math.min(1, (a - 0.30) / 0.14)) : 0;
    const vuelve = a > 0.52 ? easeOutCubic(Math.min(1, (a - 0.52) / 0.28)) : 0;
    const peso = 1 - vuelve;                    // vuelve ENTERO al reposo
    const alza = arriba * (1 - golpe);           // mano arriba y abierta
    return {
      cadL: 0.10 * alza - 0.26 * golpe, cadR: -0.08 * alza + 0.16 * golpe,
      rodL: 0.14 * alza + 0.26 * golpe, rodR: 0.10 * alza,
      tobL: 0.04 * alza, tobR: 0.03 * alza,
      homRx: (-2.10 * alza - 1.05 * golpe) * peso,
      homRz: (0.18 + 0.58 * alza - 0.62 * golpe) * peso,
      codR: (-1.75 * alza - 0.30 * golpe) * peso,
      homLx: (0.14 * alza - 0.24 * golpe) * peso, homLz: -0.34,
      codL: -0.90,
      torsoX: (-0.12 * alza + 0.26 * golpe) * peso,
      torsoY: (-0.26 * alza + 0.52 * golpe) * peso,
      torsoZ: 0.05 * golpe,
      bob: -0.20 * golpe, sway: -0.14 * golpe, caida: 0,
      munR: 0.16 - 0.76 * golpe * peso,
    };
  }

  /**
   * Tajo lateral: la hoja viaja en horizontal, de fuera adentro, a la altura
   * del pecho. El hombro barre y el pecho gira con él.
   */
  private poseTajoLateral(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.26));
    const golpe = a > 0.26 ? easeInQuad(Math.min(1, (a - 0.26) / 0.14)) : 0;
    const vuelve = a > 0.50 ? easeOutCubic(Math.min(1, (a - 0.50) / 0.30)) : 0;
    const peso = 1 - vuelve;
    const atras = carga * (1 - golpe);
    return {
      cadL: 0.10 * atras - 0.18 * golpe, cadR: -0.08 * atras + 0.14 * golpe,
      rodL: 0.14 * atras + 0.20 * golpe, rodR: 0.10 * atras,
      tobL: 0.04 * atras, tobR: 0.03 * atras,
      homRx: (-1.10 * atras - 1.25 * golpe) * peso,
      homRz: (1.45 * atras - 1.05 * golpe) * peso,
      codR: (-1.05 * atras - 0.25 * golpe) * peso,
      homLx: (0.20 * atras - 0.30 * golpe) * peso, homLz: -0.30,
      codL: -0.70,
      torsoX: (-0.06 * atras + 0.10 * golpe) * peso,
      torsoY: (-0.40 * atras + 0.62 * golpe) * peso,
      torsoZ: 0.05 * golpe,
      bob: -0.14 * golpe, sway: -0.10 * golpe, caida: 0,
      munR: 0.20 * atras - 0.45 * golpe,
    };
  }

  /**
   * Estocada: la hoja sale en línea con el brazo y la pierna izquierda
   * adelanta. El codo pasa de doblado a extendido.
   */
  private poseEstocada(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.30));
    const golpe = a > 0.30 ? easeInQuad(Math.min(1, (a - 0.30) / 0.12)) : 0;
    const vuelve = a > 0.50 ? easeOutCubic(Math.min(1, (a - 0.50) / 0.30)) : 0;
    const peso = 1 - vuelve;
    const atras = carga * (1 - golpe);
    return {
      cadL: -0.55 * golpe - 0.10 * atras, cadR: 0.28 * golpe,
      rodL: 0.10 * atras + 0.34 * golpe, rodR: 0.18 * golpe,
      tobL: 0.10 * golpe, tobR: 0.16 * golpe,
      homRx: (-0.55 * atras - 1.55 * golpe) * peso,
      homRz: (0.10 + 0.10 * atras) * peso,
      codR: -1.85 * atras * peso,
      homLx: (0.30 * atras - 0.40 * golpe) * peso, homLz: -0.45,
      codL: -1.30 + 0.30 * golpe,
      torsoX: (-0.10 * atras + 0.22 * golpe) * peso,
      torsoY: (-0.25 * atras + 0.30 * golpe) * peso,
      torsoZ: 0,
      bob: -0.10 * golpe, sway: 0, caida: 0,
      munR: 0.20 - 0.80 * golpe,
    };
  }

  /** Jab: la izquierda sale recta y rapidísima; la derecha no se mueve de la cara. */
  private poseJab(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.16));
    const golpe = a > 0.16 ? easeInQuad(Math.min(1, (a - 0.16) / 0.12)) : 0;
    const vuelve = a > 0.42 ? easeOutCubic(Math.min(1, (a - 0.42) / 0.36)) : 0;
    const peso = 1 - vuelve;
    const atras = carga * (1 - golpe);
    return {
      cadL: 0.06 * carga - 0.16 * golpe, cadR: -0.05 * carga + 0.10 * golpe,
      rodL: 0.14 * carga + 0.14 * golpe, rodR: 0.12 * carga,
      tobL: 0.04 * carga, tobR: 0.04 * carga,
      homLx: (-1.10 * atras - 1.60 * golpe) * peso, homLz: -0.30,
      codL: -1.95 * atras * peso,
      homRx: (-0.75 - 0.10 * golpe) * peso, homRz: 0.30,
      codR: -2.10 * peso,
      torsoX: (0.05 * carga + 0.10 * golpe) * peso,
      torsoY: (0.20 * atras - 0.30 * golpe) * peso,
      torsoZ: 0.03 * golpe,
      bob: -0.10 * golpe, sway: 0.04 * golpe, caida: 0, munR: 0.20,
    };
  }

  /** Gancho: el codo a la altura del hombro y el puño entra de fuera adentro. */
  private poseGancho(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.22));
    const golpe = a > 0.22 ? easeInQuad(Math.min(1, (a - 0.22) / 0.14)) : 0;
    const vuelve = a > 0.46 ? easeOutCubic(Math.min(1, (a - 0.46) / 0.34)) : 0;
    const peso = 1 - vuelve;
    const atras = carga * (1 - golpe);
    return {
      cadL: 0.08 * carga - 0.10 * golpe, cadR: -0.08 * carga + 0.16 * golpe,
      rodL: 0.16 * carga + 0.10 * golpe, rodR: 0.14 * carga,
      tobL: 0.05 * carga, tobR: 0.06 * carga,
      homLx: (-0.90 * atras - 1.05 * golpe) * peso,
      homLz: (-1.05 * atras - 0.25 * golpe) * peso,
      codL: -1.45 * peso,
      homRx: (-0.80 - 0.10 * golpe) * peso, homRz: 0.28,
      codR: -2.05 * peso,
      torsoX: (0.06 * carga + 0.06 * golpe) * peso,
      torsoY: (0.30 * atras - 0.55 * golpe) * peso,
      torsoZ: 0.05 * golpe,
      bob: -0.12 * golpe, sway: 0.05 * golpe, caida: 0, munR: 0.25,
    };
  }

  /**
   * Patada frontal derecha: la rodilla sube doblada y luego la pierna se
   * extiende. El tronco se echa atrás para no caerse y los brazos se abren.
   */
  private posePatada(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.26));
    const golpe = a > 0.26 ? easeInQuad(Math.min(1, (a - 0.26) / 0.14)) : 0;
    const vuelve = a > 0.52 ? easeOutCubic(Math.min(1, (a - 0.52) / 0.30)) : 0;
    const peso = 1 - vuelve;
    const sube = Math.min(1, carga + 0.6 * golpe) * peso;
    return {
      cadL: 0.10 * sube, rodL: 0.30 * sube, tobL: 0.10 * sube,
      cadR: -1.40 * sube, rodR: 1.15 * sube * (1 - 1.00 * golpe), tobR: -0.20 * golpe,
      homRx: 0.30 * sube, homRz: (0.45 + 0.40 * sube) * peso, codR: -0.75 * peso,
      homLx: (-0.95 * sube) * peso, homLz: -0.75 * peso, codL: -0.90 * peso,
      torsoX: -0.30 * sube * peso, torsoY: 0.10 * sube * peso, torsoZ: 0,
      bob: -0.05 * sube, sway: -0.06 * sube, caida: 0, hoja: -0.05,
    };
  }

  private posePunetazo(): Pose {
    const a = this.atk;
    const carga = easeOutCubic(Math.min(1, a / 0.22));
    const golpe = a > 0.22 ? easeInQuad(Math.min(1, (a - 0.22) / 0.14)) : 0;
    const vuelve = a > 0.48 ? easeOutCubic(Math.min(1, (a - 0.48) / 0.40)) : 0;
    const peso = 1 - 0.5 * vuelve;
    const atras = carga * (1 - golpe);
    return {
      cadL: 0.10 * carga - 0.26 * golpe, cadR: -0.10 * carga + 0.16 * golpe,
      rodL: 0.18 * carga + 0.22 * golpe, rodR: 0.12 * carga,
      tobL: 0.04 * carga, tobR: 0.04 * carga,
      homRx: (-0.95 * atras - 1.55 * golpe) * peso,
      homRz: (0.20 - 0.26 * golpe) * peso,
      // del codo doblado (-2,0) al extendido (0), no más allá.
      codR: (-2.00 * carga + 2.00 * golpe) * peso,
      homLx: (-0.55 * carga - 0.25 * golpe) * peso, homLz: -0.40,
      codL: -1.95 * carga - 0.30,
      torsoX: (0.10 * carga + 0.16 * golpe) * peso,
      torsoY: (0.26 * atras - 0.44 * golpe) * peso,
      torsoZ: 0.04 * golpe,
      bob: -0.18 * golpe, sway: -0.14 * golpe, caida: 0,
    };
  }

  /**
   * Defensa: con escudo, al costado o en alto; sin escudo, guardia de
   * antebrazos o esquiva echándose atrás.
   */
  private poseDefender(): Pose {
    const vs = this.equipo.escudo
      ? [this.poseBloqueoEscudo, this.poseBloqueoAlto]
      : [this.poseGuardiaBrazos, this.poseEsquiva];
    return vs[this.variante % vs.length].call(this);
  }

  /** Escudo al frente, el arma atrás lista para contestar. */
  private poseBloqueoEscudo(): Pose {
    const r = Math.sin(this.t * 1.5);
    return {
      cadL: 0.22, cadR: -0.14, rodL: 0.34, rodR: 0.14, tobL: 0.12, tobR: 0.04,
      homLx: -1.10 - 0.03 * r, homLz: 0.55, giroL: 5.32, giroLz: 0.76,
      homRx: -0.35, homRz: 0.26,
      codL: -1.45, codR: -0.90,
      torsoX: 0.14, torsoY: -0.20, torsoZ: 0.02 * r,
      bob: -0.45 + 0.02 * r, sway: -0.12, caida: 0, hoja: -0.05,
    };
  }

  /** Escudo en alto: bloquea el golpe que baja, con el brazo casi recto. */
  private poseBloqueoAlto(): Pose {
    const r = Math.sin(this.t * 1.5);
    return {
      cadL: 0.18, cadR: -0.10, rodL: 0.30, rodR: 0.16, tobL: 0.10, tobR: 0.05,
      homLx: -2.15 - 0.03 * r, homLz: 0.45, giroL: -1.18, giroLz: 0.44,
      codL: -0.55,
      homRx: -0.40, homRz: 0.30, codR: -0.95,
      torsoX: 0.10, torsoY: -0.16, torsoZ: 0.02 * r,
      bob: -0.40 + 0.02 * r, sway: -0.10, caida: 0, hoja: -0.05,
    };
  }

  /** Esquiva: se echa atrás y saca la cadera de la línea del golpe. */
  private poseEsquiva(): Pose {
    const r = Math.sin(this.t * 1.8);
    return {
      cadL: 0.34, cadR: -0.22, rodL: 0.42, rodR: 0.26, tobL: 0.16, tobR: 0.10,
      homLx: -0.55, homLz: -0.45, codL: -1.85,
      homRx: -0.45, homRz: 0.35, codR: -1.95,
      torsoX: -0.30 + 0.02 * r, torsoY: -0.12, torsoZ: 0.10,
      bob: -0.55, sway: -0.16, caida: 0, hoja: -0.05,
    };
  }

  /** Sin escudo: los dos antebrazos delante de la cara, codos cerrados. */
  private poseGuardiaBrazos(): Pose {
    const r = Math.sin(this.t * 1.7);
    return {
      cadL: 0.20, cadR: -0.12, rodL: 0.36, rodR: 0.22, tobL: 0.12, tobR: 0.06,
      homLx: -1.20 - 0.03 * r, homLz: -0.34,
      homRx: -1.05 - 0.03 * r, homRz: 0.30,
      codL: -2.05, codR: -2.05,
      torsoX: 0.18, torsoY: -0.06, torsoZ: 0.02 * r,
      bob: -0.60 + 0.02 * r, sway: -0.06, caida: 0, hoja: -0.05,
    };
  }

  /** Quieto: respiración y un balanceo mínimo, para que no parezca una estatua. */
  private poseQuieto(): Pose {
    const respira = Math.sin(this.t * 1.9);
    return {
      cadL: 0.04, cadR: -0.03, rodL: 0.06, rodR: 0.04, tobL: 0, tobR: 0,
      homLx: 0.04 * respira, homLz: -0.30,
      homRx: -0.06 + 0.03 * respira, homRz: 0.16,
      codL: -0.42, codR: -0.55,
      torsoX: 0.02 * respira, torsoY: 0.02 * Math.sin(this.t * 0.7), torsoZ: 0,
      bob: 0.05 * respira, sway: 0.02 * respira, caida: 0,
    };
  }

  /** Tendido: brazos abiertos y piernas sueltas. */
  private poseCaido(): Pose {
    return {
      cadL: 0.16, cadR: -0.12, rodL: 0.30, rodR: 0.16, tobL: 0.10, tobR: 0.06,
      homLx: 0.20, homLz: -1.00, homRx: 0.20, homRz: 1.00,
      codL: -0.45, codR: -0.45,
      torsoX: 0, torsoY: 0, torsoZ: 0, bob: 0, sway: 0, caida: 0,
    };
  }

  private aplicarPose(p: Pose): void {
    this.cadL.rotation.set(p.cadL, 0, p.cadLz ?? 0);
    this.cadR.rotation.set(p.cadR, 0, p.cadRz ?? 0);
    // La rodilla dobla hacia atrás: en este modelo eso es rotación POSITIVA.
    this.rodL.rotation.x = p.rodL;
    this.rodR.rotation.x = p.rodR;
    this.tobL.rotation.x = p.tobL;
    this.tobR.rotation.x = p.tobR;
    this.homL.rotation.set(p.homLx, 0, p.homLz);
    this.homR.rotation.set(p.homRx, 0, p.homRz);
    if (this.escudoG) this.escudoG.rotation.set(0, p.giroL ?? 0, p.giroLz ?? 0);
    this.codL.rotation.x = p.codL;
    this.codR.rotation.x = p.codR;
    // Muñeca: si la pose fija un ángulo de hoja en el mundo, se despeja el giro.
    this.actualizarPorte();
    this.arma.rotation.x = p.hoja !== undefined
      ? p.hoja - (p.homRx + p.codR)
      : 0.30 + (p.munR ?? MUNECA_ARMA);
    this.torso.rotation.set(p.torsoX, p.torsoY, p.torsoZ);
    // La cabeza se queda quieta mientras el pecho se inclina.
    this.cuello.rotation.x = p.cuelloX ?? -p.torsoX * 0.55;
    // La cadera gira al revés que el pecho: es lo que hace natural el braceo.
    this.pelvis.rotation.y = -p.torsoY;
    // Subida y balanceo mueven el muñeco entero, no solo el tronco.
    this.cuerpo.position.y = p.bob;
    this.cuerpo.position.x = p.sway;
  }

  /**
   * Qué se ve y qué no, según estado y equipo. Se recalcula solo cuando cambia
   * algo (estado o equipo), no por fotograma.
   */
  private actualizarPorte(): void {
    const clave = `${this.estado}|${this.equipo.arma}|${this.equipo.escudo}`;
    if (clave === this.clavePorte) return;
    this.clavePorte = clave;
    const peleando = this.estado === 'attacking' || this.estado === 'defending';
    this.arma.visible = this.equipo.arma && peleando;
    if (this.vainaG) this.vainaG.visible = this.equipo.arma && !peleando;
    if (this.espaldaG) this.espaldaG.visible = this.equipo.escudo && !peleando;
    // el escudo del brazo lo enciende aplicarEquipo; aquí solo se apaga fuera
    // del combate
    const geo = this.proto.grupos['escL'];
    if (geo) this.raiz.traverse((o) => {
      const malla = o as THREE.Mesh;
      if (malla.isMesh && malla.geometry === geo) malla.visible = this.equipo.escudo && peleando;
    });
  }

  /** Enciende o apaga el equipo por piezas. */
  aplicarEquipo(equipo: EquipoVisible): void {
    const deCuerpo = equipo.peto;
    const visibilidad: Array<[GrupoRig, boolean]> = [
      ['casco', equipo.casco], ['petoT', equipo.peto], ['pelo', !equipo.casco],
      ['escL', equipo.escudo], ['armaR', equipo.arma],
      ['homT', equipo.hombros ?? deCuerpo],
      ['bracL', equipo.brazos ?? deCuerpo], ['bracR', equipo.brazos ?? deCuerpo],
      ['homAL', equipo.brazos ?? deCuerpo], ['homAR', equipo.brazos ?? deCuerpo],
      ['guantL', equipo.brazos ?? deCuerpo], ['guantR', equipo.brazos ?? deCuerpo],
      ['faldL', equipo.faldon ?? deCuerpo], ['faldR', equipo.faldon ?? deCuerpo],
      ['grebL', equipo.piernas ?? deCuerpo], ['grebR', equipo.piernas ?? deCuerpo],
      ['botL', equipo.piernas ?? deCuerpo], ['botR', equipo.piernas ?? deCuerpo],
      ['mochila', equipo.mochila ?? false],
    ];
    // La pose depende del equipo, no solo la visibilidad: puño o filo, escudo
    // o antebrazos.
    this.equipo = { arma: equipo.arma, escudo: equipo.escudo };
    for (const [clave, visible] of visibilidad) {
      const geo = this.proto.grupos[clave];
      if (!geo) continue;
      this.raiz.traverse((o) => {
        const malla = o as THREE.Mesh;
        if (malla.isMesh && malla.geometry === geo) malla.visible = visible;
      });
    }
  }

  dispose(): void {
    this.material.dispose();
  }
}
