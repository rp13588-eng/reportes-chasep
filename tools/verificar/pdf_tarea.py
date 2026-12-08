#!/usr/bin/env python3
"""La página de Compras por dentro: cada corte publicado con el guion de RESPALDO de la tarea (el que usa si
captura.py falla), un corte que no carga, las vistas guardadas, un periodo del portal y la vista por link.
Lo que la tarea manda normalmente en su tarjeta (captura.py y HTML sin internet) lo revisa tarjeta_tarea.py.

Lo llama tools/verificar.sh (niveles completo y publicado). Por cada uno de los cortes más nuevos de
data/compras/index.json (VERIFICAR_CORTES, por omisión 3):
  1. abre la página, elige el corte en #fPeriodo, espera 4 s y saca el PDF igual que el guion de respaldo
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tarjeta_tarea import cortes_a_revisar  # noqa: E402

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
  filas: document.querySelectorAll('#cardRanking tbody tr').length,
  ids: [...document.querySelectorAll('#tblBody tr:not(.total) td:first-child')].map(td => td.textContent.trim()).filter(Boolean)
})"""


def faltan_en_pdf(ids, texto):
    """Distribuidores de la tabla en pantalla cuyo número no aparece en el texto del PDF."""
    palabras = set(re.findall(r"\d+", texto))
    return [i for i in ids if i not in palabras]


async def pdf_de_la_tarea(navegador, url, archivo, out, errores):
    """Guion de respaldo de la tarea de Compras, sin cambios; solo se agrega la lectura de las tarjetas antes del PDF."""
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


async def vista_por_link(navegador, url, mes, carpeta, errores):
    """Etapa 4: la misma vista (mes cerrado + Red CHASEP) abierta desde un link, su link de vuelta y su PDF."""
    link = f"{url}#per=portal%3Ames&mes={mes['mes']}&red=CHASEP&n=10"
    pg = await navegador.new_page(viewport={"width": 1280, "height": 900})
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await pg.goto(link, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0")
    await pg.wait_for_timeout(1500)
    visto = await pg.evaluate(LEER_TARJETAS)
    t = visto["tarjetas"]
    a, b = dolares(t[0]["valor"]), dolares(t[1]["valor"])
    if visto["periodo"] != "portal:mes" or a != mes["a"] or b != mes["b"]:
        falla(f"link de la vista: abrió periodo {visto['periodo']} con ${a} (${b}); a mano la misma vista da ${mes['a']:,} (${mes['b']:,})")
    else:
        ok(f"link de la vista: {link.split('#')[1]} abre el mismo mes y la misma red que a mano: ${a:,} (${b:,})")
    estado = await pg.evaluate("""() => ({
      red: document.getElementById('fRed').value, n: document.getElementById('fRkN').value,
      barra: location.hash,
      copiar: typeof linkDeLaVista === 'function' ? linkDeLaVista() : null,
      boton: !!document.getElementById('btnLink') && !!document.getElementById('btnPdf')})""")
    if estado["red"] != "CHASEP" or estado["n"] != "10":
        falla(f"link de la vista: los filtros no quedaron como pide el link (Red {estado['red']!r}, Mostrar {estado['n']!r})")
    if not estado["boton"] or not estado["copiar"]:
        falla("link de la vista: faltan los botones \"Copiar link\" y \"PDF de esta vista\"")
    else:
        vuelta = estado["copiar"].split("#", 1)[1] if "#" in estado["copiar"] else ""
        if not all(p in vuelta.split("&") for p in ("per=portal%3Ames", f"mes={mes['mes']}", "red=CHASEP", "n=10")):
            falla(f"link de la vista: \"Copiar link\" no devuelve la misma vista ({vuelta})")
        else:
            ok(f"\"Copiar link\" devuelve la misma vista: #{vuelta}")
    # PDF de la vista: resumen + tabla completa en una sola hoja del tamaño del contenido
    out = os.path.join(carpeta, "Compras_CHASEP_vista_mes-CHASEP.pdf")
    try:
        modo = await pg.evaluate("prepararPdfVista()")
        await pg.pdf(path=out, prefer_css_page_size=True, print_background=True)
        await pg.evaluate("terminarPdfVista()")
    except Exception as e:
        falla(f"PDF de la vista: no se pudo generar ({type(e).__name__}: {str(e)[:120]})")
        await pg.close()
        return
    despues = await pg.evaluate("document.documentElement.className")
    if "pdf-vista" in despues or "imprime" in despues:
        falla("PDF de la vista: la página no volvió a su vista normal después de imprimir")
    if fitz is None:
        aviso("PDF de la vista: sin PyMuPDF no revisé su contenido (sí se generó)")
    else:
        doc = fitz.open(out)
        texto = " ".join(" ".join(pag.get_text().split()) for pag in doc)
        faltan = faltan_en_pdf(visto["ids"], texto)
        ancho, alto = (round(v / 72, 1) for v in doc[0].rect[2:])
        if faltan:
            falla(f"PDF de la vista: faltan {len(faltan)} de {len(visto['ids'])} distribuidores en la tabla")
        if t[0]["valor"] not in texto:
            falla(f"PDF de la vista: no trae el total {t[0]['valor']}")
        if modo == "una-hoja" and len(doc) != 1:
            falla(f"PDF de la vista: debía salir en una sola hoja y salió en {len(doc)}")
        doc[0].get_pixmap(dpi=60).save(os.path.join(carpeta, "Compras_CHASEP_vista_mes-CHASEP.png"))
        if not faltan:
            ok(f"PDF de la vista ({modo}): {len(doc)} hoja(s) de {ancho} × {alto} pulgadas, con los {len(visto['ids'])} distribuidores "
               f"y el total {t[0]['valor']} → {os.path.basename(out)}")
        doc.close()
    await pg.close()


async def corte_que_no_carga(navegador, url, indice):
    """Un corte publicado que no se puede leer (sin internet, archivo caído) no debe dejar en pantalla las cifras
    del corte anterior con el periodo nuevo elegido: la página dice "Sin datos" y avisa."""
    if len(indice) < 2:
        return aviso("solo hay un corte publicado: no probé qué pasa cuando un corte no carga")
    archivo = indice[-1]["archivo"]
    pg = await navegador.new_page(viewport={"width": 1280, "height": 900})
    await pg.route("**/" + archivo + "*", lambda ruta: ruta.abort())
    await pg.goto(url, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#fPeriodo option').length>0")
    await pg.select_option("#fPeriodo", archivo)
    await pg.wait_for_timeout(2500)
    visto = await pg.evaluate("""() => ({badge: document.getElementById('badgePeriodo').textContent,
        total: (document.querySelector('.kpi .value') || {}).textContent || '',
        nota: (n => n && !n.hidden && n.classList.contains('aviso') ? n.textContent : '')(document.getElementById('notaPeriodo'))})""")
    await pg.close()
    if not visto["badge"].startswith("Sin datos") or "No pude leer" not in visto["nota"]:
        return falla(f"corte que no carga ({archivo}): la página se quedó con \"{visto['badge']}\" y {visto['total']} "
                     f"sin avisar (debe decir \"Sin datos\" y explicar que no pudo leer el corte)")
    ok(f"corte que no carga ({archivo}): la página dice \"Sin datos\" y avisa, sin dejar cifras de otro corte")


SYNC_PRUEBA = "https://sync.prueba.invalid/compras/vistas"
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, content-type",
        "Access-Control-Allow-Methods": "GET, PUT, OPTIONS"}


async def vistas_guardadas(navegador, url, carpeta):
    """Etapa 5: guardar una vista con nombre, abrirla, que siga ahí al recargar sin cambiar la vista general, y que
    pase de un equipo a otro con un código. El servicio aquí es de mentira (el de verdad es del Worker de chasep-app):
    lo que se prueba es la página."""
    servidor, llamadas, errores = {}, [], []

    async def atender(ruta):
        pet = ruta.request
        codigo = pet.headers.get("authorization", "")
        llamadas.append((pet.method, pet.url, codigo))
        if pet.method == "GET" and codigo not in servidor:
            return await ruta.fulfill(status=404, headers=CORS, content_type="application/json", body="{}")
        if pet.method == "GET":
            return await ruta.fulfill(status=200, headers=CORS, content_type="application/json",
                                      body=json.dumps({"vistas": servidor[codigo]}))
        servidor[codigo] = json.loads(pet.post_data)["vistas"]
        await ruta.fulfill(status=200, headers=CORS, content_type="application/json", body='{"ok":true}')

    async def equipo(ancho, alto):
        ctx = await navegador.new_context(viewport={"width": ancho, "height": alto})
        await ctx.add_init_script("window.COMPRAS_SYNC_URL = " + json.dumps(SYNC_PRUEBA))
        await ctx.route(SYNC_PRUEBA, atender)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto(url, wait_until="networkidle")
        await pg.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0")
        return ctx, pg

    estado = """() => ({abierto: document.getElementById('vistas').open, red: document.getElementById('fRed').value,
        hash: location.hash, titulo: document.getElementById('vistasTitulo').textContent,
        vistas: [...document.getElementById('fVista').options].map(o => o.value).filter(Boolean),
        nota: document.getElementById('notaVistasTxt').textContent,
        sync: document.getElementById('syncEstado').textContent,
        syncAviso: document.getElementById('syncEstado').classList.contains('aviso'),
        guardado: localStorage.getItem('compras.vistas') || ''})"""
    mal = []

    # --- sin servicio (la página tal cual): la sección de sincronizar no se ve y la vista general no cambia
    pg = await navegador.new_page(viewport={"width": 1280, "height": 900})
    await pg.goto(url, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0")
    e = await pg.evaluate(estado)
    oculta = await pg.evaluate("document.getElementById('vistasSync').hidden")
    if e["abierto"] or e["hash"] or e["red"] or e["vistas"]:
        mal.append(f"la vista general cambió al abrir (panel abierto {e['abierto']}, link {e['hash']!r}, Red {e['red']!r})")
    if not oculta:
        mal.append("sin servicio de sincronización la sección de sincronizar debe estar oculta")
    await pg.close()

    # --- equipo A (Mac): guardar, abrir, recargar
    ctx_a, a = await equipo(1280, 900)
    await a.select_option("#fRed", "CHASEP")
    await a.click("#vistasTitulo")
    await a.fill("#vistaNombre", "Prueba CHASEP")
    await a.click("#btnVistaGuardar")
    e = await a.evaluate(estado)
    if e["vistas"] != ["prueba chasep"] or "guardada" not in e["nota"] or "Prueba CHASEP" not in e["guardado"]:
        mal.append(f"guardar: la vista no quedó en la lista ({e['vistas']}, nota {e['nota']!r})")
    await a.click("#btnReset")
    await a.select_option("#fVista", "prueba chasep")
    await a.wait_for_timeout(1500)
    e = await a.evaluate(estado)
    if e["red"] != "CHASEP" or "red=CHASEP" not in e["hash"]:
        mal.append(f"abrir: la vista guardada no regresó el filtro Red (quedó {e['red']!r}, link {e['hash']!r})")
    await a.locator("#filtros").screenshot(path=os.path.join(carpeta, "vistas-guardadas_panel.png"))
    await a.click("#btnReset")
    await a.reload(wait_until="networkidle")
    await a.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0")
    e = await a.evaluate(estado)
    if e["vistas"] != ["prueba chasep"] or e["titulo"] != "Vistas guardadas (1)":
        mal.append(f"recargar: la vista guardada no siguió ahí ({e['vistas']}, \"{e['titulo']}\")")
    if e["abierto"] or e["red"] or e["hash"]:
        mal.append("recargar: con vistas guardadas la página debe abrir igual en la vista general")

    # --- equipo A crea el código; equipo B (iPhone) lo escribe y recibe la vista
    await a.click("#vistasTitulo")
    await a.click("#btnSyncCrear")
    await a.wait_for_timeout(1500)
    codigo = (await a.evaluate("(document.querySelector('#syncEstado code') || {}).textContent || ''")).strip()
    if not re.fullmatch(r"[2-9A-HJKMNP-Z]{5}(-[2-9A-HJKMNP-Z]{5}){3}", codigo):
        mal.append(f"código: la página no enseñó un código con la forma esperada ({(await a.evaluate(estado))['sync']!r})")
    elif [v["k"] for v in servidor.get("Bearer " + codigo, [])] != ["prueba chasep"]:
        mal.append("código: al crearlo no se subió la vista de este equipo")
    ctx_b, b = await equipo(390, 844)
    await b.click("#vistasTitulo")
    await b.fill("#syncCodigo", "ABCDE-FGHJK-MNPQR-STUVW")
    await b.click("#btnSyncUsar")
    await b.wait_for_timeout(1200)
    e = await b.evaluate(estado)
    if "no existe" not in e["sync"] or not e["syncAviso"] or "Bearer ABCDE-FGHJK-MNPQR-STUVW" in servidor:
        mal.append(f"código mal escrito: debía avisar que no existe y no crear nada (dijo {e['sync']!r})")
    await b.fill("#syncCodigo", " " + codigo.lower().replace("-", " ") + " ")
    await b.click("#btnSyncUsar")
    await b.wait_for_timeout(1500)
    e = await b.evaluate(estado)
    if e["vistas"] != ["prueba chasep"]:
        mal.append(f"otro equipo: con el código no llegó la vista ({e['vistas']}, {e['sync']!r})")
    await b.select_option("#fVista", "prueba chasep")
    await b.wait_for_timeout(1500)
    if (await b.evaluate(estado))["red"] != "CHASEP":
        mal.append("otro equipo: la vista recibida no puso el filtro Red CHASEP")
    await b.locator("#filtros").screenshot(path=os.path.join(carpeta, "vistas-guardadas_celular.png"))
    # --- lo que se borra en B desaparece en A; lo que se guarda en A mientras tanto no se pierde
    await b.click("#btnVistaBorrar")
    await b.wait_for_timeout(3000)   # la subida espera 1.5 s después del último cambio
    await a.fill("#vistaNombre", "Otra de la Mac")
    await a.click("#btnVistaGuardar")
    await a.wait_for_timeout(3000)
    e = await a.evaluate(estado)
    if e["vistas"] != ["otra de la mac"]:
        mal.append(f"borrar en otro equipo: en el primero debía quedar solo la vista nueva ({e['vistas']})")
    await b.click("#btnSyncAhora")
    await b.wait_for_timeout(1500)
    e = await b.evaluate(estado)
    if e["vistas"] != ["otra de la mac"]:
        mal.append(f"sincronizar ahora: el segundo equipo no recibió la vista nueva ({e['vistas']}, {e['sync']!r})")
    con_codigo = [u for _, u, _ in llamadas if u != SYNC_PRUEBA]
    sin_llave = [m for m, _, c in llamadas if m != "OPTIONS" and not c.startswith("Bearer ")]
    if con_codigo or sin_llave:
        mal.append("el código debe viajar solo en el encabezado Authorization, nunca en la dirección")
    await ctx_a.close()
    await ctx_b.close()
    if errores:
        mal.append("errores de la página: " + " | ".join(errores[:3]))
    for m in mal:
        falla("vistas guardadas · " + m)
    if not mal:
        ok("vistas guardadas: guardar, abrir, recargar, pasar a otro equipo con código y borrar entre equipos "
           f"({len(llamadas)} llamadas al servicio de prueba) → vistas-guardadas_panel.png, vistas-guardadas_celular.png")


async def main(url, carpeta):
    os.makedirs(carpeta, exist_ok=True)
    try:
        indice = leer_json(url + "data/compras/index.json")["periodos"]
    except Exception as e:
        falla(f"no pude leer {url}data/compras/index.json ({e})")
        return
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        revisados, omitidos = cortes_a_revisar(indice, os.environ.get("VERIFICAR_CORTES") or 3)
        if omitidos:
            print(f"NOTA · {len(omitidos)} corte(s) más viejo(s) no repiten el PDF ({', '.join(c['id'] for c in omitidos[:6])}"
                  f"{'…' if len(omitidos) > 6 else ''}): mismo formato que los {len(revisados)} más nuevos")
        for per in revisados:
            pid, archivo = per["id"], per["archivo"]
            out = os.path.join(carpeta, f"Compras_CHASEP_{pid}_respaldo-carta.pdf")
            errores = []
            try:
                visto = await pdf_de_la_tarea(nav, url, archivo, out, errores)
                corte = leer_json(url + archivo)
            except Exception as e:
                falla(f"corte {pid}: el guion de respaldo no terminó ({type(e).__name__}: {e})")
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
                faltan = faltan_en_pdf(visto["ids"], texto)
                if faltan:
                    falla(f"corte {pid}: la tabla del PDF no va completa: faltan {len(faltan)} de {len(visto['ids'])} distribuidores "
                          f"(por ejemplo {', '.join(faltan[:3])})")
                # cada hoja que trae filas de la tabla debe traer también los títulos de columna
                propios = set(visto["ids"])
                sin_titulos = [i for i, pag in enumerate(doc, 1)
                               if len(propios & set(re.findall(r"\d+", pag.get_text()))) >= 2
                               and "SUBTERRITORIO" not in pag.get_text().upper()]
                if sin_titulos:
                    falla(f"corte {pid}: en el PDF, las hojas {sin_titulos[:6]} traen filas de la tabla sin los títulos de columna")
                for i, pag in enumerate(doc, 1):
                    if i <= 4 or i == len(doc):   # las primeras hojas y la última bastan para verlo sin abrir el PDF
                        pag.get_pixmap(dpi=70).save(os.path.join(carpeta, f"Compras_CHASEP_{pid}_respaldo-carta_h{i}.png"))
                doc.close()
            ok(f"corte {pid}: PDF de respaldo de {hojas} hoja(s) · periodo \"{corte['periodo']}\" · total {tarjeta['valor']} "
               f"(el corte suma ${total:,.2f}) · {visto['filas']} filas en el ranking → {os.path.basename(out)}")
        try:
            await corte_que_no_carga(nav, url, indice)
        except Exception as e:
            aviso(f"no pude probar un corte que no carga ({type(e).__name__}: {e})")
        try:
            await vistas_guardadas(nav, url, carpeta)
        except Exception as e:
            falla(f"vistas guardadas: la prueba no terminó ({type(e).__name__}: {str(e)[:200]})")
        try:
            errores = []
            mes = await mes_en_pantalla(nav, url, errores)
            if mes and mes["a"] is not None:
                json.dump(mes, open(os.path.join(carpeta, "pantalla.json"), "w"), ensure_ascii=False)
                ok(f"en pantalla, mes {mes['mes']} con Red CHASEP: ${mes['a']:,} (año anterior ${mes['b']:,})")
                await vista_por_link(nav, url, mes, carpeta, errores)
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
