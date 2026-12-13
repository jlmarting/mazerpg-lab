#!/usr/bin/env python3
"""Genera el informe visual del spike y del bucle (HTML de un solo fichero).

Lee las cifras de `spike/out/{a,b,c,bucle}.json`, compone las imágenes de
evidencia (renders, superposiciones de silueta, tiras) y escribe un HTML
autosuficiente con todo embebido en base64.

Uso:
    python3 -m spike.informe_visual --salida /ruta/informe.html
    python3 -m spike.informe_visual --salida /tmp/i.html --escala 200
"""
from __future__ import annotations

import base64
import io
import json
import pathlib
import statistics as st
import sys
import tempfile

from PIL import Image

from spike import pieza

SPIKE = pathlib.Path(__file__).resolve().parent
OUT = SPIKE / "out"
NUBE = SPIKE / "out-cloud"
SONDA = SPIKE / "out-cloud-sonda"
SONDA_LOCAL = SPIKE / "out-sonda"

REF = dict(vol=190.137, size=[7.24, 4.92, 8.95], iou=1.0)
VERDE, ROJO, GRIS, FONDO = (58, 143, 90), (208, 74, 58), (74, 74, 74), (255, 255, 255)


# ------------------------------------------------------------------ imágenes
def _png_bytes(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _cargar(ruta, escala: int) -> Image.Image:
    p = pathlib.Path(ruta)
    if not p.is_absolute() and not p.exists():
        p = OUT / p
    im = Image.open(p).convert("RGB")
    return im.resize((escala, escala), Image.LANCZOS)


def superponer(ref: str, cand: str, escala: int, eje: str = "alto") -> Image.Image:
    """Siluetas alineadas: rojo = solo referencia, verde = solo candidato.

    `eje="alto"` para la vista frontal; `eje="ancho"` para la superior (donde la
    profundidad es justo lo que difiere y normalizarla escondería el error).
    """
    mr = pieza.mascara(ref)
    mc = pieza.mascara(cand)
    cr = pieza._recorte(mr)
    cc = pieza._recorte(mc)
    if cr is None or cc is None:
        return Image.new("RGB", (escala, escala), FONDO)
    if eje == "ancho":
        s = cr.width / cc.width
        cc = cc.resize((cr.width, max(1, round(cc.height * s))), Image.NEAREST)
    else:
        s = cr.height / cc.height
        cc = cc.resize((max(1, round(cc.width * s)), cr.height), Image.NEAREST)
    w, h = max(cr.width, cc.width), max(cr.height, cc.height)
    a = Image.new("L", (w, h), 0)
    a.paste(cr, ((w - cr.width) // 2, (h - cr.height) // 2))
    b = Image.new("L", (w, h), 0)
    b.paste(cc, ((w - cc.width) // 2, (h - cc.height) // 2))
    out = Image.new("RGB", (w, h), FONDO)
    op = out.load()
    pa, pb = a.load(), b.load()
    for y in range(h):
        for x in range(w):
            fa, fb = pa[x, y] > 127, pb[x, y] > 127
            if fa and fb:
                op[x, y] = GRIS
            elif fa:
                op[x, y] = ROJO
            elif fb:
                op[x, y] = VERDE
    return out.resize((escala, escala), Image.LANCZOS)


def tira(nombres: list[str], escala: int, etiquetas: list[str] | None = None) -> Image.Image:
    """Tira horizontal de imágenes con su etiqueta al pie, sobre fondo blanco."""
    alto_etq = 18
    ims = [_cargar(n, escala) for n in nombres]
    hoja = Image.new("RGB", (escala * len(ims), escala + alto_etq), FONDO)
    for i, im in enumerate(ims):
        hoja.paste(im, (i * escala, 0))
    from PIL import ImageDraw

    d = ImageDraw.Draw(hoja)
    etiquetas = etiquetas or [""] * len(ims)
    for i, e in enumerate(etiquetas):
        d.text((i * escala + 6, escala + 3), e, fill=(31, 41, 51))
    return hoja


# ------------------------------------------------------------------ datos
def cargar(nombre: str, carpeta: pathlib.Path | None = None) -> list[dict]:
    ruta = (carpeta or OUT) / f"{nombre}.json"
    return json.loads(ruta.read_text()) if ruta.exists() else []


def barras(valores: list[tuple[str, float]], *, log: bool = False,
           lo: float = 0.0, hi: float = 1.0, marca: float | None = None,
           fmt: str = "{:.2f}", cerca_de_uno: bool = False,
           ticks: tuple[float, ...] = ()) -> str:
    """Barras horizontales en SVG. `log` para magnitudes que abarcan dos órdenes.

    `cerca_de_uno`: verde solo si el valor está en la banda [0.95, 1.05]
    (para ratios donde «más» no es «mejor»).
    """
    import math

    ancho, alto_fila = 860, 30
    alto = alto_fila * len(valores) + 34
    x0, w = 150, ancho - 250
    partes = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="barras">']

    def pos(v: float) -> float:
        if not log:
            return w * ((v - lo) / (hi - lo))
        v = max(v, 1e-3)
        return w * ((math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)))

    for i, (etq, v) in enumerate(valores):
        y = 8 + i * alto_fila
        lon = max(1.0, min(w, pos(v)))
        if cerca_de_uno:
            color = "#0f766e" if 0.95 <= v <= 1.05 else "#b45309"
        else:
            color = "#0f766e" if (marca is None or v >= marca) else "#b45309"
        partes.append(f'<text x="0" y="{y + 13}" font-size="12.5" fill="#1f2933">{etq}</text>')
        partes.append(f'<rect x="{x0}" y="{y + 3}" width="{lon:.1f}" height="14" rx="2" fill="{color}" opacity=".85"/>')
        partes.append(f'<text x="{x0 + lon + 7:.1f}" y="{y + 14}" font-size="12" fill="#5b6773">{fmt.format(v)}</text>')

    if marca is not None:
        xm = x0 + max(0.0, min(w, pos(marca)))
        partes.append(f'<line x1="{xm:.1f}" y1="0" x2="{xm:.1f}" y2="{alto - 16}" stroke="#b91c1c" stroke-width="1" stroke-dasharray="3 3"/>')
        partes.append(f'<text x="{xm - 6:.1f}" y="{alto - 5}" font-size="11" fill="#b91c1c" text-anchor="end">umbral {fmt.format(marca)}</text>')
    for t in ticks:
        xt = x0 + max(0.0, min(w, pos(t)))
        partes.append(f'<line x1="{xt:.1f}" y1="0" x2="{xt:.1f}" y2="{alto - 16}" stroke="#d9d4ca" stroke-width="1"/>')
        partes.append(f'<text x="{xt + 3:.1f}" y="{alto - 5}" font-size="11" fill="#5b6773">{fmt.format(t)}</text>')
    partes.append("</svg>")
    return "".join(partes)


def cajas_svg(a: list[dict]) -> str:
    """Anchos a escala (relativos al de la referencia): se ve el «casi diez veces»."""
    unidad = 62.0
    filas = [("referencia", 1.0, True)]
    for f in a:
        if f.get("valido"):
            filas.append((f"a{f['intento']}", f["size"][0] / REF["size"][0], False))
    ancho, alto_fila = 860, 44
    alto = 22 + alto_fila * len(filas) + 10
    partes = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="anchos a escala">',
              '<text x="0" y="14" font-size="11" fill="#5b6773">ancho de cada pieza, a la misma escala (la altura no se dibuja: los tres miden 8,95)</text>']
    for i, (etq, prop, es_ref) in enumerate(filas):
        y = 26 + i * alto_fila
        w = min(ancho - 300, prop * unidad)
        color = "#b9b3a6" if es_ref else "#b45309"
        relleno = "#f1f0ec" if es_ref else "#fdf3e3"
        guion = " stroke-dasharray='4 3'" if es_ref else ""
        partes.append(f'<text x="0" y="{y + 14}" font-size="12.5" fill="#1f2933">{etq}</text>')
        partes.append(f'<rect x="90" y="{y + 1}" width="{w:.1f}" height="19" rx="2" fill="{relleno}" stroke="{color}" stroke-width="1.4"{guion}/>')
        etiqueta = "el ancho de la referencia" if es_ref else f"{prop:.1f}× el ancho de la referencia"
        partes.append(f'<text x="{90 + w + 8:.1f}" y="{y + 15}" font-size="11.5" fill="#5b6773">{etiqueta}</text>')
    partes.append("</svg>")
    return "".join(partes)


def tarjeta_medida(titulo: str, fila: dict | None, iou: float | None = None) -> str:
    if not fila or not fila.get("valido"):
        return f"""<div class="cand"><div class="cand-h">{titulo}</div>
        <div class="cand-v">no compila</div><div class="cand-m">sin malla que medir</div></div>"""
    return f"""<div class="cand"><div class="cand-h">{titulo}</div>
    <div class="cand-v">{(fila['volumen'] / REF['vol']):.2f}× volumen</div>
    <div class="cand-m">IoU {fila['iou_front']:.3f} · caja {fila['delta_size_pct']:.0f} %</div></div>"""


# ------------------------------------------------------------------ HTML
def html(escala: int) -> str:
    a, b, c, bucle = cargar("a"), cargar("b"), cargar("c"), cargar("bucle")
    na, nb, nc = cargar("a", NUBE), cargar("b", NUBE), cargar("c", NUBE)
    nbu = cargar("bucle", NUBE)
    sa = cargar("a", SONDA)
    sbu = cargar("bucle", SONDA)
    lbu = cargar("bucle", SONDA_LOCAL)
    img: dict[str, str] = {}

    img["ref"] = _png_bytes(_cargar("ref-front.png", escala))
    img["a3ov"] = _png_bytes(superponer(OUT / "ref-front.png", OUT / "a3-front.png", escala))
    img["tira_ref_a"] = _png_bytes(tira(
        ["ref-front.png"] + [f"a{i}-front.png" for i in (1, 2, 3)], 200,
        ["referencia", "a1", "a2", "a3"]))
    for k in (1, 2, 3):
        for t in (1, 2, 3):
            p = OUT / f"buc{k}t{t}-front.png"
            if p.exists():
                img[f"b{k}t{t}"] = _png_bytes(_cargar(p.name, escala))
    img["tira_bucle"] = _png_bytes(tira(
        ["ref-front.png", "buc2t1-front.png", "buc2t2-front.png", "buc2t3-front.png"], 200,
        ["referencia", "turno 1", "turno 2", "turno 3"]))
    img["tira_regresion"] = _png_bytes(tira(
        ["buc1t1-front.png", "buc1t3-front.png"], 200, ["turno 1 (bueno)", "turno 3 (roto)"]))

    # --- modelo en la nube: misma pieza, distinto error
    img["nube_tira"] = _png_bytes(tira(
        [OUT / "ref-front.png", NUBE / "d-a1-front.png", SONDA / "s-a1-front.png"], 220,
        ["referencia", "nube, a ciegas", "nube + mapa"]))
    img["nube_top"] = _png_bytes(superponer(OUT / "ref-top.png", NUBE / "d-a1-top.png", escala, eje="ancho"))
    img["mapa_top"] = _png_bytes(superponer(OUT / "ref-top.png", SONDA / "s-a1-top.png", escala, eje="ancho"))

    med_a = barras([(f"a{i['intento']}", i["iou_front"]) for i in a if i.get("valido")],
                   lo=0.0, hi=1.0, marca=0.95, fmt="{:.3f}", ticks=(0.5,))
    med_ratio = barras([(f"a{i['intento']}", i["ratio_vol"]) for i in a if i.get("valido")],
                       log=True, lo=0.1, hi=100.0, marca=1.0, fmt="{:.2f}×",
                       cerca_de_uno=True, ticks=(10.0,))

    def filas_bucle() -> str:
        salida = []
        for f in bucle:
            tray = " → ".join("—" if e is None else f"{e:.2f}" for e in f["trayectoria"])
            salida.append(
                f"<tr><td class='num'>{f['intento']}</td><td class='num'>{f['eval_count']}</td>"
                f"<td class='num'>{f['segundos_total']:.0f} s</td><td class='num'>{tray}</td>"
                f"<td class='num'>{f['mejora_pct'] if f['mejora_pct'] is not None else 0:.1f} %</td>"
                f"<td>{'sí' if f['cumple_criterio'] else '<b>no</b>'}</td></tr>")
        return "".join(salida)

    def filas_modelo() -> str:
        def media(datos, campo):
            return st.mean(f[campo] for f in datos) if datos else 0

        filas = []
        for etq, datos, nota in (
            ("qwen3:4b local", a, "3/3 válidos; confunde alturas con radios"),
            ("deepseek en la nube", na, "3/3 válidos; clava la silueta, infla la profundidad"),
            ("deepseek + mapa de perillas", sa, "3/3 válidos; IoU 1,000, volumen −8 %"),
        ):
            if not datos:
                continue
            ok = [f for f in datos if f.get("valido")]
            mejor = max(ok, key=lambda f: f["iou_front"]) if ok else None
            iou = mejor["iou_front"] if mejor else 0
            filas.append(
                f"<tr><td><b>{etq}</b></td><td class='num'>{media(datos, 'eval_count'):.0f}</td>"
                f"<td class='num'>{media(datos, 'segundos_total'):.1f} s</td>"
                f"<td class='num'>{iou:.3f}</td>"
                f"<td class='num'>{mejor['ratio_vol']:.2f}×</td>"
                f"<td class='num'>{mejor['delta_size_pct']:.0f} %</td><td>{nota}</td></tr>")
        return "".join(filas)

    def filas_bucle_de(datos: list[dict]) -> str:
        salida = []
        for f in datos:
            tray = " → ".join("—" if e is None else f"{e:.2f}" for e in f["trayectoria"])
            salida.append(
                f"<tr><td class='num'>{f['intento']}</td><td class='num'>{f['eval_count']}</td>"
                f"<td class='num'>{tray}</td>"
                f"<td>{'<b>sí</b>' if f['cumple_criterio'] else 'no'}</td></tr>")
        return "".join(salida)

    medio_a = st.mean(i["eval_count"] for i in a)
    medio_b = st.mean(i["eval_count"] for i in b)
    medio_c = st.mean(i["eval_count"] for i in c)

    def bloque_codigo(texto: str, max_lineas: int = 10) -> str:
        """Solo líneas con pinta de código: el modelo intercala prosa en la respuesta."""
        import re as _re
        lineas = [
            ln for ln in texto.splitlines()
            if ln.strip() and _re.search(r"[=|(),\[\]{}]", ln) and not ln.rstrip().endswith(".")
        ][:max_lineas]
        esc = "\n".join(ln.replace("&", "&amp;").replace("<", "&lt;") for ln in lineas)
        return f"<pre>{esc}\n…</pre>"

    codigo_b = ""
    for f in sorted(OUT.glob("b1.forma")):
        codigo_b = bloque_codigo(f.read_text())
    codigo_b_nube = ""
    for f in sorted(NUBE.glob("b1.forma")):
        codigo_b_nube = bloque_codigo(f.read_text())
    codigo_c = ""
    for f in sorted(OUT.glob("c2.forma")):
        codigo_c = bloque_codigo(f.read_text())
    codigo_c_nube = ""
    for f in sorted(NUBE.glob("c1.forma")):
        codigo_c_nube = bloque_codigo(f.read_text())

    plantilla = pathlib.Path(__file__).resolve().parent / "informe_plantilla.html"
    doc = plantilla.read_text()
    datos = {
        "{{ESCALA}}": str(escala),
        "{{TIRA_REF_A}}": img["tira_ref_a"],
        "{{REF}}": img["ref"],
        "{{A3OV}}": img["a3ov"],
        "{{CAJAS}}": cajas_svg(a),
        "{{TIRA_BUCLE}}": img["tira_bucle"],
        "{{TIRA_REGRESION}}": img["tira_regresion"],
        "{{CHART_IOU}}": med_a,
        "{{CHART_RATIO}}": med_ratio,
        "{{FILAS_BUCLE}}": filas_bucle(),
        "{{TOK_A}}": f"{medio_a:.0f}",
        "{{TOK_B}}": f"{medio_b:.0f}",
        "{{TOK_C}}": f"{medio_c:.0f}",
        "{{CODIGO_B}}": codigo_b,
        "{{CODIGO_C}}": codigo_c,
        "{{CODIGO_B_NUBE}}": codigo_b_nube,
        "{{CODIGO_C_NUBE}}": codigo_c_nube,
        "{{NUBE_TIRA}}": img["nube_tira"],
        "{{NUBE_TOP}}": img["nube_top"],
        "{{MAPA_TOP}}": img["mapa_top"],
        "{{FILAS_MODELO}}": filas_modelo(),
        "{{FILAS_BUCLE_NUBE}}": filas_bucle_de(nbu),
        "{{FILAS_BUCLE_MAPA}}": filas_bucle_de(sbu),
        "{{FILAS_BUCLE_LOCAL_MAPA}}": filas_bucle_de(lbu),
        "{{TOK_NUBE}}": f"{st.mean(f['eval_count'] for f in na):.0f}" if na else "—",
        "{{TOK_MAPA}}": f"{st.mean(f['eval_count'] for f in sa):.0f}" if sa else "—",
    }
    for k, v in datos.items():
        doc = doc.replace(k, v)
    return doc


def main(argv: list[str]) -> int:
    salida = pathlib.Path(argv[argv.index("--salida") + 1]) if "--salida" in argv else None
    escala = int(argv[argv.index("--escala") + 1]) if "--escala" in argv else 256
    if salida is None:
        salida = pathlib.Path(tempfile.mkdtemp()) / "informe.html"
    doc = html(escala)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(doc)
    print(f"escrito {salida} ({len(doc) / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
