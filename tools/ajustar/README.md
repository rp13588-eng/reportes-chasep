# Ajustar PDFs y PNGs de reportes (Alejandro, 3-dic-2026)

Todos los PDF y PNG que salen para reenviar a WhatsApp deben quedar **del tamaño de su contenido**:
sin hoja carta/A4, sin márgenes sobrantes, con letra legible en el celular. **No se cambia el diseño.**

- `ajustar.py entrada.pdf salida.pdf` — PDF hecho por un script (Bootcamp, CHASEP interno, HyCite, Quincena, Smartick…):
  rasteriza cada página a 200 dpi, recorta el fondo sobrante (orilla de 24 px) y arma el PDF con páginas del tamaño exacto.
- `ajustar.py entrada.png salida.png` — recorta el fondo sobrante de un PNG.
- `captura.py <url> <salida>` — dashboards HTML (Icebreakers, Radiografía, Compras, Crecimiento HyCite):
  página completa a 1000 px de ancho → `<salida>.png` y `<salida>.pdf` de una sola página, mismo tamaño.
