#!/usr/bin/env python3
"""Captura un dashboard HTML como PNG y PDF del tamaño de su contenido (Alejandro, 3-dic-2026).

No cambia el diseño: toma la página completa a 1000 px de ancho (letra legible en el
celular), recorta los márgenes sobrantes y arma un PDF de una página del mismo tamaño.

Uso:
  python3 captura.py <url> <salida_sin_extension> [--espera 5]
  -> <salida>.png y <salida>.pdf
Requiere: Playwright con Chromium y Pillow (y ajustar.py en la misma carpeta).
"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from playwright.async_api import async_playwright
from ajustar import recortar

ANCHO = 1000

# Contraste (Alejandro, 3-dic-2026): textos grises claros más fuertes para que se lean
# en el celular. Solo oscurece variables de color de texto; no toca el diseño.
CONTRASTE = """
:root{--muted:#3E4A62!important;--ink3:#3E4A62!important;--ink2:#2A3550!important;
--warn:#4A5568!important;--plata:#4A4D50!important;--mut:#4A4466!important;}
"""


async def capturar(url, png, espera):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": ANCHO, "height": 900}, device_scale_factor=2)
        await pg.goto(url, wait_until="networkidle")
        await pg.add_style_tag(content=CONTRASTE)
        await pg.wait_for_timeout(int(espera * 1000))
        await pg.screenshot(path=png, full_page=True)
        await b.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    espera = 5.0
    if "--espera" in sys.argv:
        espera = float(sys.argv[sys.argv.index("--espera") + 1])
        args = [a for a in args if a != str(sys.argv[sys.argv.index("--espera") + 1])]
    if len(args) != 2:
        sys.exit(__doc__)
    url, base = args
    png, pdf = base + ".png", base + ".pdf"
    asyncio.run(capturar(url, png, espera))
    im = recortar(Image.open(png))
    im.save(png, "PNG", optimize=True)
    im.save(pdf, "PDF", resolution=200, quality=90)
    print(f"OK {png} y {pdf} · {im.size[0]}x{im.size[1]} px")
