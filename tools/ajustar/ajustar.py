#!/usr/bin/env python3
"""Ajusta PDFs y PNGs de reportes al tamaño de su contenido (Alejandro, 3-dic-2026).

No cambia el diseño: solo quita la hoja (carta/A4) y los márgenes sobrantes.
Cada página queda del tamaño exacto de lo que trae, con una orilla de 24 px.

Uso:
  python3 ajustar.py entrada.pdf salida.pdf      # PDF -> PDF ajustado
  python3 ajustar.py entrada.png salida.png      # PNG -> PNG recortado
Requiere: pdftoppm (poppler-utils) y Pillow.
"""
import os, subprocess, sys, tempfile, glob
from PIL import Image, ImageChops

DPI = 200      # resolución al rasterizar páginas
PAD = 24       # orilla que se deja alrededor del contenido (px)
TOL = 14       # tolerancia para distinguir fondo de contenido


def fondo(im):
    w, h = im.size
    esquinas = [im.getpixel(p) for p in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))]
    return max(set(esquinas), key=esquinas.count)


def recortar(im):
    im = im.convert("RGB")
    bg = Image.new("RGB", im.size, fondo(im))
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > TOL else 0)
    box = diff.getbbox()
    if not box:
        return im
    x0, y0, x1, y1 = box
    return im.crop((max(0, x0 - PAD), max(0, y0 - PAD), min(im.width, x1 + PAD), min(im.height, y1 + PAD)))


def pdf(entrada, salida):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", entrada, os.path.join(t, "p")], check=True)
        paginas = [recortar(Image.open(f)) for f in sorted(glob.glob(os.path.join(t, "p*.png")))]
        if not paginas:
            sys.exit("ERROR: el PDF no tiene páginas")
        paginas[0].save(salida, "PDF", save_all=True, append_images=paginas[1:], resolution=DPI, quality=90)
    return len(paginas)


def png(entrada, salida):
    recortar(Image.open(entrada)).save(salida, "PNG", optimize=True)
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    e, s = sys.argv[1], sys.argv[2]
    n = pdf(e, s) if e.lower().endswith(".pdf") else png(e, s)
    print(f"OK {s} · {n} página(s)")
