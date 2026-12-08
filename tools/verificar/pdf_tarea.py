#!/usr/bin/env python3
"""PDF del dashboard de Compras con el MISMO guion que usa la tarea del lunes, y revisión del resultado.

Lo llama tools/verificar.sh (niveles completo y publicado). Por cada corte de data/compras/index.json:
  1. abre la página, elige el corte en #fPeriodo, espera 4 s y saca el PDF igual que la tarea
     (Letter horizontal, fondo impreso, margen 8 mm, escala 0.7, medio "screen");
  2. lee las tarjetas en pantalla y revisa el PDF: periodo correcto, total igual a la suma del corte,
     "Ranking de distribuidores" presente, sin errores de consola;
  3. guarda una imagen de cada hoja para verla sin abrir el PDF.
Al final lee en pantalla el último mes cerrado del portal con Red = CHASEP (lo usa el cuadre).

Uso: pdf_tarea.py <url_base> <carpeta_salida>      (url_base termina en /)
Salida: líneas "OK/AVISO/FALLA · ..." y, al final, "PDF: VERDE|VERDE CON AVISOS|ROJO". Código 1 solo si ROJO.
Requiere: Playwright con Chromium. PyMuPDF es opcional (sin él no se revisa el texto del PDF: avisa).
"""
import asyncio
import json
import os
import re
import sys
import urllib.request

from playwright.async_api import async_playwright

try:
    import fitz  # PyMuPDF
except Exception:  # pragma: no cover
    fitz = None

fallas, avisos = [], []


def ok(t): print("OK · " + t)
def aviso(t): avisos.append(t); print("AVISO · " + t)
def falla(t): fallas.append(t); print("FALLA · " + t)


def leer_json(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def dolares(txt):
    m = re.search(r"-?\$[\d,]+", txt or "")
    return int(m.group(0).replace("$", "").replace(",", "")) if m else None


LEER_TARJETAS = """() => ({
  periodo: document.getElementById('fPeriodo').value,
  badge: document.getElementById('badgePeriodo').textContent,
  nota: document.getElementById('notaPeriodo').hidden ? '' : document.getElementById('notaPeriodo').textContent,
  tarjetas: [...document.querySelectorAll('#kpiCards .kpi')].map(k => ({
    titulo: k.querySelector('.label').textContent.trim(),
    valor: k.querySelector('.value').textContent.trim(),
    sub: k.querySelector('.sub').textContent.trim()})),
  filas: document.querySelectorAll('#cardRanking tbody tr').length
})"""


async def pdf_de_la_tarea(navegador, url, archivo, out, errores):
    """Guion de la tarea de Compras, sin cambios; solo se agrega la lectura de las tarjetas antes del PDF."""
    pg = await navegador.new_page(viewport={"width": 1280, "height": 900})
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await pg.goto(url, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#fPeriodo option').length>0")
    await pg.select_option("#fPeriodo", archivo)
    await pg.wait_for_timeout(4000)
    visto = await pg.evaluate(LEER_TARJETAS)
    await pg.emulate_media(media="screen")
    await pg.pdf(path=out, format="Letter", landscape=True, print_background=True,
                 margin={"top": "8mm", "bottom": "8mm", "left": "8mm", "right": "8mm"}, scale=0.7)
    await pg.close()
    return visto


async def mes_en_pantalla(navegador, url, errores):
    """Periodo 'Mes' del portal, último mes cerrado, Red CHASEP: lo que de verdad pinta la página."""
    pg = await navegador.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await pg.goto(url, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#fPeriodo option').length>0")
    if not await pg.query_selector("#fPeriodo option[value='portal:mes']"):
        await pg.close()
        return None
    await pg.select_option("#fPeriodo", "portal:mes")
    await pg.wait_for_timeout(1500)
    meses = await pg.evaluate("[...document.querySelectorAll('#fMes option')].map(o => [o.value, o.textContent])")
    cerrado = next((v for v, t in meses if "al " not in t), None)   # el mes en curso dice "(al 7 dic)"
    if not cerrado:
        await pg.close()
        return None
    await pg.select_option("#fMes", cerrado)
    await pg.select_option("#fRed", "CHASEP")
    await pg.wait_for_timeout(1500)
    visto = await pg.evaluate(LEER_TARJETAS)
    await pg.close()
    t = visto["tarjetas"]
    return {"url": url, "mes": cerrado, "a": dolares(t[0]["valor"]), "b": dolares(t[1]["valor"]),
            "titulo": t[0]["titulo"], "periodo": visto["badge"]}


async def main(url, carpeta):
    os.makedirs(carpeta, exist_ok=True)
    try:
        indice = leer_json(url + "data/compras/index.json")["periodos"]
    except Exception as e:
        falla(f"no pude leer {url}data/compras/index.json ({e})")
        return
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        for per in indice:
            pid, archivo = per["id"], per["archivo"]
            out = os.path.join(carpeta, f"Compras_CHASEP_{pid}_guion-tarea.pdf")
            errores = []
            try:
                visto = await pdf_de_la_tarea(nav, url, archivo, out, errores)
                corte = leer_json(url + archivo)
            except Exception as e:
                falla(f"corte {pid}: el guion de la tarea no terminó ({type(e).__name__}: {e})")
                continue
            total = sum(d["a"] for d in corte["dist"])
            tarjeta = visto["tarjetas"][0] if visto["tarjetas"] else {"valor": ""}
            if visto["periodo"] != archivo:
                falla(f"corte {pid}: el filtro Periodo quedó en {visto['periodo']}")
            if corte["periodo"] not in visto["badge"]:
                falla(f"corte {pid}: la página no muestra el periodo \"{corte['periodo']}\" (dice \"{visto['badge']}\")")
            en_pantalla = dolares(tarjeta["valor"])
            if en_pantalla is None or abs(en_pantalla - total) > 1:
                falla(f"corte {pid}: la tarjeta dice {tarjeta['valor']} y el corte suma ${total:,.2f}")
            if visto["filas"] < 2:
                falla(f"corte {pid}: el ranking salió vacío")
            if errores:
                falla(f"corte {pid}: errores en la consola: {' | '.join(errores[:3])}")
            if not os.path.isfile(out) or os.path.getsize(out) < 20000:
                falla(f"corte {pid}: el PDF no se generó o salió vacío")
                continue
            hojas = "?"
            if fitz is None:
                aviso(f"corte {pid}: sin PyMuPDF no revisé el texto del PDF (sí se generó)")
            else:
                doc = fitz.open(out)
                hojas = len(doc)
                texto = " ".join(" ".join(pag.get_text().split()) for pag in doc)
                for esperado, nombre in ((corte["periodo"], "el periodo"), (tarjeta["valor"], "el total"),
                                         ("Ranking de distribuidores", "el ranking"), ("Compras por subterritorio", "la gráfica por subterritorio")):
                    if esperado and esperado not in texto:
                        (aviso if nombre.startswith("la gráfica") else falla)(f"corte {pid}: el PDF no trae {nombre} (\"{esperado}\")")
                for i, pag in enumerate(doc, 1):
                    pag.get_pixmap(dpi=70).save(os.path.join(carpeta, f"Compras_CHASEP_{pid}_guion-tarea_h{i}.png"))
                doc.close()
            ok(f"corte {pid}: PDF de {hojas} hoja(s) · periodo \"{corte['periodo']}\" · total {tarjeta['valor']} "
               f"(el corte suma ${total:,.2f}) · {visto['filas']} filas en el ranking → {os.path.basename(out)}")
        try:
            errores = []
            mes = await mes_en_pantalla(nav, url, errores)
            if mes and mes["a"] is not None:
                json.dump(mes, open(os.path.join(carpeta, "pantalla.json"), "w"), ensure_ascii=False)
                ok(f"en pantalla, mes {mes['mes']} con Red CHASEP: ${mes['a']:,} (año anterior ${mes['b']:,})")
            else:
                aviso("la página no ofreció un mes cerrado del portal (¿sin conexión al corte del portal?)")
            if errores:
                falla("errores de la página al leer el mes del portal: " + " | ".join(errores[:3]))
        except Exception as e:
            aviso(f"no pude leer el mes del portal en pantalla ({type(e).__name__}: {e})")
        await nav.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1] if sys.argv[1].endswith("/") else sys.argv[1] + "/", sys.argv[2]))
    print("PDF: " + ("ROJO" if fallas else "VERDE CON AVISOS" if avisos else "VERDE"))
    sys.exit(1 if fallas else 0)
