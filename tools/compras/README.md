# Compras CHASEP · constructor

`build.py` convierte el Excel de compras que manda Vanessa (formato "TerritoryPurchases" del portal Hycite) en
`data/compras/<id>.json` y agrega el corte al inicio de `data/compras/index.json` (el dashboard de la raíz los lee).

```
python3 -I tools/compras/build.py /home/claude/compras/<id>/ /home/claude/distrib.xlsx <id>
```
- Lee la hoja "TODOS" (USD) si existe: columna D = "ID-NOMBRE", J = compras propias del periodo, K = año anterior, fila TOTALS.
- Valida que la suma de distribuidores cuadre con TOTALS (±1 USD); si no, sale con ERROR y no escribe nada.
- Clasifica con la hoja "DISTRUBUCIONES CHASEP & MEJAB" (export CSV público, `estructura.py`, mismas reglas que hycite-reportes):
  st = subterritorio, co = compañía (sube hasta quien se cuenta a sí mismo), pr = premier, ld = líder de su compañía,
  bj = baja (pestaña BAJAS), nv = nuevo (sin compras el año anterior; una baja nunca es nuevo). Quien no está en la hoja = "SIN CLASIFICAR".
- Premier de los "SIN CLASIFICAR": nunca CHASEP por omisión. Se sube por la cadena de patrocinadores del portal
  (`hycite-reportes/data/latest.json`, o la ruta en la variable `COMPRAS_PORTAL_JSON`) hasta 29365 (MEJAB) o 13588 (CHASEP);
  si no se puede, el premier queda "SIN CLASIFICAR" (sale aparte en la dona) y se avisa.
- Imprime un JSON con totales, variación y los IDs sin clasificar (para el aviso).
- Si el formato del Excel cambia ("no encontré filas ID-NOMBRE"), la tarea avisa a Alejandro y no publica.

## Corte desde el portal (sin Excel)
```
python3 -I tools/compras/build.py --portal /ruta/hycite-reportes/data/latest.json 2026-11 --fecha 2026-12-01
```
- Usa `compras.YTD` del JSON del portal (compras propias de cada distribuidor, año a la fecha vs mismo tramo del año anterior):
  `a/b` = mercancía + premiums, `am/bm` = solo mercancía (el dashboard muestra el selector "Concepto" cuando el corte los trae).
- Clasifica con `distribuidores{s,c,pr,est,p}` del mismo JSON (estructura oficial cruzada con la hoja). Bajas sin compras en
  ningún año se omiten. Valida que la suma de filas = totales del portal (±1 USD) y que meses cerrados + mes en curso = YTD.
- Imprime totales, variación y el reparto por premier (CHASEP / MEJAB).

Re-clasificar un corte ya publicado (solo filas "SIN CLASIFICAR"; montos intactos):
```
python3 -I tools/compras/build.py --reclasificar /ruta/hycite-reportes/data/latest.json 2026-S1
```
