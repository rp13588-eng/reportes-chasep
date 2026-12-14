# reportes-chasep

## Pruebas del dashboard de Compras (index.html de la raíz)

- `tools/verificar.sh rapido` — pruebas de la lógica (~1 s). Equivale a
  `node --test tools/compras/tests/` y `python3 -I -m unittest discover -s tools/compras/tests`.
- `tools/verificar.sh completo` — pruebas + la página local por dentro (cortes, vistas, PDF de respaldo) + lo que la
  tarea de Compras manda en su tarjeta (PDF de `captura.py` y HTML sin internet) + la página del Reporte HyCite contra
  `tools/hycite/data.json` (cifras, nombres de red, link de la vista y vistas guardadas) + el botón "Quitar todos" de
  cada filtro de selección múltiple (Compras y Reporte HyCite) + cuadre de CHASEP sin MEJAB entre tablero, portal y
  HyCite + cuadre entre lo que enseñan las páginas de Compras, Reporte HyCite y CHASEP interno + las copias de
  Cloudflare contra github.io (rojo si la de los cortes que lee Compras difiere o no deja leerlos desde otras páginas).
- `tools/verificar.sh publicado` — lo mismo que `completo`, leyendo el link publicado.
- `tools/verificar.sh preparar` — instala Playwright y PyMuPDF en `pruebas/.venv` (solo para los dos niveles con PDF).

Los niveles con PDF dejan `resumen.md`, los PDF y las imágenes en `pruebas/evidencia/<fecha-hora>-<nivel>/`.
Si a una fuente le falta un mes, la verificación avisa y sigue; solo una diferencia real entre fuentes la pone en rojo.

## Definiciones de red

- **CHASEP Global** = todo: CHASEP + MEJAB.
- **CHASEP** = todos los subterritorios menos MEJAB (incluye Healthy, HLC, Avantra, Impact, Ventures).
  En HyCite es la fila 13588.
- **MEJAB** = MEJAB, Cyclico y Jonphilip. En HyCite es la fila 29365.
- **Subterritorios**: cada uno por separado.
- El total CHASEP (sin MEJAB) debe dar lo mismo en todos los reportes.
