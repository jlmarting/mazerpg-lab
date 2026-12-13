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
export type GrupoRig = 'pelvis' | 'torso' | 'cuello' | 'casco' | 'petoT' | 'escL' | 'armaR' | 'vaina' | 'espalda' | 'cadL' | 'cadR' | 'rodL' | 'rodR' | 'tobL' | 'tobR' | 'homL' | 'homR' | 'codL' | 'codR' | 'munL' | 'munR' | 'pelo' | 'homT' | 'homAL' | 'homAR' | 'guantL' | 'guantR' | 'bracL' | 'bracR' | 'faldL' | 'faldR' | 'grebL' | 'grebR' | 'botL' | 'botR' | 'mochila';
/** Articulaciones que el rig necesita, en unidades de forja. */
export interface Joints {
    tobillo: number;
    rodilla: number;
    cadera: number;
    espina: number;
    cintura: number;
    codo: number;
    hombro: number;
    muneca: number;
    cuello: number;
}
/** Alturas de las articulaciones, en unidades de forja (respaldo humano). */
export declare const Z: Joints;
export interface EsqueletoClase {
    /** Ruta del GLB del cuerpo; la resuelve el host, no el runtime. */
    readonly url: string;
    /** `hombro_x = hombros × 0,96` en la forja. */
    readonly hombroX: number;
    /** `cadera_x = cadera × 0,60` en la forja. */
    readonly caderaX: number;
    /** Variantes de rostro que se quedan; las que no se declaran no filtran nada. */
    readonly variantes: {
        pelo: string;
        nariz?: string;
        boca?: string;
    };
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
export type FusionarGeometrias = (geometrias: THREE.BufferGeometry[], useGroups?: boolean) => THREE.BufferGeometry | null;
/** Colores del avatar, tal cual los guarda el host. */
export interface ZonasTinte {
    piel: string;
    pelo: string;
    torso: string;
    piernas: string;
}
/** Nombre del nodo del GLB → grupo del rig. `null` = no se dibuja. */
export declare function grupoDeNodo(nombre: string, variantes?: EsqueletoClase['variantes']): GrupoRig | null;
/**
 * Material del GLB → zona del avatar. El equipo (acero, cuero, oro) no se
 * pinta: es del modelo, no del jugador.
 */
export declare function zonaDeMaterial(nombre: string): ZonaColor | null;
/** Origen del pivote en mm: la X la pone el esqueleto, la Y la altura del grupo. */
export declare function pivoteDe(grupo: GrupoRig, proto: Pick<Proto, 'hombroMm' | 'caderaMm'>, joints?: Joints): [number, number, number];
/** Todos los grupos del rig, en el orden en que se montan. */
export declare const GRUPOS: readonly GrupoRig[];
/** Informe de piezas que el proto no puede montar; lo enseña el host. */
export interface InformePiezas {
    /** Nombres que no mapean a ningún grupo. */
    sinGrupo: string[];
    /** Nombres que solo se descartan por no ser la variante pedida. */
    porVariante: string[];
    /** Grupos del rig sin geometría en este modelo. */
    gruposVacios: GrupoRig[];
}
/**
 * Qué piezas no se pueden montar y qué grupos quedan vacíos. No fusiona ni
 * toca la escena (excepto actualizar matrices). Lo usa `fusionarModelo` para
 * avisar y el host para enseñar el informe.
 */
export declare function inspeccionarPiezas(raiz: THREE.Object3D | readonly THREE.Object3D[], esq: EsqueletoClase): InformePiezas;
/**
 * Fusiona una o varias escenas (la primera es el cuerpo y fija las medidas) en
 * un puñado de mallas, cada una relativa a su pivote.
 */
export declare function fusionarModelo(raiz: THREE.Object3D | readonly THREE.Object3D[], esq: EsqueletoClase, fusionar: FusionarGeometrias): Proto;
/**
 * Copia el proto pintando las zonas del avatar. El host decide si cachea el
 * resultado por paleta: dos personajes con el mismo aspecto comparten proto.
 */
export declare function tintar(proto: Proto, colores: ZonasTinte): Proto;
/** Una pose completa del esqueleto: ángulos en radianes y desplazamientos en unidades de forja. */
export interface Pose {
    cadL: number;
    cadR: number;
    rodL: number;
    rodR: number;
    tobL: number;
    tobR: number;
    homLx: number;
    homLz: number;
    homRx: number;
    homRz: number;
    /**
     * Giro del ESCUDO alrededor del antebrazo (no del brazo). Va montado en la
     * cara externa del antebrazo, así que al llevarlo su cara mira al costado;
     * para cubrir el torso hay que girarlo 90° sobre el eje del antebrazo.
     */
    giroL?: number;
    /** Segundo eje del giro del escudo (plano vertical). Medido junto con giroL. */
    giroLz?: number;
    codL: number;
    codR: number;
    torsoX: number;
    torsoY: number;
    torsoZ: number;
    bob: number;
    sway: number;
    caida: number;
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
export declare function easeOutCubic(x: number): number;
export declare function easeInQuad(x: number): number;
/** Smoothstep: la curva por defecto de los clips del banco. */
export declare function easeSuave(x: number): number;
/** Easing por nombre, el vocabulario que usan los clips de autoría. */
export declare const EASINGS: {
    readonly lineal: (x: number) => number;
    readonly suave: typeof easeSuave;
    readonly entrada: typeof easeInQuad;
    readonly salida: (x: number) => number;
};
export type NombreEasing = keyof typeof EASINGS;
/** Easing por nombre; `linear` es alias de `lineal` y lo desconocido cae a `suave`. */
export declare function easingDe(nombre: string): FuncionEasing;
/** Interpola dos poses. Los canales opcionales se mezclan como 0 si faltan. */
export declare function mezclarPose(a: Pose, b: Pose, k: number): Pose;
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
export declare function evaluarClip(claves: readonly ClaveClip[], t: number, easing?: FuncionEasing): number;
/**
 * Muestrea un canal con easing POR CLAVE (el formato de los clips del banco:
 * `salida` del tramo que arranca en la clave). Es el muestreador único del
 * taller; `clip.js` adapta su formato a esta función.
 */
export declare function muestrearClaves(claves: readonly ClaveClip[], t: number): number;
/** Piezas visibles del equipo; el host traduce sus ranuras a estos booleanos. */
export interface EquipoVisible {
    casco: boolean;
    peto: boolean;
    escudo: boolean;
    arma: boolean;
    /** Sin indicarlo, la armadura del cuerpo va con el peto: son un juego. */
    hombros?: boolean;
    brazos?: boolean;
    faldon?: boolean;
    piernas?: boolean;
    mochila?: boolean;
}
/** Un personaje articulado. Las geometrías son compartidas: el rig es barato. */
export declare class Rig {
    readonly raiz: THREE.Group<THREE.Object3DEventMap>;
    estado: EstadoPersonaje;
    private proto;
    private joints;
    private material;
    private t;
    private fase;
    private atk;
    private variante;
    private tCaida;
    /** Hundimiento al tumbarse, medido una vez (ver `medirHundido`). */
    private hundido;
    private ultima;
    private giroY;
    /** Giro de 360° del torbellino: progreso 0..1 y ángulo extra sobre el rumbo. */
    private girando;
    private tGiro;
    private giroExtra;
    /** Velocidad real de la entidad en celdas por segundo (se mide, no se supone). */
    private velocidad;
    private dt;
    private pose;
    /** Qué lleva encima: decide si ataca con filo o con el puño, y cómo se defiende. */
    private equipo;
    /** Piezas de cada pie y sus cajas locales, para saber dónde tocan el suelo. */
    private pies;
    /** Nodos del esqueleto por grupo, para introspección y pruebas. */
    private grupos;
    private arma;
    private cuerpo;
    private pelvis;
    private torso;
    private cuello;
    private cadL;
    private cadR;
    private rodL;
    private rodR;
    private tobL;
    private tobR;
    private homL;
    private homR;
    private codL;
    private codR;
    private vainaG;
    private espaldaG;
    private escudoG;
    private clavePorte;
    constructor(proto: Proto, altoCeldas: number, joints?: Joints);
    /** Nodo del esqueleto asociado a un grupo (o `null` si no se montó). */
    joint(grupo: GrupoRig): THREE.Object3D | null;
    /** Copia de la pose actual, para inspección y pruebas. */
    poseActual(): Pose;
    /**
     * Aplica una pose de autoría tal cual: no avanza el reloj ni cambia el
     * estado. Es la puerta que usa el banco para pintar poses y clips.
     */
    setPose(p: Pose): void;
    setEstado(estado: EstadoPersonaje): void;
    /** Mira hacia donde se mueve; si está quieto, mantiene la última orientación. */
    orientar(x: number, z: number): void;
    /**
     * Torbellino: un golpe y un giro completo sobre el eje vertical. Se llama
     * cada fotograma mientras dura el efecto, así que arrancar es idempotente.
     */
    torbellino(): void;
    /** Avanza la animación. Las poses se mezclan: nunca hay un salto seco. */
    update(dt: number): void;
    /**
     * Sin IK el pie es rígido: al girar el tobillo la puntera se hunde hasta un
     * 4 % de la altura. Se mide el punto más bajo de los dos pies y se sube el
     * cuerpo lo justo para que el que apoya quede a ras de suelo.
     */
    /**
     * Deja los pies en el suelo tras una pose de autoría. La llama el banco tras
     * `setPose`; el juego la usa dentro de `update`.
     */
    apoyarEnSuelo(): void;
    /**
     * Cuánto se hunde el cuerpo al tumbarse. Se mide UNA vez y se guarda:
     * midiéndolo en cada fotograma la corrección se realimentaba.
     */
    private medirHundido;
    /** Pose que pide el estado actual, ya con su tiempo interno. */
    private poseObjetivo;
    /**
     * Ciclo de andar: contacto, apoyo, empuje y vuelo. Cada pierna va media
     * fase por detrás de la otra, la rodilla flexiona en el vuelo, el pie rueda
     * de talón a puntera y el cuerpo sube dos veces por zancada.
     */
    private poseAndar;
    /**
     * El ataque depende del arma y rota entre variantes: con filo, tajo vertical,
     * tajo lateral y estocada; sin nada, jab, cruzado, gancho y patada. La
     * variante se elige al EMPEZAR el golpe, no cada fotograma.
     */
    private poseAtacar;
    /** Nombre de la variante en curso, para el banco de pruebas. */
    nombreVariante(): string;
    /**
     * Elige una variante distinta de la anterior, en ciclo. Es determinista a
     * propósito: la misma secuencia de estados produce siempre las mismas
     * matrices (nada de Math.random en el runtime).
     */
    private elegirVariante;
    /**
     * Tajo: sube el arma por encima de la cabeza, golpea hacia delante y abajo y
     * acaba con el brazo EXTENDIDO, no colgando.
     */
    private poseTajo;
    /**
     * Tajo lateral: la hoja viaja en horizontal, de fuera adentro, a la altura
     * del pecho. El hombro barre y el pecho gira con él.
     */
    private poseTajoLateral;
    /**
     * Estocada: la hoja sale en línea con el brazo y la pierna izquierda
     * adelanta. El codo pasa de doblado a extendido.
     */
    private poseEstocada;
    /** Jab: la izquierda sale recta y rapidísima; la derecha no se mueve de la cara. */
    private poseJab;
    /** Gancho: el codo a la altura del hombro y el puño entra de fuera adentro. */
    private poseGancho;
    /**
     * Patada frontal derecha: la rodilla sube doblada y luego la pierna se
     * extiende. El tronco se echa atrás para no caerse y los brazos se abren.
     */
    private posePatada;
    private posePunetazo;
    /**
     * Defensa: con escudo, al costado o en alto; sin escudo, guardia de
     * antebrazos o esquiva echándose atrás.
     */
    private poseDefender;
    /** Escudo al frente, el arma atrás lista para contestar. */
    private poseBloqueoEscudo;
    /** Escudo en alto: bloquea el golpe que baja, con el brazo casi recto. */
    private poseBloqueoAlto;
    /** Esquiva: se echa atrás y saca la cadera de la línea del golpe. */
    private poseEsquiva;
    /** Sin escudo: los dos antebrazos delante de la cara, codos cerrados. */
    private poseGuardiaBrazos;
    /** Quieto: respiración y un balanceo mínimo, para que no parezca una estatua. */
    private poseQuieto;
    /** Tendido: brazos abiertos y piernas sueltas. */
    private poseCaido;
    private aplicarPose;
    /**
     * Qué se ve y qué no, según estado y equipo. Se recalcula solo cuando cambia
     * algo (estado o equipo), no por fotograma.
     */
    private actualizarPorte;
    /** Enciende o apaga el equipo por piezas. */
    aplicarEquipo(equipo: EquipoVisible): void;
    dispose(): void;
}
