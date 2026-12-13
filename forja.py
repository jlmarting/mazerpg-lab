#!/usr/bin/env python3
"""
forja.py — genera un personaje de mazerpg en Forma-Pipe + sus articulaciones.

Un solo sitio define el cuerpo (parámetros), así que género, proporciones y
personalización facial salen del mismo molde y las articulaciones nunca se
desincronizan de la geometría.

    python3 forja.py --genero m --pelo corto --nariz recta --boca fina --ojos azul
    python3 forja.py --genero f --pelo largo --salida f

Salida: <salida>.forma y <salida>.joints.json
"""
import argparse, json, math, pathlib

# ---------------------------------------------------------------- parámetros
BASE = dict(
    hombros=4.15, cadera=3.30, cintura=2.95, pecho=2.35,
    cuello=1.32, mandibula=1.00, cabeza=1.00, talle=1.00,
)

PERFILES = {
    'm': dict(hombros=3.62, cadera=3.12, cintura=3.05, pecho=2.46, cuello=1.40, mandibula=1.06, cabeza=1.00),
    # Perfil femenino: hombros estrechos, cadera ancha, cintura marcada y, ademas,
    # cara propia (ojos mucho mas grandes, labios mas llenos y ceja fina). Sin
    # esto solo cambiaba la silueta y de cara era el mismo personaje.
    # Perfil femenino. Ademas de la silueta: cara propia (ojos mucho mas
    # grandes, labios llenos, ceja fina), brazos finos, pecho marcado y pelo
    # con volumen. Ajustado a lo pedido: cintura -12%, cadera +6%, hombros -11%,
    # ojos +30% sobre el tamano que ya tenia.
    'f': dict(hombros=2.95, cadera=3.85, cintura=2.10, pecho=2.02, cuello=1.12, mandibula=0.90, cabeza=0.97,
              ojo_ancho=1.74, ojo_alto=1.90, ojo_sep=1.06, ojo_iris=2.10, ceja=0.42, ceja_largo=0.84,
              labio=1.15, grosor=0.88, busto=1.0, pelo_volumen=1.18, ojo_fondo=0.11),
}

# --- estilo ----------------------------------------------------------------
# Un personaje es este diccionario. Nada de detalle anatómico: silueta limpia y
# articulaciones redondeadas. Todo lo de abajo se puede tocar sin entrar en la
# geometría.
ESTILO = dict(
    rotula=1.03,     # cuánto sobresale la esfera sobre el hueso (1,03 = continuo)
    tapa=1.00,       # afilado del extremo dentro de la rótula (1,0 = sin escalón)
    cabeza=1.00,     # multiplica el cráneo (1,10 = cabeza de anime)
    cuello=0.78,      # cuello fino: el de antes era una columna
)

# alturas (z) que comparten geometría y esqueleto
# Esqueleto para 6,5 CABEZAS (cabeza de 4,25 sobre 27,6 de alto). Las alturas
# siguen el canon de figura adulta, en cabezas desde el suelo: tobillo 0,25,
# rodilla 1,8, entrepierna 3,3 (las piernas son la mitad del cuerpo), cintura
# 4,0, pecho 4,6, hombro 5,1, base del cuello 5,17, barbilla 5,44.
# Antes el cuerpo era de 4,6 cabezas: al encoger solo la cabeza, el cuello se
# estiraba 3 unidades y la figura parecía un muñeco con la cabeza pinchada.
Z = dict(suelo=0.0, tobillo=1.05, rodilla=7.60, cadera=13.90, espina=14.20,
         cintura=16.90, pecho=19.30, hombro=21.70, cuello=21.90, barbilla=20.8,
         boca=22.3, nariz=23.2, ojos=23.9, sien=24.3, coronilla=26.7,
         muneca=11.90, codo=16.30)
# `espina` es el EJE REAL DEL TRONCO: la union lumbar, 0,3 sobre la cadera.
# La cintura (16,9) es el punto ESTRECHO de la tunica y NO se toca: de ahi
# cuelgan la vaina, el cinturon, los pliegues y el faldon del peto. Usar el
# estrecho como pivote hacia girar el cuerpo por encima de donde debe y
# estiraba el dobladillo en un pliegue que se leia como corte.


def anillo(z, cx, cy, rx, ry, n=14):
    return (z, [(cx + rx * math.cos(2 * math.pi * i / n),
                 cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)])


def esculpir(rings):
    """rings: [(z, rx, ry, cx, cy)] -> lista de anillos para loft()."""
    return [anillo(z, cx, cy, rx, ry, 16) for z, rx, ry, cx, cy in rings]


# --------------------------------------------------------- proporcion
# 4,59 cabezas era proporcion chibi. 6,5 es lo que pide el estilo: la cabeza
# se encoge sobre la CORONILLA (no sobre el cuello) para que el alto total no
# cambie y sea el cuello el que se estire, que es lo que pasa de verdad.
ESCALA_CABEZA = 0.708          # humano: 6,5 cabezas
ESCALA_CABEZA_ACTUAL = ESCALA_CABEZA   # lo pone generar()/generar_npc() por especie
JOROBA_ACTUAL = 0.0                    # ídem: cuánto se adelanta la cabeza
TORSO_ROT_ACTUAL = 0.0                 # ídem: grados que el torso gira en la cadera
PIVOTE_CABEZA = Z['coronilla'] + 0.10
# La barbilla tiene que caer SIEMPRE aquí, sea la cabeza grande o pequeña: es
# donde acaba el cuello. Si se escala sin recolocar, un bicho cabezón se le
# come el cuello y la cabeza se hunde en el pecho.
BARBILLA_OBJETIVO = 23.05

# Claves de Z que son del CUERPO (las que una especie puede cambiar). Las de
# la cabeza (barbilla, boca, nariz, ojos, sien, coronilla) van en un espacio
# propio y no se tocan: un goblin con las piernas cortas no cambia de cara.
Z_CUERPO = dict(tobillo=1.05, rodilla=7.60, cadera=13.90, espina=14.20,
                cintura=16.90, pecho=19.30, hombro=21.70, cuello=21.90,
                muneca=11.90, codo=16.30)


def fijar_cuerpo(z_extra=None):
    """Devuelve Z al cuerpo por defecto y aplica el de la especie. La barbilla
    de destino sale del cuello: la cabeza siempre apoya donde acaba el cuello."""
    global BARBILLA_OBJETIVO, BARBILLA_NUEVA
    Z.update(Z_CUERPO)
    if z_extra:
        Z.update(z_extra)
    # La espina es la union lumbar DE ESA especie: 0,3 sobre su cadera. Si se
    # resetea a la del humano, un goblin (cadera 12,2) giraria el tronco 2
    # unidades por encima de su propia cadera y volveria el corte.
    Z['espina'] = float((z_extra or {}).get('espina', round(Z['cadera'] + 0.30, 3)))
    global JOROBA_ACTUAL
    BARBILLA_OBJETIVO = round(Z['cuello'] + 1.15, 3)
    BARBILLA_NUEVA = BARBILLA_OBJETIVO
    JOROBA_ACTUAL = float((z_extra or {}).get('joroba', 0.0))


def encoger_cabeza(op):
    """Escala una pieza de la cabeza, la apoya en la barbilla objetivo y la
    lleva con la inclinación del torso, CONTRARROTÁNDOLA para que la mirada
    siga al frente: el cuerpo se dobla, los ojos no."""
    k = ESCALA_CABEZA_ACTUAL
    barbilla = PIVOTE_CABEZA - (PIVOTE_CABEZA - Z['barbilla']) * k
    cad, th = Z['cadera'], TORSO_ROT_ACTUAL
    cuerpo = ''
    if th:
        # primero: dónde acaba el cuello cuando el torso gira sobre la cadera
        cuerpo = (f' | move(0, 0, {-cad:.3f}) | rot({th:.2f}, 0, 0) | move(0, 0, {cad:.3f})')
        # después: la cabeza se endereza sobre su propia barbilla
        cuerpo += (f' | move(0, 0, {-BARBILLA_OBJETIVO:.3f}) | rot({-th:.2f}, 0, 0)'
                   f' | move(0, 0, {BARBILLA_OBJETIVO:.3f})')
    return (f'{op} | move(0, 0, {-PIVOTE_CABEZA:.3f})'
            f' | scale({k:.4f}, {k:.4f}, {k:.4f})'
            f' | move(0, {-JOROBA_ACTUAL:.3f}, {BARBILLA_OBJETIVO - barbilla + PIVOTE_CABEZA:.3f})'
            + cuerpo)


def mat(nombre, color, metal=0.0, rough=0.75, emis=None):
    e = f", emissive=({emis[0]:.3f},{emis[1]:.3f},{emis[2]:.3f})" if emis else ""
    return f'mat("{nombre}", color=({color[0]:.3f},{color[1]:.3f},{color[2]:.3f}), metallic={metal}, roughness={rough}{e})'


PIEL = mat('piel', (0.76, 0.58, 0.44), rough=0.72)
PIEL_F = mat('piel', (0.80, 0.62, 0.49), rough=0.72)
PELO = mat('pelo', (0.14, 0.09, 0.06), rough=0.92)
BOCA = mat('boca', (0.42, 0.18, 0.16), rough=0.64)
BLANCO = mat('ojo_blanco', (0.92, 0.90, 0.87), rough=0.35)
CEBRA = mat('ceja', (0.12, 0.08, 0.05), rough=0.90)
UÑA = mat('uña', (0.85, 0.78, 0.68), rough=0.45)
TELA = mat('tela', (0.30, 0.25, 0.21), rough=0.95)

COLOR_OJO = {'marron': (0.24, 0.14, 0.07), 'azul': (0.16, 0.34, 0.52),
             'verde': (0.20, 0.38, 0.22), 'gris': (0.38, 0.40, 0.42)}


def cabeza(P, pelo, nariz, boca, ojos):
    """Cabeza completa en coordenadas de mundo: cráneo, orejas, ojos, nariz, boca, pelo."""
    p, k = [], P['cabeza'] * ESTILO['cabeza']
    piel = P['_piel']
    # El torso es una TUNICA, no piel: con piel el dobladillo de la cadera
    # parecia un corte en la carne. Solo los humanos la llevan; los bichos, no.
    tela = TELA if P.get('tunica') else piel
    ojo_r = P.get('ojo_r', 0.30)
    ceja_g = P.get('ceja_g', 1.00)
    cz, cx = Z['barbilla'], Z['coronilla']
    m = P['mandibula']

    # --- cráneo: huevo, mandíbula más estrecha, frente amplia
    rings = [
        (cz,              0.80 * k * m, 0.92 * k, 0.10),
        (cz + 0.50,       1.30 * k * m, 1.56 * k, 0.06),
        (cz + 0.95,       1.54 * k * m, 1.80 * k, 0.04),
        (Z['boca'] - 0.05, 1.82 * k * m, 2.10 * k, 0.00),
        (Z['ojos'],       2.24 * k,     2.28 * k, 0.00),
        (Z['sien'] + 0.25, 2.34 * k,    2.26 * k, 0.00),
        (cx - 1.05,       2.20 * k,     2.12 * k, 0.03),
        (cx - 0.45,       1.72 * k,     1.66 * k, 0.05),
        (cx + 0.10,       0.72 * k,     0.72 * k, 0.05),
    ]
    p.append(('craneo', f'loft({formato_loft(esculpir([(z, rx, ry, 0, cy) for z, rx, ry, cy in rings]))})'
                        f' | smooth(58) | {piel} | group("g/craneo")'))

    # --- orejas
    if P.get('orejas') == 'punta':
        # Oreja de punta: cono achatado, largo, inclinado hacia atrás. Un
        # revolve redondo se lee como oreja de oso; la punta es lo que dice
        # "esto no es un humano".
        for lado, s_ in (('l', -1), ('r', 1)):
            p.append((f'oreja_{lado}',
                      f'{cono(1.45, 0.03, 5.55, segs=8)} | scale({0.34*k:.3f}, {1.00*k:.3f}, {0.66*k:.3f})'
                      f' | rot({-30}, {s_*48}, 0) | {piel}'
                      f' | move({s_*2.02*k:.2f}, {0.30*k:.2f}, {Z["ojos"]-0.05:.2f})'
                      f' | group("g/oreja_{lado}")'))
    else:
        for lado, s_ in (('l', -1), ('r', 1)):
            p.append((f'oreja_{lado}',
                      f'revolve([(0,-1),(0.50,-0.85),(0.88,-0.45),(1,0),(0.88,0.45),(0.50,0.85),(0,1)], segs=8)'
                      f' | scale({0.20*k:.3f}, {0.58*k:.3f}, {0.86*k:.3f}) | {piel}'
                      f' | move({s_*2.18*k:.2f}, {0.22*k:.2f}, {Z["ojos"]-0.10:.2f}) | group("g/oreja_{lado}")'))

    # --- ojos: globo metido en la cara, iris con pupila y dos párpados que lo
    # recortan. Antes era un disco plano pegado a la superficie: de cerca
    # parecía una lente y de lejos, una pegatina. El globo se hunde hasta que
    # su polo toca la piel; los párpados van POR DELANTE y dejan un ojo de
    # almendra.
    perfil_globo = ([(0, -1), (0.5, -0.86), (0.86, -0.5), (1, 0),
                     (0.86, 0.5), (0.5, 0.86), (0, 1)])
    # Ojo PINTADO, no globo con párpados: a este tamaño de cabeza (unas 4,5
    # unidades de ancho) un globo con párpados de elipsoide o se entierra en la
    # cara o sobresale por encima del párpado. Blanco + iris + pupila + brillo
    # al ras se lee a cualquier zoom y es lo que hacen los juegos estilizados.
    for lado, s_ in (('l', -1), ('r', 1)):
        ox = s_ * 0.96 * k * P.get('ojo_sep', 1.0)
        # Con el ojo grande, el globo sobresalia de la cara en el perfil: se
        # hunde `ojo_fondo` y el iris se queda delante.
        yf = P.get('ojo_fondo', 0.0)
        rw, rh = 0.30 * k * P.get('ojo_ancho', 1.0), 0.18 * k * P.get('ojo_alto', 1.0)   # apertura
        p.append((f'ojo_{lado}', f'revolve({perfil_globo}, segs=12)'
                                 f' | scale({rw:.3f}, {0.09*k:.3f}, {rh:.3f}) | {P.get("_blanco", BLANCO)}'
                                 f' | rot(0, {s_*14}, 0) | move({ox:.2f}, {(-2.08 + yf)*k:.2f}, {Z["ojos"]:.2f}) | group("g/ojo_{lado}")'))
        p.append((f'iris_{lado}', f'cyl({0.105*k*P.get("ojo_iris", 1.0):.3f}, 0.05, segs=12)'
                                  f' | {mat("iris", COLOR_OJO[ojos], rough=0.22, emis=P.get("ojo_emis"))}'
                                  f' | rot(90, 0, 0) | move({ox:.2f}, {(-2.245 + yf)*k:.2f}, {Z["ojos"]:.2f})'
                                  f' | group("g/iris_{lado}")'))
        p.append((f'pupila_{lado}', f'cyl({0.055*k*P.get("ojo_iris", 1.0):.3f}, 0.05, segs=8) | {CEBRA}'
                                    f' | rot(90, 0, 0) | move({ox:.2f}, {(-2.270 + yf)*k:.2f}, {Z["ojos"]:.2f})'
                                    f' | group("g/pupila_{lado}")'))
        kb = k * P.get('ojo_iris', 1.0)
        p.append((f'brillo_{lado}', f'revolve({perfil_globo}, segs=6)'
                                    f' | scale({0.035*kb:.3f}, {0.05*kb:.3f}, {0.035*kb:.3f}) | {P.get("_brillo", BLANCO)}'
                                    f' | rot(0, {s_*14}, 0) | move({ox-s_*0.05*k:.2f}, {(-2.300 + yf)*k:.2f}, {Z["ojos"]+0.05*k:.2f})'
                                    f' | group("g/brillo_{lado}")'))
        # párpado: un pliegue de piel que cae sobre el borde alto del ojo
        p.append((f'parpado_{lado}', f'revolve({perfil_globo}, segs=12)'
                                     f' | scale({rw*1.22:.3f}, {0.10*k:.3f}, {0.08*k:.3f}) | {piel}'
                                     f' | rot(0, {s_*14}, 0) | move({ox:.2f}, {(-2.09 + yf)*k:.2f}, {Z["ojos"]+rh*0.80:.2f})'
                                     f' | group("g/parpado_{lado}")'))
        cg = ceja_g * P.get('ceja', 1.0)
        cl = 0.92 * k * P.get('ceja_largo', 1.0)
        p.append((f'ceja_{lado}', f'box({cl:.2f}, {0.22*cg:.2f}, {0.20*cg:.2f})'
                                  f' | bevel("all", 0.09) | {CEBRA} | rot(0, {s_*6}, 0)'
                                  f' | move({s_*0.92*k:.2f}, {-2.14*k:.2f}, {Z["ojos"]+0.52*k:.2f})'
                                  f' | group("g/ceja_{lado}")'))

    # --- nariz: la dejamos CORTA y discreta. Un intento de nariz completa
    # (puente desde el entrecejo, punta, alas) salio como una cuchilla de un
    # palmo en el tres cuartos: un loft de anillos horizontales no puede hacer
    # una nariz, porque la nariz sale HACIA FUERA y estos anillos solo cambian
    # de ancho. Lo que hace falta es esculpirla dentro del craneo, no pegarla.
    if nariz == 'ganchuda':
        # Nariz larga y ganchuda. Un loft de anillos horizontales no dobla un
        # tubo, pero sí puede desplazar cada anillo en Y: cada uno va más
        # adelante que el de abajo y la punta vuelve un poco atrás. Eso es,
        # literalmente, un gancho.
        zn = Z['nariz'] - 0.45
        gancho = [(zn - 0.25, 0.15, 0.12, -3.30),
                  (zn + 0.10, 0.25, 0.22, -3.52),
                  (zn + 0.52, 0.34, 0.32, -3.30),
                  (zn + 1.05, 0.42, 0.44, -2.88),
                  (zn + 1.70, 0.48, 0.52, -2.45)]
        nariz_expr = (f'loft({formato_loft(esculpir([(z, rx*k, ry*k, 0, cy*k) for z, rx, ry, cy in gancho]))})'
                      f' | smooth(58) | {piel} | group("g/nariz")')
        perfil, n_y, n_scale = [(0.20, 0.30)] * 3, -1.90, 1.0   # no se usa, ver abajo
    elif nariz == 'recta':
        perfil = [(0.22, 0.40), (0.30, 0.62), (0.26, 0.40)]
        n_y, n_scale = -1.90, 1.00
    elif nariz == 'respingona':
        perfil = [(0.26, 0.42), (0.36, 0.70), (0.22, 0.36)]
        n_y, n_scale = -1.94, 1.02
    else:
        perfil = [(0.32, 0.44), (0.46, 0.66), (0.34, 0.42)]
        n_y, n_scale = -1.88, 1.10
    z0 = Z['nariz'] - 0.45
    # la primera anilla es la BASE de la nariz y su tapa mira al suelo: si es
    # grande se ve un agujero negro entre los ojos y la boca
    rings = [(z0, perfil[0][0] * 0.42, perfil[0][1] * 0.42, 0.0),
             (z0 + 0.34, perfil[1][0] * 0.92, perfil[1][1] * 0.92, 0.0),
             (z0 + 0.58, perfil[1][0], perfil[1][1], 0.0),
             (z0 + 0.92, perfil[2][0], perfil[2][1], 0.0)]
    if nariz != 'ganchuda':
        nariz_expr = (f'loft({formato_loft(esculpir([(z, rx*n_scale*k, ry*k, 0, cy) for z, rx, ry, cy in rings]))})'
                      f' | smooth(58) | {piel} | move(0, {n_y*k:.2f}, 0) | group("g/nariz")')
    p.append(('nariz', nariz_expr))

    # --- boca: labio superior, labio inferior y la línea de cierre. Una sola
    # lente no tiene labios: parece una mancha.
    ancho, alto = (0.44, 0.09) if boca == 'fina' else ((0.50, 0.12) if boca == 'neutra' else (0.54, 0.15))
    ancho *= P.get('labio', 1.0) * P.get('boca_ancho', 1.0); alto *= P.get('labio', 1.0)
    if P.get('sin_labios'):
        # Sin labios: la boca es un hueco oscuro entre la quijada y el maxilar,
        # con los colmillos saliendo de él. Dos labios rojos en una cara verde
        # se leen como pintalabios, no como boca de bicho.
        p.append(('boca_hueco',
                  f'box({ancho*2.0*k:.3f}, {0.55*k:.3f}, {alto*1.1*k:.3f}) | bevel("all", 0.10) | {BOCA}'
                  f' | move(0, {-1.62*k:.3f}, {Z["boca"]+alto*0.25*k:.3f}) | group("g/boca")'))
        p.append(('boca_dientes',
                  f'box({ancho*1.7*k:.3f}, {0.22*k:.3f}, {0.22*k:.3f}) | bevel("all", 0.05)'
                  f' | {mat("dientes", (0.93, 0.91, 0.82), rough=0.35)}'
                  f' | move(0, {-1.78*k:.3f}, {Z["boca"]+alto*0.55*k:.3f}) | group("g/boca")'))
    else:
        p.append(('labio_sup', f'revolve({perfil_globo}, segs=14)'
                               f' | scale({ancho*k:.3f}, {0.13*k*P.get("labio", 1.0):.3f}, {alto*1.15*k:.3f})'
                               f' | {mat("labio", (0.50, 0.22, 0.20), rough=0.45)}'
                               f' | move(0, {-2.07*k:.2f}, {Z["boca"]+alto*0.55*k:.2f}) | group("g/boca")'))
        p.append(('boca_linea', f'box({ancho*1.5*k:.3f}, {0.06*k:.3f}, {0.05*k:.3f}) | bevel("all", 0.02) | {BOCA}'
                                f' | move(0, {-2.13*k:.2f}, {Z["boca"]:.2f}) | group("g/boca")'))
        p.append(('labio_inf', f'revolve({perfil_globo}, segs=14)'
                               f' | scale({ancho*0.88*k:.3f}, {0.15*k*P.get("labio", 1.0):.3f}, {alto*1.25*k:.3f})'
                               f' | {mat("labio", (0.56, 0.26, 0.23), rough=0.45)}'
                               f' | move(0, {-2.08*k:.2f}, {Z["boca"]-alto*0.75*k:.2f}) | group("g/boca")'))

    # --- mandíbula prominente: un bloque bajo la boca que sale por delante.
    # Sin él, "mandíbula fuerte" solo se puede pedir engordando el cráneo por
    # abajo, que da una cabeza de huevo, no una jeta.
    if P.get('mandibula_g'):
        mg = P['mandibula_g']
        zb = Z['boca']
        jeta = esculpir([
            (zb - 1.62*k*mg, 0.78*k*mg, 0.98*k*mg, 0, -2.10*k*mg),
            (zb - 1.10*k*mg, 1.02*k*mg, 1.22*k*mg, 0, -1.98*k*mg),
            (zb - 0.58*k*mg, 1.12*k*mg, 1.18*k*mg, 0, -1.72*k*mg),
            (zb - 0.20*k*mg, 1.05*k*mg, 1.05*k*mg, 0, -1.55*k*mg),
        ])
        p.append(('mandibula', f'loft({formato_loft(jeta)}) | smooth(52) | {piel}'
                               f' | group("g/mandibula")'))

    # --- colmillos: dos de abajo que suben por delante del labio y dos de
    # arriba que bajan. Van dentro de la cabeza para que la escala de la
    # especie los arrastre (en extras() se quedaban en su sitio: flotaban).
    if P.get('colmillos'):
        ck = P['colmillos']
        marfil = mat('marfil', (0.95, 0.91, 0.80), rough=0.32)
        for lado, s_ in (('l', -1), ('r', 1)):
            p.append((f'colmillo_inf_{lado}',
                      f'{cono(0.20*k*ck, 0.02, 0.95*k*ck, segs=6)} | {marfil}'
                      f' | move({s_*0.66*k:.2f}, {-1.80*k:.2f}, {Z["boca"]-0.72*k:.2f}) | group("g/boca")'))
            p.append((f'colmillo_sup_{lado}',
                      f'{cono(0.13*k*ck, 0.02, 0.40*k*ck, segs=6)} | rot(180, 0, 0) | {marfil}'
                      f' | move({s_*0.46*k:.2f}, {-1.86*k:.2f}, {Z["boca"]+0.34*k:.2f}) | group("g/boca")'))

    return [(n, encoger_cabeza(o)) for n, o in p]


def piezas_pelo(P, estilo, k):
    """Casquete común + variante. La línea del pelo va por encima de las cejas."""
    if estilo == 'calvo':
        return []
    p = []
    pelo_rings = [
        (Z['coronilla'] - 2.05, 2.02 * k, 1.30 * k, 1.05 * k),   # arranque en la nuca
        (Z['coronilla'] - 1.45, 2.36 * k, 2.10 * k, 0.42 * k),   # línea del pelo
        (Z['coronilla'] - 1.02, 2.42 * k, 2.26 * k, 0.16 * k),
        (Z['coronilla'] - 0.62, 2.34 * k, 2.18 * k, 0.10 * k),
        (Z['coronilla'] - 0.16, 1.94 * k, 1.82 * k, 0.10 * k),
        (Z['coronilla'] + 0.28, 1.10 * k, 1.05 * k, 0.10 * k),
        (Z['coronilla'] + 0.44, 0.42 * k, 0.40 * k, 0.10 * k),
    ]
    vol = P.get('pelo_volumen', 1.0)
    p.append(('pelo', f'loft({formato_loft(esculpir([(z, rx * vol, ry * vol, 0, cy) for z, rx, ry, cy in pelo_rings]))})'
                      f' | smooth(58) | {PELO} | group("g/pelo")'))

    if estilo == 'largo':
        p.append(('melena', f'loft({formato_loft(esculpir([(17.2, 2.02*k*vol, 0.92*k*vol, 0, 1.62*k),(19.0, 2.26*k*vol, 1.12*k*vol, 0, 1.48*k),(21.6, 2.36*k*vol, 1.22*k*vol, 0, 1.34*k),(Z["coronilla"]-1.40, 2.34*k*vol, 1.26*k*vol, 0, 1.10*k)]))})'
                            f' | smooth(55) | {PELO} | group("g/melena")'))
    elif estilo == 'coleta':
        p.append(('coleta', f'loft({formato_loft(esculpir([(Z["coronilla"]-1.6, 0.80*k, 0.80*k, 0, 2.30*k),(18.6, 0.72*k, 0.72*k, 0, 2.70*k),(16.4, 0.48*k, 0.48*k, 0, 2.50*k)]))})'
                            f' | smooth(55) | {PELO} | group("g/coleta")'))
    elif estilo == 'mohawk':
        p.append(('cresta_pelo', f'loft({formato_loft(esculpir([(Z["coronilla"]-1.30, 0.28*k, 1.95*k, 0, 0.15),(Z["coronilla"]-0.35, 0.32*k, 1.70*k, 0, 0.15),(Z["coronilla"]+0.55, 0.18*k, 1.05*k, 0, 0.15)]))})'
                                 f' | smooth(45) | {PELO} | group("g/cresta_pelo")'))
    return [(n, encoger_cabeza(o)) for n, o in p]


def cabeza_variante_nariz(P, tipo):
    """Solo la nariz del tipo dado, con nombre propio para poder encenderla."""
    todas = cabeza(P, 'calvo', tipo, 'neutra', 'marron')
    return [(f'nariz_{tipo}', expr) for nombre, expr in todas if nombre == 'nariz']


def cabeza_variante_boca(P, tipo):
    todas = cabeza(P, 'calvo', 'recta', tipo, 'marron')
    return [(f'boca_{tipo}', expr) for nombre, expr in todas if nombre == 'boca']


def formato_loft(rings):
    partes = []
    for z, pts in rings:
        ps = ",".join(f"({x:.3f},{y:.3f})" for x, y in pts)
        partes.append(f"({z:.2f},[{ps}])")
    return "[" + ",".join(partes) + "]"


# ---------------------------------------------------------------- cuerpo
def cuerpo(P, f):
    out = []
    piel = P['_piel']
    # El torso es una TUNICA, no piel: con piel el dobladillo de la cadera
    # parecia un corte en la carne. Solo los humanos la llevan; los bichos, no.
    tela = TELA if P.get('tunica') else piel
    gr = P.get('grosor', 1.00)          # extremidades finas (esqueleto) o gruesas (orco)
    # torso: caderas -> cintura -> pecho -> hombros
    # Pecho: en el perfil femenino los dos anillos del torso que caen a la
    # altura del pecho se adelantan, que es como se lee un busto en un loft.
    bust = P.get('busto', 0.0)
    # Joroba: cada anillo sube ADELANTÁNDOSE respecto a la cintura. Con anillos
    # horizontales esta es la única forma de inclinar una espalda: desplazar en
    # Y según la altura. Hombros y cuello quedan por delante de la cadera.
    jor = P.get('joroba', 0.0)

    def hunch(z):
        t = (z - Z['cintura']) / max(1e-6, Z['hombro'] - Z['cintura'])
        return -jor * max(0.0, min(1.35, t))

    tor = esculpir([
        (Z['cadera'] - 0.6, P['cadera'],      P['pecho'] * 0.92, 0, hunch(Z['cadera'] - 0.6)),
        (Z['cintura'] - 1.2, P['cintura'] + 0.1, P['pecho'] * 0.80, 0, hunch(Z['cintura'] - 1.2)),
        (Z['cintura'],      P['cintura'],     P['pecho'] * 0.78, 0, hunch(Z['cintura'])),
        (Z['pecho'] - 1.4,  P['cintura'] + 0.35, P['pecho'] * 0.92, 0, -0.14 * bust + hunch(Z['pecho'] - 1.4)),
        (Z['pecho'],        P['hombros'] * 0.86, P['pecho'] * (1 + 0.09 * bust), 0, -0.24 * bust + hunch(Z['pecho'])),
        (Z['hombro'] - 0.1, P['hombros'],     P['pecho'] * 0.95, 0, hunch(Z['hombro'] - 0.1)),
        (Z['hombro'] + 0.55, P['hombros'] * 0.90, P['pecho'] * 0.85, 0, hunch(Z['hombro'] + 0.55)),
        (Z['cuello'],       P['cuello'] * 1.55, P['cuello'] * 1.35, 0, hunch(Z['cuello'])),
    ])
    out.append(('torso', f'loft({formato_loft(tor)}) | smooth(58) | {tela} | group("g/torso")'))

    # pelvis: el torso es un loft y termina en un DISCO PLANO en Z['cadera']-0,6;
    # a poco que se acerque la cámara se ve el canto. Esta pieza lo tapa y
    # afila el nacimiento de los muslos, que antes eran dos tubos pegados a un
    # plano.
    # Sube hasta la CINTURA (no solo hasta la cadera): cuando el tronco se
    # inclina, el dobladillo de la túnica se va hacia delante y detrás queda un
    # agujero de 1,5 unidades por el que se ve el interior del torso (material a
    # una cara = hueco). Con la pelvis llegando a la altura del pivote, ese
    # hueco lo llena una superficie quieta y del mismo material que la ropa.
    # Los radios van 3-6 % por dentro de la túnica para no asomar en reposo.
    out.append(('pelvis', f'loft({formato_loft(esculpir([
        (Z["cintura"]-0.40, P["cintura"]*0.94, P["pecho"]*0.80, 0, 0),
        (Z["cintura"]-1.10, P["cintura"]*0.97, P["pecho"]*0.84, 0, 0),
        (Z["cadera"]+0.85, P["cadera"]*0.94, P["pecho"]*0.86, 0, 0),
        (Z["cadera"]-0.10, P["cadera"]*1.00, P["pecho"]*0.92, 0, 0),
        (Z["cadera"]-0.70, P["cadera"]*1.02, P["pecho"]*0.94, 0, 0),
        (Z["cadera"]-1.40, P["cadera"]*0.84, P["pecho"]*0.78, 0, 0),
        (Z["cadera"]-1.85, P["cadera"]*0.40, P["pecho"]*0.48, 0, 0)]))})'
                      f' | smooth(58) | {tela} | group("g/torso")'))

    # cuello
    jory = -P.get('joroba', 0.0)
    # El cuello nace en los hombros y muere en la barbilla: con la espalda
    # inclinada, los dos extremos van adelantados lo mismo.
    # Ancho del cuello: un bicho con la cabeza grande y un cuello de fideo
    # queda desmontado. `cuello_ancho` lo engorda sin tocar el resto.
    cw = P.get('cuello_ancho', 1.0)
    anillos_cuello = esculpir([
        (Z['cuello'] - 0.25, P['cuello']*1.15*ESTILO['cuello']*cw, P['cuello']*1.10*ESTILO['cuello']*cw, 0, jory),
        (BARBILLA_NUEVA + 0.30, P['cuello']*1.02*ESTILO['cuello']*cw, P['cuello']*0.98*ESTILO['cuello']*cw, 0, jory),
    ])
    out.append(('cuello', f'loft({formato_loft(anillos_cuello)}) | smooth(50) | {piel} | group("g/cuello")'))

    hx = {'l': -1, 'r': 1}
    for l, s in hx.items():
        # muslo y espinilla: cono suave, no caja
        out.append((f'thigh_{l}', f'loft({formato_loft(esculpir([(Z["rodilla"], 1.30*gr*ESTILO["tapa"], 1.40*gr*ESTILO["tapa"], s*P["cadera"]*0.60, 0),(Z["cadera"]-1.4, 1.70*gr, 1.78*gr, s*P["cadera"]*0.60, 0),(Z["cadera"]+0.15, 1.82*gr, 1.88*gr, s*P["cadera"]*0.60, 0),(Z["cadera"]+0.90, 1.30*gr, 1.34*gr, s*P["cadera"]*0.60, 0)]))})'
                                   f' | smooth(55) | {piel} | group("g/thigh_{l}")'))
        out.append((f'shin_{l}',  f'loft({formato_loft(esculpir([(Z["tobillo"], 0.95*gr*ESTILO["tapa"], 1.05*gr*ESTILO["tapa"], s*P["cadera"]*0.60, 0),(Z["rodilla"]-0.6, 1.12*gr, 1.20*gr, s*P["cadera"]*0.60, 0),(Z["rodilla"]+0.3, 1.30*gr*ESTILO["tapa"], 1.38*gr*ESTILO["tapa"], s*P["cadera"]*0.60, 0)]))})'
                                   f' | smooth(55) | {piel} | group("g/shin_{l}")'))
        # pie: planta larga y empeine que sube hasta el tobillo (antes era una caja)
        pie = esculpir([
            (-0.05, 0.92, 2.00, s*P['cadera']*0.60, -0.95),
            (0.45,  1.10, 2.20, s*P['cadera']*0.60, -1.05),
            (1.15,  1.02, 1.85, s*P['cadera']*0.60, -0.80),
            (1.80,  0.85, 1.25, s*P['cadera']*0.60, -0.30),
        ])
        out.append((f'foot_{l}',  f'loft({formato_loft(pie)}) | smooth(50) | {piel} | group("g/foot_{l}")'))
        # brazo: hombro -> codo -> muñeca
        ax = P['hombros'] * 0.96
        out.append((f'uparm_{l}', f'loft({formato_loft(esculpir([(Z["codo"]-0.2, 1.02*gr*ESTILO["tapa"], 1.02*gr*ESTILO["tapa"], s*ax, 0),(Z["hombro"]-1.5, 1.20*gr, 1.20*gr, s*ax, 0),(Z["hombro"]-0.5, 1.44*gr, 1.42*gr, s*(ax-0.10), 0),(Z["hombro"]+0.35, 1.22*gr, 1.18*gr, s*(ax-0.40), 0),(Z["hombro"]+0.72, 0.70*gr, 0.66*gr, s*(ax-0.72), 0)]))})'
                                  f' | smooth(55) | {piel} | group("g/uparm_{l}")'))
        out.append((f'forearm_{l}', f'loft({formato_loft(esculpir([(Z["muneca"]-0.3, 0.80*gr, 0.80*gr, s*ax, 0),(Z["codo"]-1.2, 0.92*gr, 0.92*gr, s*ax, 0),(Z["codo"]+0.4, 1.10*gr*ESTILO["tapa"], 1.10*gr*ESTILO["tapa"], s*ax, 0)]))})'
                                    f' | smooth(55) | {piel} | group("g/forearm_{l}")'))
        # mano: UNA caja redondeada. Un puño a 29 px no necesita falanges ni
        # pulgar: necesita un bloque del ancho de la muñeca con las esquinas
        # comidas. Centro en el eje del antebrazo (que queda en ax - w/2, no en
        # ax: en el loft la x es el borde exterior del anillo).
        cx = ax - 0.47 * gr     # centro del antebrazo: en el loft la x es el borde
        # Mano-MITÓN: un loft que arranca del ancho del antebrazo, engorda en
        # los nudillos y cierra redondo. La caja con bisel se leía como un
        # dado pegado a la muñeca; el mitón es más suave y más simple.
        # `mano` agranda la mano entera: un goblin tiene manos de goblin, no
        # las del héroe pegadas a un brazo más largo.
        mz = P.get('mano', 1.0)
        mano = esculpir([
            (Z['muneca'] + 0.06*mz, 0.78*gr*mz, 0.84*gr*mz, s*cx, 0),
            (Z['muneca'] - 0.42*mz, 0.88*gr*mz, 1.02*gr*mz, s*cx, -0.03),
            (Z['muneca'] - 0.88*mz, 0.76*gr*mz, 0.88*gr*mz, s*cx, -0.05),
            (Z['muneca'] - 1.14*mz, 0.42*gr*mz, 0.52*gr*mz, s*cx, -0.05),
        ])
        out.append((f'hand_{l}', f'loft({formato_loft(mano)}) | smooth(46) | {piel} | group("g/hand_{l}")'))
        # pulgar: sin él el mitón no dice hacia dónde agarra. Va en la cara de
        # dentro y apuntando al filo, que es lo que hace que se lea "esto es una
        # mano cerrada sobre un mango" y no "un bloque con una espada pegada".
        # El pulgar va DEL LADO DEL FILO (abajo, hacia la cruz), no del pomo: al
        # ponerlo al revés la mano entera se leía como si agarrase la espada por
        # el pomo, con la cruz en el meñique.
        pulgar = esculpir([
            (Z['muneca'] - 0.58, 0.32*gr, 0.28*gr, s*(cx - 0.50*gr), -0.72),
            (Z['muneca'] - 0.95, 0.36*gr, 0.31*gr, s*(cx - 0.56*gr), -1.00),
            (Z['muneca'] - 1.25, 0.26*gr, 0.24*gr, s*(cx - 0.48*gr), -1.18),
        ])
        out.append((f'pulgar_{l}', f'loft({formato_loft(pulgar)}) | smooth(40) | {piel} | group("g/hand_{l}")'))

    # --- rótulas ----------------------------------------------------------
    # Esferas en cada articulación, colgadas del HUESO PADRE: al doblar, la
    # esfera se queda quieta y tapa la cuña que abre el hijo. Sin ellas el
    # codo y la rodilla enseñan un corte plano en cuanto se mueven.
    cad, ax = P['cadera'] * 0.60, P['hombros'] * 0.96
    rotulas = [
        ('cadera',  cad, Z['cadera'],  1.46 * gr, 'torso'),
        # la rótula se mide del hueso que cubre, no a ojo: si es menor que el
        # extremo del hueso, al doblar se abre un hueco y en reposo se ve el
        # canto del loft. Antes: rodilla 1,24 con el hueso en 1,30.
        ('rodilla', cad, Z['rodilla'], 1.30 * gr * ESTILO['rotula'], 'thigh'),
        ('tobillo', cad, Z['tobillo'], 0.95 * gr * ESTILO['rotula'], 'shin'),
        ('hombro',  ax,  Z['hombro'],  1.05 * gr, 'torso'),
        ('codo',    ax,  Z['codo'],    1.10 * gr * ESTILO['rotula'], 'uparm'),
        ('muneca',  ax,  Z['muneca'],  0.80 * gr * ESTILO['rotula'], 'forearm'),
    ]
    perfil_rotula = ([(0, -1), (0.55, -0.84), (0.9, -0.44), (1, 0),
                      (0.9, 0.44), (0.55, 0.84), (0, 1)])
    for nombre, radio_x, z, r, padre in rotulas:
        for l, s_ in hx.items():
            grupo = 'torso' if padre == 'torso' else f'{padre}_{l}'
            out.append((f'rotula_{nombre}_{l}',
                        f'revolve({perfil_rotula}, segs=24)'
                        f' | scale({r:.3f}, {r:.3f}, {r*0.94:.3f}) | smooth(45) | {piel}'
                        f' | move({s_*radio_x:.3f}, 0, {z:.3f}) | group("g/{grupo}")'))
    brazo = ('uparm_', 'forearm_', 'hand_', 'pulgar_', 'rotula_codo_',
             'rotula_hombro_', 'rotula_muneca_')
    if jor:
        # Con la espalda inclinada los hombros quedan por delante de la cadera:
        # brazos, manos y rótulas tienen que irse con ellos o cuelgan del aire.
        out = [(n, e.replace(' | group(', f' | move(0, {-jor:.2f}, 0) | group(', 1)
                if n.startswith(brazo) else e) for n, e in out]

    th = P.get('torso_rot', 0.0)
    if th:
        # El torso GIRA sobre la cadera. Es lo que pide el usuario: hombros por
        # delante de la cadera, y los brazos colgando por delante de las piernas.
        # Con la rotación, la joroba por anillos deja de hacer falta.
        cad = Z['cadera']
        giro = f' | move(0, 0, {-cad:.3f}) | rot({th:.2f}, 0, 0) | move(0, 0, {cad:.3f})'
        suben = ('torso', 'pelvis', 'cuello', 'rotula_cintura') + brazo
        out = [(n, e.replace(' | group(', giro + ' | group(', 1)
                if n.startswith(suben) else e) for n, e in out]

    # La rótula de la cintura es la junta del tronco: va centrada en el PIVOTE,
    # así que girar el pecho no la mueve (una esfera no se entera del giro).
    # Tres cosas que estaban mal y se ven a simple vista:
    #  - escalaba x e y con `cintura`, pero el cuerpo es mucho más PLANO de
    #    frente (pecho*0,78): la bola asomaba 1,2 por delante y por detrás y se
    #    leía como una barriga desnuda en mitad de la túnica;
    #  - iba con material de PIEL; en un cuerpo vestido la junta tiene que ser
    #    del mismo paño que la ropa o el corte se ve igual, solo que en color carne;
    #  - con radio 1,02×cintura era más ancha que la túnica (1,00×): asomaba en reposo.
    # Y va a la altura del EJE del tronco (espina), no a la del punto estrecho:
    # si se queda en 16,9 tapa una junta que ya no está ahí y deja al aire la
    # de verdad. A la altura de la cadera el cuerpo es más ancho, así que el
    # radio se interpola de la túnica EN ESA ALTURA (cadera -> cintura-1,2).
    z0, z1 = Z['cadera'] - 0.6, Z['cintura'] - 1.2
    t_esp = (Z['espina'] - z0) / max(1e-6, z1 - z0)
    r_esp_x = P['cadera'] + t_esp * (P['cintura'] + 0.1 - P['cadera'])
    r_esp_y = P['pecho'] * (0.92 + t_esp * (0.80 - 0.92))
    out.append(('rotula_cintura',
                f'revolve({perfil_rotula}, segs=24)'
                f' | scale({r_esp_x*0.96:.3f}, {r_esp_y*0.98:.3f}, {r_esp_x*0.96:.3f})'
                f' | smooth(45) | {tela} | move(0, 0, {Z["espina"]:.3f}) | group("g/torso")'))
    out.append(('rotula_cuello',
                f'revolve({perfil_rotula}, segs=24)'
                f' | scale({P["cuello"]*0.82:.3f}, {P["cuello"]*0.82:.3f}, {P["cuello"]*0.72:.3f})'
                f' | smooth(45) | {piel} | move(0, 0, {Z["cuello"]:.3f}) | group("g/torso")'))
    return out


def equipo(P, f):
    """Casco, peto, espada y escudo: piezas independientes, se muestran u ocultan."""
    out = []
    acero = mat('acero', (0.60, 0.64, 0.70), metal=0.75, rough=0.34)
    hierro = mat('hierro', (0.44, 0.47, 0.53), metal=0.60, rough=0.52)
    oro = mat('oro', (0.82, 0.66, 0.22), metal=0.90, rough=0.28)
    cuero = mat('cuero', (0.33, 0.22, 0.13), rough=0.88)
    ax = P['hombros'] * 0.96
    gr = P.get('grosor', 1.00)

    # casco cerrado con visera
    # Cúpula: más ancha (el pelo asomaba por los lados como dos cuñas negras) y
    # baja hasta la ceja, para que la rendija de los ojos quede entre ella y la
    # visera.
    out.append(('casco_cupula',
                f'revolve([(0,0),(2.78,0),(2.78,0.58),(2.60,1.36),(2.06,2.18),(1.14,2.70),(0,3.06)], segs=16)'
                f' | {acero} | move(0, 0, 24.40) | group("g/casco_cupula")'))
    out.append(('casco_faldon', f'cyl(2.52, 4.60, segs=14) | {acero} | move(0, 0, 21.90) | group("g/casco_faldon")'))
    out.append(('casco_visera', f'box(3.55, 0.62, 1.05) | bevel("all", 0.18) | {acero}'
                                 f' | move(0, -2.40, 23.15) | group("g/casco_visera")'))
    # carrilleras: cierran los lados de la cara; sin ellas el casco era una
    # visera sujeta al aire con la cara entera al descubierto por los lados.
    for l, s_ in (('l', -1), ('r', 1)):
        out.append((f'casco_carrillera_{l}',
                    f'box(0.58, 2.05, 2.10) | bevel("all", 0.26) | {acero}'
                    f' | rot(0, {s_*10}, 0) | move({s_*2.02:.2f}, -1.15, 23.00) | group("g/casco")'))
    out.append(('casco_nasal', f'box(0.66, 0.85, 3.20) | bevel("all", 0.22) | {acero}'
                                f' | move(0, -2.46, 23.60) | group("g/casco_nasal")'))
    out.append(('casco_cresta', f'box(0.66, 3.80, 1.40) | bevel("all", 0.28) | {oro}'
                                 f' | move(0, 0.20, 26.60) | group("g/casco_cresta")'))

    # peto: sobre el torso, con holgura
    peto = esculpir([
        (13.60, P['cintura'] - 0.40, P['pecho'] * 0.94, 0, 0),
        (14.90, P['cintura'] + 0.55, P['pecho'] * 1.02, 0, 0),
        (16.20, P['cintura'] + 0.72, P['pecho'] * 1.14, 0, 0),
        (17.40, P['hombros'] * 0.93, P['pecho'] * 1.18, 0, 0),
        (18.40, P['hombros'] * 1.01, P['pecho'] * 1.10, 0, 0),
        (19.10, P['cuello'] * 1.80, P['cuello'] * 1.62, 0, 0),
    ])
    out.append(('peto', f'loft({formato_loft(peto)}) | smooth(58) | {acero} | group("g/peto")'))
    # faldón de arnés: la cintura quedaba al aire entre el peto y los quijotes
    # (se veía la túnica marrón dando la vuelta). Anillo corto colgado del peto.
    faldar = esculpir([
        (Z['cadera'] - 0.85, P['cadera'] * 1.10, P['pecho'] * 1.04, 0, 0),
        (Z['cadera'] + 1.35, P['cadera'] * 1.04, P['pecho'] * 1.00, 0, 0),
        (Z['cintura'] + 0.10, P['cadera'] * 0.96, P['pecho'] * 0.96, 0, 0),
    ])
    out.append(('faldar', f'loft({formato_loft(faldar)}) | smooth(52) | {acero} | group("g/peto")'))

    # espada (mano derecha, punta al suelo)
    # la hoja arranca justo bajo la cruz (7,78) para que el puño quede entre la
    # cruz y el pomo, como se agarra una espada de verdad
    # GRIP: cuánto hay que subir la espada para que la mano quede PEGADA A LA
    # CRUZ. Medido sobre el modelo: el puño ocupa z 8,46..9,66; el pomo iba de
    # 9,50 a 11,00 (o sea, metido medio dentro de la mano) y la cruz acababa en
    # 8,13, con 0,33 de empuñadura al aire entre ella y el puño. Se leía como
    # coger la espada por el pomo con la cruz en el meñique, al revés de como se
    # agarra. Con +0,69 la cruz queda en 8,47 (justo en el borde del puño) y el
    # pomo entero fuera.
    GRIP = 0.69
    out.append(('sword_hoja', f'box(1.30, 0.50, 8.20) | bevel("all", 0.18) | rot(0, 0, 90) | {acero}'
                               f' | move({ax - 0.47*gr:.2f}, -0.55, {3.68 + GRIP:.2f}) | group("g/sword_hoja")'))
    out.append(('sword_guarda', f'box(2.20, 0.90, 0.70) | bevel("all", 0.20) | rot(0, 0, 90) | {oro}'
                                 f' | move({ax - 0.47*gr:.2f}, -0.55, {7.78 + GRIP:.2f}) | group("g/sword_guarda")'))
    out.append(('sword_mango', f'cyl(0.50, 2.35, segs=8) | {cuero}'
                                f' | move({ax - 0.47*gr:.2f}, -0.55, {8.95 + GRIP:.2f}) | group("g/sword_mango")'))
    out.append(('sword_pomo', f'revolve([(0,-1),(0.6,-0.7),(1,0),(0.6,0.7),(0,1)], segs=8)'
                               f' | scale(0.75,0.75,0.75) | {oro}'
                               f' | move({ax - 0.47*gr:.2f}, -0.55, {10.25 + GRIP:.2f}) | group("g/sword_pomo")'))

    # Escudo redondo: SE PORTA EN EL ANTEBRAZO, pegado a su cara externa, y con
    # la cara mirando AL COSTADO, no al frente. De frente solo se ve el canto:
    # un escudo embrazado no va plantado como una bandeja delante del pecho.
    # +70% de diámetro (radio 3,20 -> 5,44).
    sx = -(ax + 0.95)
    R = 3.20 * 1.70
    out.append(('escudo', f'cyl({R:.2f}, 1.20, segs=16) | rot(0,90,0) | {hierro}'
                           f' | move({sx:.2f}, -0.55, 12.00) | group("g/escudo")'))
    out.append(('escudo_campo', f'cyl({R*0.80:.2f}, 1.45, segs=16) | rot(0,90,0) | {mat("tela", (0.52,0.11,0.12), rough=0.92)}'
                                 f' | move({sx - 0.42:.2f}, -0.55, 12.00) | group("g/escudo_campo")'))
    out.append(('escudo_umbo', f'revolve([(0,-1),(0.6,-0.7),(1,0),(0.6,0.7),(0,1)], segs=8)'
                                f' | scale({0.85*1.70:.2f},{0.85*1.70:.2f},{0.85*1.70:.2f}) | rot(0,90,0) | {oro}'
                                f' | move({sx - 0.80:.2f}, -0.55, 12.00) | group("g/escudo_umbo")'))

    # escudo a la ESPALDA (misma pieza, espejada en y y centrada). Se muestra
    # cuando el personaje no está peleando: llevar el escudo embrazado todo el
    # rato tiene el mismo problema que la espada desenvainada.
    for nombre, yy, rr in (('espalda', 1.55, 5.44), ('espalda_campo', 1.95, 4.34), ('espalda_umbo', 2.40, None)):
        if rr is None:
            out.append((nombre, f'revolve([(0,-1),(0.6,-0.7),(1,0),(0.6,0.7),(0,1)], segs=8)'
                                f' | scale(1.45,1.45,1.45) | {oro}'
                                f' | move(0, {yy:.2f}, 15.50) | group("g/espalda")'))
        else:
            material = hierro if nombre == 'espalda' else mat('tela', (0.52, 0.11, 0.12), rough=0.92)
            grosor = 0.95 if nombre == 'espalda' else 1.25
            out.append((nombre, f'cyl({rr}, {grosor}, segs=16) | rot(90,0,0) | {material}'
                                f' | move(0, {yy:.2f}, 15.50) | group("g/espalda")'))

    # vaina al costado izquierdo. La espada se dibuja en la mano solo al pelear;
    # el resto del tiempo va envainada, y para eso hace falta que se vea la vaina
    # (si no, el tipo camina desarmado y le aparece una espada de la nada).
    # Pivota en la cadera, no en el pecho: si colgara del torso, al inclinarse
    # hacia delante la vaina saldría volando hacia atrás.
    # Va gruesa y pegada al muslo: fina y separada parecía un cuchillo flotando.
    vaina = esculpir([
        (Z['cadera'] + 1.20, 0.86*gr, 0.50*gr, -P['cadera']*0.86, 0.30),
        (Z['cadera'] - 1.80, 0.80*gr, 0.46*gr, -P['cadera']*0.94, 0.55),
        (Z['cadera'] - 4.60, 0.62*gr, 0.36*gr, -P['cadera']*1.04, 0.95),
        (Z['cadera'] - 7.60, 0.34*gr, 0.22*gr, -P['cadera']*1.14, 1.30),
    ])
    out.append(('vaina', f'loft({formato_loft(vaina)}) | smooth(40) | {cuero} | group("g/vaina")'))
    # boquilla y contera: sin ellas el loft se lee como un palo
    for nombre, x_, y_, zz, rr, rz in (
            ('vaina_boquilla', -P['cadera']*0.865, 0.31, Z['cadera'] + 1.05, 0.97, 0.26),
            ('vaina_contera',  -P['cadera']*1.135, 1.29, Z['cadera'] - 7.45, 0.42, 0.20)):
        out.append((nombre, f'revolve([(0,-1),(0.55,-0.84),(0.9,-0.44),(1,0),(0.9,0.44),(0.55,0.84),(0,1)], segs=12)'
                            f' | scale({rr*gr:.3f}, {rr*0.62*gr:.3f}, {rz*gr:.3f}) | {oro}'
                            f' | move({x_:.2f}, {y_:.2f}, {zz:.2f}) | group("g/vaina")'))
    # ---- armadura de placas: AROS alrededor del miembro, no cajas delante ----
    # Medido sobre el cuerpo: muslo 3,64 de ancho, espinilla 2,60, brazo 2,88,
    # antebrazo 2,20. Una placa plana de 2,35 delante del muslo deja el 35% del
    # ancho y el 100% de detras al aire. El aro lo rodea entero y no se despega.
    cuero2 = mat('cuero2', (0.44, 0.30, 0.18), rough=0.85)
    lana = mat('lana', (0.55, 0.33, 0.20), rough=0.95)
    cx_leg = P['cadera'] * 0.60
    ax = P['hombros'] * 0.96
    cx_arm = ax - 0.47 * gr      # centro del antebrazo (en el loft, x = borde)

    # gorjal: el hueco entre el casco y el peto. Viaja con el casco.
    gorjal = esculpir([
        (Z['cuello'] - 1.30, P['cuello'] * 1.62, P['cuello'] * 1.50, 0, 0),
        (Z['cuello'] - 0.10, P['cuello'] * 1.96, P['cuello'] * 1.80, 0, 0),
        (Z['cuello'] + 1.15, P['cuello'] * 1.88, P['cuello'] * 1.72, 0, 0),
    ])
    out.append(('gorjal', f'loft({formato_loft(gorjal)}) | smooth(50) | {acero} | group("g/casco")'))

    for l, s_ in (('l', -1), ('r', 1)):
        lado = 'L' if s_ < 0 else 'R'

        # --- pierna -------------------------------------------------------
        # quijote: aro del muslo, de encima de la rodilla a la cadera
        quijo = esculpir([
            (Z['rodilla'] + 0.30, 1.54*gr, 1.64*gr, s_*cx_leg, 0),
            (Z['rodilla'] + 2.30, 1.92*gr, 2.00*gr, s_*cx_leg, 0),
            (Z['cadera'] - 0.25, 2.02*gr, 2.08*gr, s_*cx_leg, 0),
            (Z['cadera'] + 0.55, 1.74*gr, 1.80*gr, s_*cx_leg, 0),
        ])
        out.append((f'quijote_{l}', f'loft({formato_loft(quijo)}) | smooth(52) | {acero} | group("g/fald{lado}")'))
        # escarcela: segunda capa delante, colgando del cinturon
        out.append((f'escarcela_{l}',
                    f'box({2.05*gr:.2f}, 0.60, 2.55) | bevel("all", 0.22) | {acero}'
                    f' | rot(-13, {s_*-3}, 0) | move({s_*cx_leg:.2f}, {-P["pecho"]*0.66:.2f}, {Z["cadera"]-0.85:.2f}) | group("g/fald{lado}")'))
        # rodillera: copa sobre la rodilla, mirando al frente
        out.append((f'rodillera_{l}',
                    f'revolve([(0,0),(1.00,0.12),(0.96,0.40),(0.76,0.70),(0.44,0.90),(0,1.00)], segs=12)'
                    f' | scale({1.62*gr:.2f}, {1.62*gr:.2f}, {1.15*gr:.2f}) | {hierro}'
                    f' | rot(90,0,0) | move({s_*cx_leg:.2f}, {-0.55*gr:.2f}, {Z["rodilla"]+0.10:.2f}) | group("g/greb{lado}")'))
        # greba: aro de la espinilla
        greba = esculpir([
            (Z['tobillo'] + 0.25, 1.16*gr, 1.26*gr, s_*cx_leg, 0),
            (Z['tobillo'] + 2.60, 1.24*gr, 1.34*gr, s_*cx_leg, 0),
            (Z['rodilla'] - 0.90, 1.36*gr, 1.46*gr, s_*cx_leg, 0),
            (Z['rodilla'] + 0.15, 1.54*gr, 1.62*gr, s_*cx_leg, 0),
        ])
        out.append((f'greba_{l}', f'loft({formato_loft(greba)}) | smooth(52) | {acero} | group("g/greb{lado}")'))
        # cresta de la greba: sin ella el aro es un tubo
        out.append((f'greba_{l}_cresta',
                    f'box({0.44*gr:.2f}, 0.55, {Z["rodilla"]-Z["tobillo"]-1.10:.2f}) | bevel("all", 0.16) | {acero}'
                    f' | move({s_*cx_leg:.2f}, {-1.28*gr:.2f}, {Z["tobillo"]+1.10:.2f}) | group("g/greb{lado}")'))
        # --- pie: sabaton de cuatro piezas (cuerpo, suela, puntera, tacon) ---
        bota = esculpir([
            (-0.10, 1.16*gr, 2.24*gr, s_*cx_leg, -0.95),
            (0.50,  1.34*gr, 2.44*gr, s_*cx_leg, -1.05),
            (1.25,  1.26*gr, 2.06*gr, s_*cx_leg, -0.80),
            (1.95,  1.08*gr, 1.44*gr, s_*cx_leg, -0.30),
        ])
        out.append((f'bota_{l}', f'loft({formato_loft(bota)}) | smooth(50) | {cuero2} | group("g/bot{lado}")'))
        out.append((f'bota_{l}_suela',
                    f'box({2.62*gr:.2f}, 4.95, 0.34) | bevel("all", 0.14) | {mat("suela", (0.20,0.14,0.10), rough=0.95)}'
                    f' | move({s_*cx_leg:.2f}, -0.95, 0.16) | group("g/bot{lado}")'))
        out.append((f'bota_{l}_puntera',
                    f'box({2.34*gr:.2f}, 1.30, 0.90) | bevel("all", 0.26) | {cuero2}'
                    f' | move({s_*cx_leg:.2f}, -2.55, 0.72) | group("g/bot{lado}")'))
        out.append((f'bota_{l}_tacon',
                    f'box({1.85*gr:.2f}, 1.10, 1.05) | bevel("all", 0.22) | {hierro}'
                    f' | move({s_*cx_leg:.2f}, 0.75, 0.62) | group("g/bot{lado}")'))

        # --- brazo --------------------------------------------------------
        # hombrera: MAS GRANDE (0,47 -> 0,62 del ancho de hombros) y dos lames
        rh = P['hombros'] * 0.62
        out.append((f'hombrera_{l}',
                    f'revolve([(0,0),(1.00,0.10),(0.97,0.36),(0.78,0.70),(0.48,0.92),(0,1.00)], segs=16)'
                    f' | scale({rh:.2f}, {rh:.2f}, {rh*0.98:.2f}) | {acero}'
                    f' | rot(0, {s_*-14}, 0) | move({s_*(ax - 0.05):.2f}, -0.10, {Z["hombro"]+0.10:.2f}) | group("g/homT")'))
        for i, (rr, zz, ang) in enumerate(((0.90, -0.90, 26), (0.78, -1.85, 40))):
            out.append((f'hombrera_{l}_lame{i}',
                        f'revolve([(0,0),(1.00,0.14),(0.92,0.46),(0.60,0.68),(0,0.76)], segs=12)'
                        f' | scale({rh*rr:.2f}, {rh*rr:.2f}, {rh*0.62:.2f}) | {hierro}'
                        f' | rot(0, {s_*-ang}, 0) | move({s_*(ax + 0.30):.2f}, -0.05, {Z["hombro"]+zz:.2f}) | group("g/homT")'))
        # rerebrazal: aro del brazo, de debajo de la hombrera al codo
        bracA = esculpir([
            (Z['codo'] - 0.65, 1.24*gr, 1.24*gr, s_*ax, 0),
            (Z['codo'] + 1.60, 1.34*gr, 1.34*gr, s_*ax, 0),
            (Z['hombro'] - 1.30, 1.62*gr, 1.60*gr, s_*(ax - 0.10), 0),
            (Z['hombro'] - 0.55, 1.55*gr, 1.52*gr, s_*(ax - 0.20), 0),
        ])
        out.append((f'rerebrazal_{l}', f'loft({formato_loft(bracA)}) | smooth(52) | {acero} | group("g/homA{lado}")'))
        # codal: copa del codo
        out.append((f'codal_{l}',
                    f'revolve([(0,0),(1.00,0.12),(0.96,0.40),(0.74,0.68),(0.42,0.88),(0,1.00)], segs=12)'
                    f' | scale({1.55*gr:.2f}, {1.55*gr:.2f}, {1.05*gr:.2f}) | {hierro}'
                    f' | rot(0, {s_*-90}, 0) | move({s_*(ax + 0.55):.2f}, 0, {Z["codo"]:.2f}) | group("g/brac{lado}")'))
        # brazal: aro del antebrazo, entero hasta la muneca
        bracF = esculpir([
            (Z['muneca'] + 0.10, 0.98*gr, 0.98*gr, s_*ax, 0),
            (Z['muneca'] + 1.60, 1.04*gr, 1.04*gr, s_*ax, 0),
            (Z['codo'] - 0.60, 1.20*gr, 1.20*gr, s_*ax, 0),
            (Z['codo'] + 0.55, 1.34*gr, 1.34*gr, s_*ax, 0),
        ])
        out.append((f'brazal_{l}', f'loft({formato_loft(bracF)}) | smooth(52) | {acero} | group("g/brac{lado}")'))
        # guantelete: bocamanga + placa del dorso de la mano
        out.append((f'guantelete_{l}_boca',
                    f'revolve([(0,0),(1.00,0.10),(0.98,0.30),(0,0.42)], segs=12)'
                    f' | scale({1.32*gr:.2f}, {1.32*gr:.2f}, {1.10*gr:.2f}) | {hierro}'
                    f' | move({s_*ax:.2f}, 0, {Z["muneca"]+0.15:.2f}) | group("g/guant{lado}")'))
        out.append((f'guantelete_{l}_dorso',
                    f'box({1.95*gr:.2f}, {1.30*gr:.2f}, {1.75*gr:.2f}) | bevel("all", 0.34) | {acero}'
                    f' | move({s_*ax:.2f}, {-0.78*gr:.2f}, {Z["muneca"]-0.55:.2f}) | group("g/guant{lado}")'))
        # correa de la mochila
        out.append((f'mochila_correa_{l}',
                    f'box(0.58, 0.34, 6.40) | bevel("all", 0.12) | {cuero2}'
                    f' | rot(-14, 0, 0) | move({s_*1.62:.2f}, {-P["pecho"]*1.06:.2f}, {Z["cintura"]+2.30:.2f}) | group("g/mochila")'))

    # --- mochila ---------------------------------------------------------
    out.append(('mochila', f'box({4.10*gr:.2f}, 2.45, 5.00) | bevel("all", 0.45) | {cuero2}'
                           f' | move(0, {P["pecho"]*1.48:.2f}, {Z["cintura"]+1.95:.2f}) | group("g/mochila")'))
    out.append(('mochila_tapa', f'box({3.62*gr:.2f}, 2.20, 1.10) | bevel("all", 0.30) | {cuero}'
                                f' | move(0, {P["pecho"]*1.50:.2f}, {Z["cintura"]+4.20:.2f}) | group("g/mochila")'))
    out.append(('mochila_manta', f'cyl(0.88, {3.70*gr:.2f}, segs=10) | rot(90,0,0) | {lana}'
                                 f' | move(0, {P["pecho"]*1.40:.2f}, {Z["cintura"]+5.00:.2f}) | group("g/mochila")'))

    return out



# ---------------------------------------------------------------- items
#
# Un item NO es "de guerrero" o "de mago": es una pieza con RANURA y MATERIAL.
# Cualquier cuerpo puede llevarla — un guerrero con capirote, un mago con
# casco. La ranura dice a qué hueso va (el juego ya enruta por el nombre de la
# pieza) y el material manda en el color.
#
# Cada item se exporta a su propio .forma/.glb, de modo que el juego carga el
# cuerpo y encima los items que lleve puestos.

RANURAS = ('cabeza', 'cuello', 'torso', 'espalda', 'hombros', 'brazos', 'manos',
           'cintura', 'cadera', 'muslo', 'rodilla', 'espinilla', 'pies', 'arma', 'escudo')

# prefijo de la pieza -> (id del item, ranura). Gana el primer prefijo que encaje.
CATALOGO = [
    ('casco',      'casco_acero',       'cabeza'),
    ('capirote',   'capirote_tela',     'cabeza'),
    ('capucha',    'capucha_cuero',     'cabeza'),
    ('peto',       'peto_acero',        'torso'),
    ('faldar',     'peto_acero',        'torso'),
    ('gorjal',     'gorjal_acero',      'cuello'),
    ('tunica',     'tunica_tela',       'torso'),
    ('gambeson',   'gambeson_tela',     'torso'),
    ('espalda',    'espaldar_acero',    'espalda'),
    ('hombrera',   'hombreras_acero',   'hombros'),
    ('rerebrazal', 'brazales_acero',    'brazos'),
    ('codal',      'brazales_acero',    'brazos'),
    ('brazal',     'brazales_acero',    'brazos'),
    ('guantelete', 'guanteletes_acero', 'manos'),
    ('quijote',    'quijotes_acero',    'muslo'),
    ('escarcela',  'quijotes_acero',    'muslo'),
    ('rodillera',  'rodilleras_acero',  'rodilla'),
    ('greba',      'grebas_acero',      'espinilla'),
    ('bota',       'botas_cuero',       'pies'),
    ('mochila',    'mochila_cuero',     'espalda'),
    ('capa',       'capa_tela',         'espalda'),
    ('cinturon',   'cinturon_cuero',    'cintura'),
    ('sword',      'espada_acero',      'arma'),
    ('falchion',   'falchion_acero',    'arma'),
    ('vaina',      'vaina_cuero',       'cadera'),
    ('baston',     'baston_madera',     'arma'),
    ('arco',       'arco_madera',       'arma'),
    ('carcaj',     'carcaj_cuero',      'espalda'),
    ('escudo',     'escudo_acero',      'escudo'),
]


CABEZAS = ('casco_', 'capirote_', 'capucha_')


def si_es_cabeza(nombre, op):
    """Los items que se ponen en la cabeza tienen que encogerse igual que ella,
    o el casco se queda flotando tres unidades por encima del craneo."""
    return encoger_cabeza(op) if nombre.startswith(CABEZAS) else op


def item_de(nombre):
    """Item y ranura de una pieza por su nombre. None si es cuerpo."""
    for prefijo, item, ranura in CATALOGO:
        if nombre.startswith(prefijo):
            return item, ranura
    return None, None


def item_ropajes(P, f):
    """Items que no son de acero: tela y cuero. Los que distinguen clase sin
    atarse a ella: el capirote y la túnica larga los puede llevar un guerrero."""
    out = []
    k = P['cabeza']
    tela_mago = mat('tela_mago', (0.24, 0.22, 0.36), rough=0.94)
    tela = mat('tela', (0.30, 0.25, 0.21), rough=0.95)
    cuero = mat('cuero', (0.41, 0.27, 0.15), rough=0.88)
    madera = mat('madera', (0.42, 0.28, 0.13), rough=0.86)
    zc = Z['coronilla']

    # --- capirote de tela: ala ancha + copa alta inclinada atrás + punta caída
    out.append(('capirote_ala', f'{cono(3.50, 3.22, 0.30, 18)} | {tela_mago}'
                                f' | move(0, 0.30, {zc - 0.55:.2f}) | group("g/capirote")'))
    out.append(('capirote_copa', f'{cono(2.10, 0.34, 5.40, 14)} | {tela_mago}'
                                 f' | rot(-8, 0, 0) | move(0, 0.55, {zc - 0.55:.2f}) | group("g/capirote")'))
    out.append(('capirote_punta', f'{cono(0.36, 0.09, 1.30, 10)} | {tela_mago}'
                                  f' | rot(-58, 0, 0) | move(0, 1.85, {zc + 4.05:.2f}) | group("g/capirote")'))

    # --- capucha de cuero: casquete atrasado (la cara queda fuera) + esclavina
    # Capucha grande de verdad: la primera versión quedaba dentro del pelo y
    # solo asomaba un ribete en el cuello. Va por FUERA del pelo (radio 1,6x el
    # cráneo) y desplazada atrás, así el óvalo de la abertura deja la cara
    # dentro y la caperuza cae sobre los hombros.
    # Alturas relativas a la CABEZA, no al cuerpo: la capucha se forja en el
    # espacio de antes de encoger (barbilla 20,8 - coronilla 26,8) y luego pasa
    # por encoger_cabeza como el resto. Mezclar Z['hombro'] (que ahora está a
    # 21,7) con estas daba anillos invertidos.
    capucha = esculpir([
        (Z['barbilla'] - 4.2,  3.00 * k, 2.95 * k, 0, 0.95),   # esclavina sobre el pecho
        (Z['barbilla'] - 2.2,  3.30 * k, 3.15 * k, 0, 1.20),
        (Z['barbilla'] - 1.0,  3.50 * k, 3.25 * k, 0, 1.55),
        (Z['barbilla'] + 0.1,  3.55 * k, 3.05 * k, 0, 1.85),   # borde bajo de la abertura
        (Z['ojos'],            3.50 * k, 2.90 * k, 0, 2.05),   # fondo de la abertura
        (Z['sien'] + 1.1,      3.35 * k, 2.70 * k, 0, 0.55),   # la frente ya va cubierta
        (Z['coronilla'] - 0.8, 2.90 * k, 2.45 * k, 0, 0.15),
        (Z['coronilla'] + 0.2, 2.10 * k, 1.85 * k, 0, 0.15),
        (Z['coronilla'] + 0.9, 1.15 * k, 1.00 * k, 0, 0.20),
    ])
    out.append(('capucha', f'loft({formato_loft(capucha)}) | smooth(56) | {cuero} | group("g/capucha")'))
    esclavina = esculpir([
        (Z['hombro'] - 1.9, P['hombros'] * 1.14, P['pecho'] * 1.16, 0, 0.15),
        (Z['hombro'] - 0.5, P['hombros'] * 1.02, P['pecho'] * 1.06, 0, 0.10),
        (Z['hombro'] + 0.6, P['cuello'] * 1.60, P['cuello'] * 1.45, 0, 0.05),
    ])
    out.append(('capucha_esclavina', f'loft({formato_loft(esclavina)}) | smooth(52) | {cuero}'
                                     f' | group("g/capucha")'))

    # --- túnica larga de tela: del pecho a los tobillos, con vuelo
    # Túnica recta, no campana: con el vuelo de antes el dobladillo se comía
    # las manos y el arma iba dentro de la tela.
    tunica = esculpir([
        (Z['tobillo'] + 0.4, P['cadera'] * 1.08, P['pecho'] * 0.95, 0, 0),
        (Z['rodilla'],       P['cadera'] * 1.06, P['pecho'] * 0.94, 0, 0),
        (Z['cadera'] + 0.6,  P['cadera'] * 1.02, P['pecho'] * 0.92, 0, 0),
        (Z['cintura'] - 0.4, P['cintura'] * 1.02, P['pecho'] * 0.84, 0, -0.06 * P.get('busto', 0)),
        (Z['pecho'] - 0.6,   P['cintura'] + 0.55, P['pecho'] * 1.00, 0, -0.12 * P.get('busto', 0)),
        (Z['pecho'] + 1.2,   P['hombros'] * 0.90, P['pecho'] * 0.98, 0, 0),
    ])
    out.append(('tunica', f'loft({formato_loft(tunica)}) | smooth(58) | {tela} | group("g/tunica")'))

    # --- cinturón de cuero sobre la cintura
    out.append(('cinturon', f'cyl(2.62, 0.80, segs=16) | {cuero} | move(0, 0, {Z["cintura"] - 0.30:.2f})'
                            f' | group("g/cinturon")'))

    # --- arco de madera: arma de arquero, sin clase
    # Curva por tramos (dos limbos y el puño) más la cuerda. Va a la mano
    # derecha como cualquier arma.
    ax = P['hombros'] * 0.96
    zc_mano = Z['muneca']
    # Un arco de verdad ocupa media persona: con 3,4 por limbo parecía un
    # palito. Dos limbos de 5,6 más el puño = 12 unidades en una figura de 26.
    # La panza del arco mira al BLANCO y la cuerda queda detrás (lado del
    # arquero): con las puntas hacia delante el arco se leía del revés.
    for nombre, dz, giro, largo in (('arco_limbo_sup', 2.95, -22, 5.60),
                                    ('arco_limbo_inf', -2.95, 22, 5.60)):
        out.append((nombre,
                    f'box(0.34, 0.62, {largo}) | bevel("all", 0.12) | {madera}'
                    f' | rot({giro}, 0, 0) | move({ax + 0.78:.2f}, {-0.55 - abs(dz) * 0.30:.2f}, {zc_mano + dz:.2f})'
                    f' | group("g/arco")'))
    out.append(('arco_puno', f'box(0.44, 0.80, 1.30) | bevel("all", 0.16) | {madera}'
                             f' | move({ax + 0.78:.2f}, -1.20, {zc_mano:.2f}) | group("g/arco")'))
    out.append(('arco_cuerda', f'box(0.08, 0.08, 11.60) | {mat("cuerda", (0.82, 0.78, 0.64), rough=0.95)}'
                              f' | move({ax + 0.78:.2f}, -0.42, {zc_mano:.2f}) | group("g/arco")'))

    # --- carcaj de cuero a la espalda, con flechas asomando
    out.append(('carcaj', f'cyl(0.62, 3.60, segs=10) | {cuero} | rot(16, 0, 0)'
                          f' | move({-P["hombros"] * 0.72:.2f}, {P["pecho"] * 1.38:.2f}, {Z["pecho"] + 1.30:.2f})'
                          f' | group("g/carcaj")'))
    for i, dx in enumerate((-0.22, 0.0, 0.22)):
        out.append((f'carcaj_flecha_{i}', f'cyl(0.055, 1.45, segs=6) | {madera}'
                                          f' | rot(16, 0, 0)'
                                          f' | move({-P["hombros"] * 0.72 + dx:.2f}, {P["pecho"] * 1.38 - 0.30:.2f}, {Z["pecho"] + 3.25:.2f})'
                                          f' | group("g/carcaj")'))

    # --- bastón de madera en la mano derecha
    bx = P['hombros'] * 0.96 + 0.18
    out.append(('baston', f'cyl(0.15, 25.5, segs=8) | {madera} | move({bx:.2f}, -0.45, 13.9) | group("g/baston")'))
    out.append(('baston_puno', f'revolve([(0,0),(0.42,0),(0.46,0.5),(0.20,0.95),(0,1.15)], segs=10) | {madera}'
                                f' | move({bx:.2f}, -0.45, 25.9) | group("g/baston")'))
    # --- gambesón de tela: caparazón acolchado para el torso -----------------
    # Ranura torso, material TELA. Va por FUERA de la túnica (cuyo radio máximo
    # es P['hombros']*0.90 y P['pecho']*0.98): sin esa holgura el dobladillo de
    # la túnica se lo comía y solo asomaban las costuras. Los anillos alternan
    # +4 % para que se lea el acolchado por franjas, no un tubo liso.
    lino = mat('tela_lino', (0.56, 0.48, 0.33), rough=0.96)
    acero_f = mat('acero', (0.60, 0.64, 0.70), metal=0.75, rough=0.34)
    oro_f = mat('oro', (0.82, 0.66, 0.22), metal=0.90, rough=0.28)
    acolchado = esculpir([
        (Z['cadera'] - 1.60, P['cadera'] * 1.16, P['pecho'] * 1.14, 0, 0),
        (Z['cadera'] + 0.30, P['cadera'] * 1.19, P['pecho'] * 1.16, 0, 0),
        (Z['cintura'] - 0.60, P['cintura'] * 1.04, P['pecho'] * 1.10, 0, 0),
        (Z['cintura'] + 0.60, P['cintura'] * 1.09, P['pecho'] * 1.14, 0, 0),
        (Z['pecho'] - 1.10, P['cintura'] + 0.80, P['pecho'] * 1.11, 0, -0.06 * P.get('busto', 0)),
        (Z['pecho'] + 0.30, P['cintura'] + 1.15, P['pecho'] * 1.16, 0, -0.10 * P.get('busto', 0)),
        (Z['pecho'] + 1.60, P['hombros'] * 1.00, P['pecho'] * 1.10, 0, 0),
        # hombrera del gambesón: la bola del hombro mide 4,53 de radio alcanzado
        # (rótula de 1,05 en x 3,475). Con el borde a 3,40 la piel asomaba 1,1
        # por encima del paño; este anillo la cubre.
        (Z['hombro'], P['hombros'] * 1.27, P['pecho'] * 1.06, 0, 0),
        (Z['cuello'] + 0.10, P['cuello'] * 1.95, P['cuello'] * 1.70, 0, 0),
    ])
    out.append(('gambeson', f'loft({formato_loft(acolchado)}) | smooth(56) | {lino} | group("g/gambeson")'))
    # cuello alto del gambesón: cierra el hueco entre la prenda y la barbilla
    out.append(('gambeson_cuello',
                f'cyl({P["cuello"] * 1.72:.2f}, 1.10, segs=16) | {lino}'
                f' | move(0, 0, {Z["cuello"] - 0.75:.2f}) | group("g/gambeson")'))
    # faldón acolchado: cubre la cadera por fuera de la túnica
    faldon_g = esculpir([
        (Z['cadera'] - 3.20, P['cadera'] * 1.10, P['pecho'] * 1.08, 0, 0),
        (Z['cadera'] - 1.60, P['cadera'] * 1.17, P['pecho'] * 1.14, 0, 0),
        (Z['cadera'] + 0.10, P['cadera'] * 1.21, P['pecho'] * 1.16, 0, 0),
    ])
    out.append(('gambeson_faldon', f'loft({formato_loft(faldon_g)}) | smooth(52) | {lino} | group("g/gambeson")'))
    # cordones del pecho: dos líneas de costura, sin ellas el loft es un saco
    for i, zz in enumerate((Z['pecho'] - 0.4, Z['pecho'] - 2.6)):
        out.append((f'gambeson_cordon_{i}',
                    f'cyl(0.10, {P["pecho"] * 1.16 * 2 * 0.86:.2f}, segs=6) | rot(0, 90, 0)'
                    f' | {mat("cordel", (0.30, 0.26, 0.18), rough=0.95)}'
                    f' | move(0, {-P["pecho"] * 0.92:.2f}, {zz:.2f}) | group("g/gambeson")'))

    # --- falchion de acero: hoja ANCHA y CORTA, filo único --------------------
    # Distinto de la espada recta (1,30 de ancho y 8,20 de largo): 2,36 de
    # panza y 7,40 de largo, con el vientre ancho hacia la punta. El loft da la
    # silueta curva; con una caja salía otra espada recta más gorda.
    ax_f = P['hombros'] * 0.96
    hoja_f = esculpir([
        (0.70, 0.14, 0.10, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (1.80, 0.62, 0.15, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (3.20, 1.02, 0.18, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (4.70, 1.18, 0.19, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (6.10, 1.08, 0.20, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (7.40, 0.84, 0.21, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
        (7.95, 0.64, 0.22, ax_f - 0.47 * P.get('grosor', 1.00), -0.55),
    ])
    out.append(('falchion_hoja', f'loft({formato_loft(hoja_f)}) | smooth(48) | {acero_f}'
                                 f' | group("g/falchion_hoja")'))
    out.append(('falchion_guarda', f'box(2.60, 0.86, 0.52) | bevel("all", 0.18) | {oro_f}'
                                   f' | move({ax_f - 0.47 * P.get("grosor", 1.00):.2f}, -0.55, {7.78 + 0.69:.2f})'
                                   f' | group("g/falchion_guarda")'))
    out.append(('falchion_mango', f'cyl(0.50, 2.35, segs=8) | {cuero}'
                                  f' | move({ax_f - 0.47 * P.get("grosor", 1.00):.2f}, -0.55, {8.95 + 0.69:.2f})'
                                  f' | group("g/falchion_mango")'))
    out.append(('falchion_pomo', f'revolve([(0,-1),(0.6,-0.7),(1,0),(0.6,0.7),(0,1)], segs=8)'
                                 f' | scale(0.75,0.75,0.75) | {oro_f}'
                                 f' | move({ax_f - 0.47 * P.get("grosor", 1.00):.2f}, -0.55, {10.25 + 0.69:.2f})'
                                 f' | group("g/falchion_pomo")'))

    return out


def generar(genero, salida, spec=None, items_dir=None, cuerpo_solo=False):
    global ESCALA_CABEZA_ACTUAL
    ESCALA_CABEZA_ACTUAL = ESCALA_CABEZA          # humanos: 6,5 cabezas
    fijar_cuerpo()
    P = dict(BASE); P.update(PERFILES[genero]); P['_f'] = (genero == 'f')
    # spec: diccionario con los mismos nombres que BASE/PERFILES. Todo lo que
    # empieza por _ es interno (materiales) y no se deja sobrescribir.
    if spec:
        P.update({k: v for k, v in spec.items() if not k.startswith('_')})
    P['_piel'] = PIEL_F if P['_f'] else PIEL
    # cabeza sin nariz ni boca base: esas van como variantes con nombre propio
    base = [(n, e) for n, e in cabeza(P, 'corto', 'recta', 'neutra', 'marron') if n not in ('nariz', 'boca')]
    P['tunica'] = True
    piezas = cuerpo(P, P['_f']) + base

    # una variante por nodo: el juego enciende la que toque, sin reexportar
    for estilo in ('corto', 'largo', 'coleta', 'mohawk'):
        piezas += [(f'pelo_{estilo}__{n}', e) for n, e in piezas_pelo(P, estilo, P['cabeza'])]
    for tipo in ('recta', 'respingona', 'ancha'):
        piezas += [x for x in cabeza_variante_nariz(P, tipo)]
    for tipo in ('fina', 'neutra', 'carnosa'):
        piezas += [x for x in cabeza_variante_boca(P, tipo)]
    if not cuerpo_solo:
        piezas += equipo(P, P['_f'])

    cab = ['units("mm")', '',
           f'# generado por forja.py — genero={genero}', '# no editar a mano: cambia los parámetros del perfil y regenera', '']
    for nombre, expr in piezas:
        cab.append(f'{nombre} = {expr}\n')
    open(f'{salida}.forma', 'w').write("\n".join(cab))

    # --- un .forma por item, con su ranura y su material -------------------
    if items_dir:
        import os
        os.makedirs(items_dir, exist_ok=True)
        grupos = {}
        for nombre, expr in [(n, si_es_cabeza(n, o)) for n, o in piezas + item_ropajes(P, P['_f'])]:
            it, ranura = item_de(nombre)
            if it:
                grupos.setdefault(it, {'ranura': ranura, 'piezas': []})['piezas'].append((nombre, expr))
        manifiesto = {}
        for it, datos in sorted(grupos.items()):
            lineas = ['units("mm")', '', '# item %s - ranura %s' % (it, datos['ranura']), '']
            for nombre, expr in datos['piezas']:
                lineas.append('%s = %s\n' % (nombre, expr))
            open(os.path.join(items_dir, it + '.forma'), 'w').write("\n".join(lineas))
            manifiesto[it] = dict(ranura=datos['ranura'], piezas=len(datos['piezas']),
                                  glb=it + '.glb', genero=genero)
        json.dump(manifiesto, open(os.path.join(items_dir, 'items.json'), 'w'), indent=1, sort_keys=True)

    json.dump(dict(genero=genero, z={k: round(v, 3) for k, v in Z.items()},
                   hombro_x=round(P['hombros'] * 0.96, 3),
                   cadera_x=round(P['cadera'] * 0.60, 3)),
              open(f'{salida}.joints.json', 'w'), indent=1)
    return len(piezas)


# ---------------------------------------------------------------- NPCs
#
# Mismo molde que el jugador, otra silueta. Lo que cambia de un tipo a otro:
# perfil de proporciones, color de piel, rasgos (orejas, colmillos, cuernos,
# hocico, costillas, alas) y el arma. Nada de mallas nuevas a mano.

def placa(puntos, grosor):
    """Polígono extruido a mano: loft de dos anillos iguales separados en z."""
    a = [(0.0, list(puntos)), (grosor, list(puntos))]
    return f'loft({formato_loft(a)}) | smooth(20)'


def cono(r0, r1, alto, segs=10):
    return (f'revolve([({r0:.3f},0),({r1:.3f},{alto:.2f}),(0,{alto:.2f})], segs={segs})')


def extras(tipo, P, piel, k):
    out = []
    ax = P['hombros'] * 0.96
    z_boca, z_ojo = Z['boca'], Z['ojos']

    if tipo == 'esqueleto':
        # caja torácica: aros elípticos, y columna al fondo
        for n, (z, w) in enumerate(((15.5, 1.00), (16.4, 0.97), (17.2, 0.90), (17.95, 0.78))):
            rx = P['hombros'] * 0.90 * w
            ry = P['pecho'] * 1.10 * w
            out.append((f'costilla_{n}',
                        f'revolve([(0.84,0),(1.0,0),(1.0,0.80),(0.84,0.80),(0.84,0)], segs=16)'
                        f' | scale({rx:.3f}, {ry:.3f}, 1) | {piel}'
                        f' | move(0, 0, {z:.2f}) | group("g/costilla_{n}")'))
        out.append(('columna', f'cyl(0.62, 9.0, segs=10) | {piel}'
                               f' | move(0, {P["pecho"]*0.80:.2f}, {Z["cintura"]+1.6:.2f}) | group("g/columna")'))

    elif tipo == 'orco':
        for l, s_ in (('l', -1), ('r', 1)):
            out.append((f'colmillo_{l}',
                        f'{cono(0.40, 0.05, 1.75)} | {mat("colmillo", (0.92,0.88,0.72), rough=0.30)}'
                        f' | rot(0,0,{s_*-14}) | move({s_*0.80*k:.2f}, {-1.92*k:.2f}, {z_boca-0.75:.2f}) | group("g/colmillo_{l}")'))

    elif tipo == 'minotauro':
        # cuernos en dos tramos: base ancha hacia fuera, punta hacia arriba
        for l, s_ in (('l', -1), ('r', 1)):
            out.append((f'cuerno_{l}_a',
                        f'{cono(1.05, 0.62, 2.30)} | {mat("cuerno", (0.80,0.76,0.66), rough=0.42)}'
                        f' | rot(0, {s_*-38}, 0) | move({s_*1.35*k:.2f}, {-0.35*k:.2f}, {Z["sien"]+0.10:.2f}) | group("g/cuerno_{l}_a")'))
            out.append((f'cuerno_{l}_b',
                        f'{cono(0.62, 0.08, 2.10)} | {mat("cuerno", (0.86,0.82,0.72), rough=0.36)}'
                        f' | rot(0, {s_*-16}, 0) | move({s_*2.62*k:.2f}, {-0.35*k:.2f}, {Z["sien"]+1.55:.2f}) | group("g/cuerno_{l}_b")'))
        # hocico: caja redondeada que sobresale por delante de la cara
        hz = z_boca - 0.30
        out.append(('hocico',
                    f'loft({formato_loft(esculpir([(hz-0.85, 1.15*k, 1.30*k, 0, -1.55*k),(hz+0.55, 1.55*k, 1.75*k, 0, -1.95*k),(hz+1.75, 1.35*k, 1.55*k, 0, -2.05*k)]))})'
                    f' | smooth(50) | {piel} | group("g/hocico")'))
        # pezuñas y cola
        for l, s_ in (('l', -1), ('r', 1)):
            out.append((f'pezuna_{l}',
                        f'box(2.4, 4.6, 1.9) | bevel("all", 0.55) | {mat("pezuna", (0.16,0.13,0.11), rough=0.60)}'
                        f' | move({s_*P["cadera"]*0.60:.2f}, -1.30, 0.90) | group("g/pezuna_{l}")'))
        out.append(('cola', f'loft({formato_loft(esculpir([(Z["cintura"]+0.4, 0.42, 0.42, 0, 1.55),(12.6, 0.34, 0.34, 0, 2.65),(9.6, 0.24, 0.24, 0, 3.10)]))})'
                            f' | smooth(45) | {piel} | group("g/cola")'))
        out.append(('borla', f'revolve([(0,-1),(0.6,-0.7),(1,0),(0.6,0.7),(0,1)], segs=8)'
                             f' | scale(0.62,0.62,0.95) | {PELO} | move(0, 3.10, 9.10) | group("g/borla")'))

    elif tipo == 'balrog':
        for l, s_ in (('l', -1), ('r', 1)):
            out.append((f'cuerno_{l}_a',
                        f'{cono(1.20, 0.72, 2.60)} | {mat("cuerno_b", (0.10,0.09,0.09), rough=0.55)}'
                        f' | rot(-18, {s_*-30}, 0) | move({s_*1.45*k:.2f}, {0.45*k:.2f}, {Z["sien"]-0.10:.2f}) | group("g/cuerno_{l}_a")'))
            out.append((f'cuerno_{l}_b',
                        f'{cono(0.72, 0.08, 2.30)} | {mat("cuerno_b", (0.14,0.12,0.12), rough=0.50)}'
                        f' | rot(-40, {s_*-22}, 0) | move({s_*2.75*k:.2f}, {1.35*k:.2f}, {Z["sien"]+1.95:.2f}) | group("g/cuerno_{l}_b")'))
            # ala de membrana: plato poligonal, grosor mínimo
            ala = [(0.0, 0.0), (5.2, 3.1), (7.4, 1.2), (8.2, -1.9), (5.6, -3.4), (2.6, -4.1), (0.0, -2.2)]
            out.append((f'ala_{l}',
                        f'{placa([(s_*x, y) for x, y in ala], 0.30)} | {mat("membrana", (0.19,0.09,0.08), rough=0.86)}'
                        f' | rot(90, 0, 0) | move(0, {P["pecho"]*0.95:.2f}, {Z["hombro"]-1.2:.2f}) | group("g/ala_{l}")'))
    return out


NPC = {
    'goblin': dict(
        # Patas cortas y brazos largos: la muñeca queda por debajo de la
        # entrepierna, que es lo que hace que se lea bicho y no niño.
        # Espalda inclinada y brazos hasta la rodilla: la muñeca cae por debajo
        # de la entrepierna y los nudillos llegan a la altura de la rótula.
        z=dict(tobillo=1.05, rodilla=6.30, cadera=12.20, cintura=15.40, pecho=17.30,
               hombro=19.10, cuello=19.30, codo=12.90, muneca=9.30, torso_rot=20.0),
        perfil=dict(hombros=2.85, cadera=2.60, cintura=2.15, pecho=1.70, cuello=0.85,
                    mandibula=0.95, cabeza=1.18),
        piel=(0.33, 0.46, 0.25), ojos=(0.78, 0.74, 0.18), pelo='calvo', nariz='ganchuda',
        boca='carnosa', orejas='punta', ojo_r=0.34, arma='daga', escala=0.624, grosor=0.90,
        cabeza_escala=1.58, mandibula_g=1.38, colmillos=1.35, mano=1.60, boca_ancho=1.55,
        ojo_ancho=1.95, ojo_alto=1.30, ojo_sep=1.04, ojo_iris=1.45, ceja=1.30,
        cuello_ancho=3.0, sin_labios=True),
    'esqueleto': dict(
        perfil=dict(hombros=3.55, cadera=2.80, cintura=2.25, pecho=1.80, cuello=1.18, mandibula=0.92, cabeza=1.02),
        piel=(0.87, 0.85, 0.75), ojos=(0.04, 0.04, 0.04), pelo='calvo', nariz='recta', boca='fina',
        orejas='ninguna', ojo_r=0.44, arma='espada', escala=0.95, grosor=0.74, cabeza_escala=1.30),
    'orco': dict(
        perfil=dict(hombros=5.45, cadera=3.55, cintura=3.60, pecho=2.95, cuello=1.58, mandibula=1.30, cabeza=1.06),
        piel=(0.40, 0.45, 0.28), ojos=(0.80, 0.52, 0.14), pelo='coleta', nariz='ancha', boca='carnosa',
        orejas='normal', ojo_r=0.28, ceja_g=1.45, arma='hacha', escala=1.12, grosor=1.14,
        cabeza_escala=1.40),
    'minotauro': dict(
        perfil=dict(hombros=5.45, cadera=3.60, cintura=3.75, pecho=3.05, cuello=1.90, mandibula=1.30, cabeza=1.10),
        piel=(0.33, 0.21, 0.14), ojos=(0.80, 0.26, 0.10), pelo='calvo', nariz='ancha', boca='carnosa',
        orejas='normal', ojo_r=0.30, ceja_g=1.30, arma='hacha_grande', escala=1.28, grosor=1.20,
        cabeza_escala=1.41),
    'balrog': dict(
        perfil=dict(hombros=5.60, cadera=3.50, cintura=3.85, pecho=3.10, cuello=1.75, mandibula=1.20, cabeza=1.05),
        piel=(0.13, 0.08, 0.07), ojos=(1.00, 0.42, 0.06), ojo_emis=(0.55, 0.14, 0.00), pelo='calvo', nariz='ancha', boca='carnosa',
        orejas='ninguna', ojo_r=0.32, ceja_g=1.20, arma='espada_llama', escala=1.50, grosor=1.10,
        cabeza_escala=1.58),
}


def arma_npc(P, tipo):
    ax = P['hombros'] * 0.96
    x = ax + 0.75
    acero = mat('acero', (0.58, 0.62, 0.68), metal=0.70, rough=0.38)
    oxido = mat('oxido', (0.42, 0.36, 0.30), metal=0.35, rough=0.78)
    cuero = mat('cuero', (0.33, 0.22, 0.13), rough=0.88)
    madera = mat('madera', (0.30, 0.21, 0.12), rough=0.90)
    fuego = mat('fuego', (0.95, 0.45, 0.08), rough=0.55, emis=(0.90, 0.28, 0.02))
    out = []
    if tipo == 'daga':
        out.append(('arma_hoja', f'box(0.95, 0.32, 3.60) | bevel("all", 0.14) | {acero}'
                                 f' | move({x:.2f}, -0.55, 8.10) | group("g/arma_hoja")'))
        out.append(('arma_mango', f'cyl(0.42, 1.60, segs=8) | {cuero}'
                                  f' | move({x:.2f}, -0.55, 10.55) | group("g/arma_mango")'))
    elif tipo == 'espada':
        out.append(('arma_hoja', f'box(1.15, 0.42, 7.20) | bevel("all", 0.16) | {oxido}'
                                 f' | move({x:.2f}, -0.55, 4.80) | group("g/arma_hoja")'))
        out.append(('arma_guarda', f'box(2.30, 0.80, 0.60) | bevel("all", 0.18) | {oxido}'
                                   f' | move({x:.2f}, -0.55, 8.55) | group("g/arma_guarda")'))
        out.append(('arma_mango', f'cyl(0.46, 1.90, segs=8) | {cuero}'
                                  f' | move({x:.2f}, -0.55, 9.80) | group("g/arma_mango")'))
    elif tipo in ('hacha', 'hacha_grande'):
        g = 1.0 if tipo == 'hacha' else 1.35
        out.append(('arma_asta', f'cyl({0.50*g:.2f}, {8.6*g:.2f}, segs=8) | {madera}'
                                 f' | move({x:.2f}, -0.55, {4.6:.2f}) | group("g/arma_asta")'))
        out.append(('arma_cabeza', f'box({2.4*g:.2f}, 0.55, {3.0*g:.2f}) | bevel("all", {0.30*g:.2f}) | {acero}'
                                   f' | move({x+0.95*g:.2f}, -0.55, {8.2*g:.2f}) | group("g/arma_cabeza")'))
    elif tipo == 'espada_llama':
        out.append(('arma_hoja', f'box(1.60, 0.55, 10.20) | bevel("all", 0.22) | {fuego}'
                                 f' | move({x:.2f}, -0.55, 3.10) | group("g/arma_hoja")'))
        out.append(('arma_hoja2', f'box(0.80, 0.35, 9.60) | bevel("all", 0.14) | {acero}'
                                  f' | move({x:.2f}, -0.55, 3.40) | group("g/arma_hoja2")'))
        out.append(('arma_guarda', f'box(3.20, 1.00, 0.80) | bevel("all", 0.26) | {mat("hierro_b", (0.18,0.17,0.17), metal=0.6, rough=0.5)}'
                                   f' | move({x:.2f}, -0.55, 8.35) | group("g/arma_guarda")'))
    return out


NPC_DIR = pathlib.Path(__file__).resolve().parent / 'npc'


def _overrides_de(tipo):
    """Overrides guardados de una especie (`npc/<tipo>.json`), o {} si no hay."""
    ruta = NPC_DIR / f'{tipo}.json'
    return json.loads(ruta.read_text()) if ruta.exists() else {}


def _aplicar_overrides(base, over):
    """Fusiona los overrides sobre una COPIA del dict de la especie.

    `z` y `perfil` se fusionan por clave; el resto (escala, piel, arma…) se
    sustituye. El dict `NPC` no se toca: el servidor genera muchas veces.
    """
    cfg = dict(base)
    for bloque in ('z', 'perfil'):
        if bloque in over:
            cfg[bloque] = {**(cfg.get(bloque) or {}), **over[bloque]}
    for k, v in over.items():
        if k not in ('z', 'perfil'):
            cfg[k] = v
    return cfg


def generar_npc(tipo, salida, con_equipo=True, overrides=None):
    """Genera un NPC. `overrides=None` lee `npc/<tipo>.json`; `{}` lo ignora."""
    global ESCALA_CABEZA_ACTUAL
    cfg = _aplicar_overrides(NPC[tipo], _overrides_de(tipo) if overrides is None else overrides)
    # Cada bicho tiene su proporción: un goblin cabezón no son 6,5 cabezas.
    # La barbilla se recoloca sola, así que agrandar la cabeza no hunde el cuello.
    ESCALA_CABEZA_ACTUAL = ESCALA_CABEZA * cfg.get('cabeza_escala', 1.0)
    fijar_cuerpo(cfg.get('z'))
    P = dict(BASE); P.update(cfg['perfil'])
    # el balrog lleva la piel con un emisivo tenue: sin él es una silueta negra
    P['_piel'] = mat('piel_' + tipo, cfg['piel'], rough=0.78, emis=cfg.get('piel_emis'))
    # blanco del ojo: el balrog no lleva globo blanco, lleva cuenca encendida
    P['_blanco'] = mat('blanco_' + tipo, cfg.get('ojo_blanco', (0.96, 0.96, 0.94)), rough=0.30,
                       emis=cfg.get('ojo_blanco_emis'))
    for k_, v_ in cfg.items():
        if k_ in ('perfil', 'piel'): continue
        P[k_] = v_
    k = P['cabeza']

    base = [(n, e) for n, e in cabeza(P, cfg['pelo'], cfg['nariz'], cfg['boca'], 'marron') if n not in ('nariz', 'boca')]
    piezas = cuerpo(P, False) + base
    piezas += [(f'pelo_{cfg["pelo"]}__{n}', e) for n, e in piezas_pelo(P, cfg['pelo'], k)]
    piezas += cabeza_variante_nariz(P, cfg['nariz'])
    piezas += cabeza_variante_boca(P, cfg['boca'])
    # Las piezas de cabeza que salen de extras() (colmillos, cuernos, orejas)
    # están en el espacio PRE-encogido de la cabeza: sin pasar por
    # encoger_cabeza() se quedaban donde estaban y flotaban sobre el cráneo.
    for n, e in extras(tipo, P, P['_piel'], k):
        piezas.append((n, encoger_cabeza(e) if n.startswith(('colmillo_', 'cuerno_', 'oreja_')) else e))
    piezas += arma_npc(P, cfg['arma'])
    if con_equipo:
        piezas += [x for x in equipo(P, False) if not x[0].startswith('sword_')]

    cab = ['units("mm")', '', f'# generado por forja.py — npc={tipo}', '# no editar a mano', '']
    for nombre, expr in piezas:
        cab.append(f'{nombre} = {expr}\n')
    open(f'{salida}.forma', 'w').write("\n".join(cab))
    json.dump(dict(tipo=tipo, z={k_: round(v_, 3) for k_, v_ in Z.items()},
                   hombro_x=round(P['hombros'] * 0.96, 3),
                   cadera_x=round(P['cadera'] * 0.60, 3),
                   escala=P['escala'], arma=cfg['arma'], pelo=cfg['pelo'],
                   nariz=cfg['nariz'], boca=cfg['boca'], ojos=P['ojos']),
              open(f'{salida}.joints.json', 'w'), indent=1)
    return len(piezas), P


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Forja de personajes: genera .forma a partir de parámetros.')
    ap.add_argument('--genero', default='m', choices=['m', 'f'])
    ap.add_argument('--salida', default='personaje')
    ap.add_argument('--npc', default=None, choices=list(NPC.keys()))
    ap.add_argument('--spec', default=None, help='JSON con los parámetros del personaje')
    ap.add_argument('--items', default=None, help='directorio donde exportar un .forma por item')
    ap.add_argument('--cuerpo-solo', action='store_true', help='cuerpo sin equipo: el equipo va aparte, como items')
    ap.add_argument('--overrides', default=None, help='JSON con ajustes de especie (solo con --npc)')
    ap.add_argument('--sin-overrides', action='store_true',
                    help='ignora npc/<tipo>.json: la especie por defecto')
    ap.add_argument('--dump-params', action='store_true',
                    help='escribe params.json con todos los parámetros y sale')
    a = ap.parse_args()

    if a.dump_params:
        P = dict(BASE); P.update(PERFILES[a.genero])
        json.dump({'genero': a.genero,
                   'cuerpo': {k: v for k, v in P.items()},
                   'estilo': dict(ESTILO),
                   'cara': dict(pelo='corto', nariz='recta', boca='neutra', ojos='marron')},
                  open('params.json', 'w'), indent=1, ensure_ascii=False)
        print('params.json escrito: edítalo y pasa --spec params.json')
    elif a.npc:
        over = None
        if a.overrides:
            over = json.load(open(a.overrides))
        elif a.sin_overrides:
            over = {}
        n, _ = generar_npc(a.npc, a.salida, overrides=over)
        print(f'{a.salida}.forma: {n} piezas (npc {a.npc})')
    else:
        spec = json.load(open(a.spec)) if a.spec else None
        if spec and 'estilo' in spec:
            ESTILO.update(spec['estilo'])          # un solo dict de estilo, global
        n = generar(a.genero, a.salida, spec.get('cuerpo') if spec else None, a.items, a.cuerpo_solo)
        print(f'{a.salida}.forma: {n} piezas')
