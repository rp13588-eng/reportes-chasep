#!/usr/bin/env python3
"""Lo que la tarea de Compras manda en su tarjeta, hecho con las MISMAS herramientas y revisado.

Lo llama tools/verificar.sh (niveles completo y publicado), después de pdf_tarea.py:
  1. PDF de la tarjeta: `captura.py "<link del corte>" Compras_CHASEP_<id>` para el corte más nuevo (link sin `#`)
     y para el siguiente (link con `#per=…`, el caso del cierre de mes que sale junto con el semanal).
     Revisa que el link abra ese corte con su total, y que el PDF salga en una hoja, completo y con la forma de la página.
  2. HTML sin internet: `autocontenido.py <link sin #> Compras_CHASEP_<id>.html`. Lo abre con la red cortada y revisa
     que muestre el corte más nuevo con su total, que otro corte publicado diga "Sin datos" y que "Mes" siga funcionando.
     autocontenido.py es de chasep-app (variable VERIFICAR_AUTOCONTENIDO o ~/chasep-app/tools/); si no está, avisa.
  3. Respaldo: el PDF carta que dejó pdf_tarea.py pasa por ajustar.py, como haría la tarea si captura.py falla.

Uso: tarjeta_tarea.py <url_base> <carpeta_salida>      (url_base termina en /)
Salida: líneas "OK/AVISO/FALLA · ..." y, al final, "TARJETA: VERDE|VERDE CON AVISOS|ROJO". Código 1 solo si ROJO.
Requiere: Playwright con Chromium, Pillow y PyMuPDF (los de `tools/verificar.sh preparar`).
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.join(AQUI, "..", "ajustar", "captura.py")
AJUSTAR = os.path.join(AQUI, "..", "ajustar", "ajustar.py")
ANCHO_CAPTURA = 1000        # el ancho con que captura.py abre la página
ESPERA_TAREA = 180          # la tarea le da 3 minutos al HTML sin internet

fallas, avisos = [], []


def ok(t): print("OK · " + t)
def aviso(t): avisos.append(t); print("AVISO · " + t)
def falla(t): fallas.append(t); print("FALLA · " + t)


# ------------------------------------------------------------------ reglas (sin navegador; tienen pruebas)
def link_del_corte(base, indice, pid):
    """El link que la tarea usa para el PDF y para la tarjeta: el corte más nuevo abre con el link limpio;
    cualquier otro lleva su archivo después del `#`."""
    base = base if base.endswith("/") else base + "/"
    corte = next((c for c in indice if c["id"] == pid), None)
    if corte is None:
        raise KeyError(pid)
    if corte is indice[0]:
        return base
    return base + "#per=" + urllib.parse.quote(corte["archivo"], safe="")


def cortes_a_revisar(indice, maximo):
    """(los que se revisan con PDF, los que no): los más nuevos. Cada semana hay un corte más y todos tienen el
    mismo formato; repetir el PDF de los viejos solo alarga la verificación."""
    n = max(1, int(maximo))
    return indice[:n], indice[n:]


def dolares(txt):
    m = re.search(r"-?\$[\d,]+", txt or "")
    return int(m.group(0).replace("$", "").replace(",", "")) if m else None


def revisar_captura(ultima_linea, hojas, pdf_pt, png_px, alto_css, bytes_pdf):
    """Problemas del PDF de captura.py. La imagen sale al doble del ancho de la página y con la orilla recortada."""
    p = []
    if not (ultima_linea or "").startswith("OK "):
        p.append(f"captura.py no terminó en \"OK …\" (dijo: {(ultima_linea or 'nada')[:120]})")
    if hojas != 1:
        p.append(f"el PDF debe salir en una sola hoja y salió en {hojas}")
    if bytes_pdf < 20_000:
        p.append(f"el PDF salió casi vacío ({bytes_pdf} bytes)")
    ancho, alto = png_px
    if ancho < ANCHO_CAPTURA * 2 * 0.75:
        p.append(f"la imagen mide {ancho} px de ancho: no es la página a {ANCHO_CAPTURA} px")
    if alto < alto_css * 2 * 0.85:
        p.append(f"la imagen está cortada: mide {alto} px de alto y la página pide {alto_css * 2}")
    if pdf_pt[0] and ancho and abs(pdf_pt[1] / pdf_pt[0] - alto / ancho) > 0.02 * alto / ancho:
        p.append(f"la hoja del PDF no tiene la forma de la imagen ({pdf_pt[0]:.0f} × {pdf_pt[1]:.0f} pt contra {ancho} × {alto} px)")
    return p


def revisar_html(visto, corte):
    """Problemas del HTML sin internet al abrirlo con la red cortada: debe mostrar el corte más nuevo, en la vista
    general, con su total; y traer la foto fija para donde no corre JavaScript (el iPhone)."""
    p = []
    total = sum(d["a"] for d in corte["dist"])
    if corte["periodo"] not in visto["badge"]:
        p.append(f"no muestra el periodo \"{corte['periodo']}\" (dice \"{visto['badge']}\")")
    en_pantalla = dolares(visto["total"])
    if en_pantalla is None or abs(en_pantalla - total) > 1:
        p.append(f"el total en pantalla es {visto['total'] or 'ninguno'} y el corte suma ${total:,.2f}")
    if visto["filas"] < 2:
        p.append("el ranking salió vacío")
    if visto["red"]:
        p.append(f"no abre en la vista general (Red = {visto['red']})")
    if visto["errores"]:
        p.append("errores de la página: " + " | ".join(visto["errores"][:3]))
    if not visto["foto_fija"]:
        p.append("no trae la foto fija para donde no corre JavaScript")
    return p


# ------------------------------------------------------------------ lo que sí abre navegador
LEER = """() => ({
  periodo: document.getElementById('fPeriodo').value,
  badge: document.getElementById('badgePeriodo').textContent,
  total: (document.querySelector('#kpiCards .kpi .value') || {}).textContent || '',
  filas: document.querySelectorAll('#cardRanking tbody tr').length,
  red: document.getElementById('fRed').value,
  alto: document.documentElement.scrollHeight})"""


def leer_json(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def correr(args, limite, entorno=None):
    """(código, última línea de la salida). No truena: un fallo se devuelve como texto. Corre en su propio grupo de
    procesos y al terminar (bien, mal o por tiempo) lo cierra entero, para no dejar navegadores sin ventana abiertos."""
    import signal
    try:
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                             env=entorno)
    except Exception as e:
        return 1, f"{type(e).__name__}: {e}"
    try:
        salida, _ = p.communicate(timeout=limite)
        codigo = p.returncode
    except subprocess.TimeoutExpired:
        salida, codigo = "", 124
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            pass
    if codigo == 124:
        return 124, f"no terminó en {limite} s"
    lineas = [ln for ln in (salida or "").splitlines() if ln.strip()]
    return codigo, (lineas[-1] if lineas else "")


async def pdf_de_la_tarjeta(nav, url, indice, corte_idx, carpeta):
    """Paso 6.1 de la tarea: captura.py con el link del corte."""
    import fitz
    from PIL import Image
    per = indice[corte_idx]
    pid = per["id"]
    link = link_del_corte(url, indice, pid)
    corte = leer_json(url + per["archivo"])
    # lo que la página muestra en ese link, al ancho de captura.py
    pg = await nav.new_page(viewport={"width": ANCHO_CAPTURA, "height": 900})
    await pg.goto(link, wait_until="networkidle")
    await pg.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0")
    await pg.wait_for_timeout(2500)
    visto = await pg.evaluate(LEER)
    await pg.close()
    total = sum(d["a"] for d in corte["dist"])
    en_pantalla = dolares(visto["total"])
    mal = []
    if visto["periodo"] != per["archivo"] or corte["periodo"] not in visto["badge"]:
        mal.append(f"el link abre \"{visto['badge']}\" y no el corte {pid}")
    if en_pantalla is None or abs(en_pantalla - total) > 1:
        mal.append(f"el link muestra {visto['total'] or 'ningún total'} y el corte suma ${total:,.2f}")
    # el mismo comando de la tarea
    base = os.path.join(carpeta, f"Compras_CHASEP_{pid}")
    rc, ultima = correr([sys.executable, CAPTURA, link, base], 240)
    if rc != 0 or not os.path.isfile(base + ".pdf") or not os.path.isfile(base + ".png"):
        mal.append(f"captura.py falló (código {rc}): {ultima[:160]}")
    else:
        doc = fitz.open(base + ".pdf")
        hojas, hoja = len(doc), doc[0].rect
        doc.close()
        with Image.open(base + ".png") as im:
            px = im.size
        mal += revisar_captura(ultima, hojas, (hoja.width, hoja.height), px, visto["alto"], os.path.getsize(base + ".pdf"))
    for m in mal:
        falla(f"PDF de la tarjeta, corte {pid}: {m}")
    if not mal:
        ok(f"PDF de la tarjeta, corte {pid} ({'link sin #' if corte_idx == 0 else 'link con #per=…'}): 1 hoja de "
           f"{px[0]} × {px[1]} px, {os.path.getsize(base + '.pdf') // 1024} KB; el link abre \"{corte['periodo']}\" con "
           f"{visto['total']} (el corte suma ${total:,.2f}) → Compras_CHASEP_{pid}.pdf y .png")


def donde_autocontenido():
    for c in (os.environ.get("VERIFICAR_AUTOCONTENIDO"), os.path.join(AQUI, "..", "ajustar", "autocontenido.py"),
              os.path.expanduser("~/chasep-app/tools/autocontenido.py")):
        if c and os.path.isfile(c):
            return c
    return None


CHROME_MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def entorno_autocontenido(entorno=None, hay=os.path.isfile):
    """autocontenido.py dibuja la página con `--virtual-time-budget --dump-dom`. En la Mac, el Chromium que baja
    Playwright no termina ese modo ni con una página en blanco (8-dic-2026, Chromium 148); el Chrome instalado sí.
    Si nadie eligió navegador (variable CHROME) y hay un Chrome instalado, se usa ese. → (entorno, cuál se usó)"""
    entorno = dict(os.environ if entorno is None else entorno)
    if entorno.get("CHROME"):
        return entorno, "el de la variable CHROME"
    if hay(CHROME_MAC):
        entorno["CHROME"] = CHROME_MAC
        return entorno, "el Chrome instalado en la Mac"
    return entorno, "el que elige autocontenido.py (el Chromium de Playwright)"


async def html_sin_internet(nav, url, indice, carpeta):
    """Paso 6.2 de la tarea: autocontenido.py con el link sin `#`; luego se abre con la red cortada."""
    guion = donde_autocontenido()
    if not guion:
        return aviso("HTML sin internet: no encontré autocontenido.py (es de chasep-app); no lo revisé")
    per = indice[0]
    out = os.path.join(carpeta, f"Compras_CHASEP_{per['id']}.html")
    entorno, navegador = entorno_autocontenido()
    rc, ultima = correr([sys.executable, guion, url, out], ESPERA_TAREA, entorno)
    if rc != 0 or not ultima.startswith("OK ") or not os.path.isfile(out):
        return falla(f"HTML sin internet: autocontenido.py no terminó en \"OK …\" en {ESPERA_TAREA} s (código {rc}, navegador: "
                     f"{navegador}): {ultima[:160]}")
    corte = leer_json(url + per["archivo"])
    texto = open(out, encoding="utf-8", errors="replace").read()
    pedidos, errores = [], []
    ctx = await nav.new_context(viewport={"width": 1280, "height": 900})

    async def cortar(ruta):
        pedidos.append(ruta.request.url)
        await ruta.abort()

    await ctx.route(re.compile(r"^https?://"), cortar)
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await pg.goto("file://" + os.path.abspath(out))
    try:
        await pg.wait_for_function("document.querySelectorAll('#kpiCards .kpi').length>0", timeout=20000)
    except Exception:
        await ctx.close()
        return falla("HTML sin internet: con la red cortada el archivo no dibujó las tarjetas")
    await pg.wait_for_timeout(2000)
    visto = await pg.evaluate(LEER)
    visto.update(errores=list(errores), foto_fija='<noscript data-chasep="foto"' in texto)
    mal = revisar_html(visto, corte)
    await pg.screenshot(path=os.path.join(carpeta, f"Compras_CHASEP_{per['id']}_html-sin-internet.png"))
    # otro corte publicado no viene en el archivo: debe decir "Sin datos", no dejar las cifras del corte nuevo
    if len(indice) > 1:
        await pg.select_option("#fPeriodo", indice[1]["archivo"])
        await pg.wait_for_timeout(2500)
        otro = await pg.evaluate(LEER)
        if not otro["badge"].startswith("Sin datos"):
            mal.append(f"al elegir el corte {indice[1]['id']} sin internet debía decir \"Sin datos\" y dice \"{otro['badge']}\" con {otro['total']}")
    # el periodo "Mes" del portal va adentro del archivo
    mes = None
    if await pg.query_selector("#fPeriodo option[value='portal:mes']"):
        await pg.select_option("#fPeriodo", "portal:mes")
        await pg.wait_for_timeout(2000)
        mes = await pg.evaluate(LEER)
    await ctx.close()
    for m in mal:
        falla("HTML sin internet: " + m)
    if not mal:
        ok(f"HTML sin internet ({os.path.getsize(out) // 1024} KB): con la red cortada abre \"{corte['periodo']}\" con {visto['total']}, "
           f"{visto['filas']} filas en el ranking y la foto fija para el iPhone"
           + (f"; el corte {indice[1]['id']} dice \"Sin datos\"" if len(indice) > 1 else "")
           + f" → Compras_CHASEP_{per['id']}.html (armado con {navegador})")
    if mes is None or mes["badge"].startswith("Sin datos") or not dolares(mes["total"]):
        aviso("HTML sin internet: el periodo \"Mes\" del portal no funcionó con la red cortada")
    else:
        ok(f"HTML sin internet: el periodo \"Mes\" del portal también funciona sin red ({mes['badge']}: {mes['total']})")
    fuera = sorted({urllib.parse.urlsplit(u).netloc for u in pedidos})
    if fuera:
        print(f"NOTA · con la red cortada el archivo intentó pedir {len(pedidos)} cosa(s) a {', '.join(fuera)}; no las necesitó para lo anterior")


def respaldo(indice, carpeta):
    """Paso 6.1, respaldo: el PDF carta del guion de respaldo pasa por ajustar.py."""
    import fitz
    import shutil
    pid = indice[0]["id"]
    carta = os.path.join(carpeta, f"Compras_CHASEP_{pid}_respaldo-carta.pdf")
    if not os.path.isfile(carta):
        return aviso(f"respaldo: no está el PDF carta del corte {pid} (lo deja pdf_tarea.py); no probé ajustar.py")
    if not shutil.which("pdftoppm"):
        return print("NOTA · respaldo: esta Mac no tiene pdftoppm (poppler), que ajustar.py necesita; ese paso no se probó aquí")
    out = os.path.join(carpeta, f"Compras_CHASEP_{pid}_respaldo.pdf")
    rc, ultima = correr([sys.executable, AJUSTAR, carta, out], 300)
    if rc != 0 or not ultima.startswith("OK ") or not os.path.isfile(out):
        return falla(f"respaldo: ajustar.py falló con el PDF carta del corte {pid} (código {rc}): {ultima[:160]}")
    antes, despues = fitz.open(carta), fitz.open(out)
    n1, n2 = len(antes), len(despues)
    antes.close(); despues.close()
    if n1 != n2:
        return falla(f"respaldo: el PDF carta tiene {n1} hojas y el ajustado {n2}")
    ok(f"respaldo (si captura.py falla): guion de respaldo + ajustar.py → {n2} hojas, {os.path.getsize(out) // 1024} KB → {os.path.basename(out)}")


async def main(url, carpeta):
    from playwright.async_api import async_playwright
    os.makedirs(carpeta, exist_ok=True)
    try:
        indice = leer_json(url + "data/compras/index.json")["periodos"]
    except Exception as e:
        return falla(f"no pude leer {url}data/compras/index.json ({e})")
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        for i in range(min(2, len(indice))):
            try:
                await pdf_de_la_tarjeta(nav, url, indice, i, carpeta)
            except Exception as e:
                falla(f"PDF de la tarjeta, corte {indice[i]['id']}: la revisión no terminó ({type(e).__name__}: {str(e)[:200]})")
        try:
            await html_sin_internet(nav, url, indice, carpeta)
        except Exception as e:
            falla(f"HTML sin internet: la revisión no terminó ({type(e).__name__}: {str(e)[:200]})")
        await nav.close()
    try:
        respaldo(indice, carpeta)
    except Exception as e:
        falla(f"respaldo: la revisión no terminó ({type(e).__name__}: {str(e)[:200]})")


if __name__ == "__main__":
    import asyncio
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1] if sys.argv[1].endswith("/") else sys.argv[1] + "/", sys.argv[2]))
    print("TARJETA: " + ("ROJO" if fallas else "VERDE CON AVISOS" if avisos else "VERDE"))
    sys.exit(1 if fallas else 0)
