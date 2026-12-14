# Compras CHASEP · constructor y dashboard

Dashboard: https://rp13588-eng.github.io/reportes-chasep/ (`index.html` de la raíz + `assets/compras/core.js`).
`build.py` arma los cortes que el dashboard lee: `data/compras/<id>.json`, con el corte nuevo al inicio de
`data/compras/index.json`. Ese formato es el contrato con la tarea "Reporte Compras CHASEP" y no cambia.

| Qué | Dónde |
|---|---|
| Corte de la semana desde el corte del portal (lo que corre la tarea) | `build.py --corte-portal`, más abajo |
| Estructura oficial (sucursal, nivel, sponsor) | `build.py --estructura` |
| Corte desde un Excel de Vanessa (forma anterior; se conserva) | la sección que sigue |
| Lógica común del dashboard (redes, filtros, periodos, rankings, semáforo, vistas) | `assets/compras/core.js` |
| Pruebas y verificación con evidencia | `tools/verificar.sh` y el final de este archivo |

## Corte desde un Excel (forma anterior)
Convierte el Excel de compras que mandaba Vanessa (formato "TerritoryPurchases" del portal Hycite).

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
- Acepta cierres de mes (`compras.YTD.periodo` = AAAAMM) y cortes semanales (`"CURRENT"`: el mes sale de `fecha_corte`
  y el periodo dice hasta qué día llega en los dos años, p. ej. "ene-dic 2026 (al 7 dic)" vs "ene-dic 2025 (al 7 dic)").

## Corte de la semana (lo que corre la tarea a las 17:52; sin correo ni Excel)
```
python3 -I tools/compras/build.py --corte-portal            # hoy = fecha de CDMX
python3 -I tools/compras/build.py --corte-portal <base> --hoy 2026-12-14    # <base> = URL o carpeta con latest.json e historial/
```
- Fuente: lo que ya publicó la tarea "CHASEP interno" (9:28) o el cierre de mes en
  `https://hycite-reportes.chasep13588.workers.dev/data/` (copia de Cloudflare de hycite-reportes) (`latest.json`, `historial/index.json`, `historial/<fecha>.json`).
  No abre el portal ni pide sesión: usa la misma entrada de Alejandro de la mañana.
- Publica lo que falte en `data/compras/`: el corte semanal más reciente de esta semana (hoy y los 6 días anteriores;
  id = `AAAA-MM-DD` del corte) y los cierres de mes de los últimos 31 días (id = `AAAA-MM`, el mes que cierra).
  Del más viejo al más nuevo, así el más nuevo queda primero en `index.json` y es el que abre el dashboard.
- Mismo formato de `data/compras/<id>.json` e `index.json` que los demás cortes. Año a la fecha, mercancía + premiums
  (`a/b`) y solo mercancía (`am/bm`); es la misma cifra que el periodo "Año a la fecha" del dashboard.
- Imprime un JSON: `nuevos` (uno por corte: `id`, `fecha_corte`, `tipo_corte`, `periodo`, `total_actual`,
  `total_anterior`, `variacion_pct`, `por_premier`, `archivo`…), `ultimo_portal` y, si no hay nada nuevo, `motivo`.
- Sin corte nuevo (no hubo sesión en el portal): `nuevos` vacío, no escribe nada y termina en 0. No es falla.
  Por eso la tarea puede correr de lunes a sábado: publica el día en que el corte de la semana ya existe.
- Si el portal no responde o un corte no cuadra con sus totales (±1 USD): ERROR y no se escribe ninguno.
- Correrlo dos veces no duplica nada: lo ya publicado no se repite. El semanal de esta semana que ya estaba publicado
  sale en `ya_publicados` (mismos campos que `nuevos`), para que la tarea complete su tarjeta si una corrida anterior
  publicó y falló antes de dejarla. Los cierres ya publicados no salen ahí.

Re-clasificar un corte ya publicado (solo filas "SIN CLASIFICAR"; montos intactos):
```
python3 -I tools/compras/build.py --reclasificar /ruta/hycite-reportes/data/latest.json 2026-S1
```

## Estructura oficial para el dashboard (sucursal, nivel, sponsor)
```
python3 -I tools/compras/build.py --estructura
```
- Escribe `data/compras/estructura.json` desde la hoja "DISTRUBUCIONES CHASEP & MEJAB" (pestañas CHASEP, MEJAB y BAJAS):
  por distribuidor `n` nombre, `s` subterritorio, `pr` red, `c` compañía (líder), `nv` nivel, `suc` sucursal, `sp` sponsor,
  `est` activo/baja, `fb` fecha de baja. Solo esos campos; ninguna otra columna de la hoja se publica.
- Solo usa la librería estándar y `curl` (no necesita pandas ni el Excel): corre igual en la Mac.
- `generado` = último día en que cambió la hoja; `revisado` = última corrida. Hoja sin activos = ERROR y no se escribe nada.
- El dashboard lee de ahí sucursal y nivel. Las bajas que ya no están en la hoja toman la estructura del corte del portal
  (`hycite-reportes/data/latest.json`). Las bajas de la pestaña BAJAS no tienen sucursal: salen como "SIN SUCURSAL".

## Dashboard (raíz del repo)
- `index.html` + `assets/compras/core.js` (redes, filtros combinables, sumas y grupos; sin DOM).
- Redes: CHASEP Global = todo; CHASEP = todo menos la red MEJAB (incluye Healthy); MEJAB = MEJAB + Cyclico + Jonphilip.
- Contrato con la tarea del lunes: `<select id="fPeriodo">` con `value` = `data/compras/<id>.json`, y la página abre
  en la vista general del primer corte de `index.json` (lo usan el script de PDF de la tarea y `captura.py`).
- Periodos: el selector trae dos grupos. "Cortes publicados" = `data/compras/index.json` (lo que genera la tarea).
  "Portal Hycite" = se lee en vivo del corte de CHASEP interno (`hycite-reportes/data/latest.json` y
  `data/historial/`), sin tocar `data/compras/`: semana (acumulado de un corte menos el del corte anterior, con las
  dos fechas), mes, varios meses sumados, rango de mes a mes y año a la fecha; siempre contra el mismo tramo del año
  anterior. Monto = mercancía + premiums (o solo mercancía), igual que el corte oficial; misceláneos no se suman.
- Clasificación de esas filas: `estructura.json` primero y la estructura del corte del portal para quien no esté en la
  hoja. Los vigentes sin compras en el periodo salen en cero; una baja sin compras no sale. "Nuevo" se decide con el
  año a la fecha. Si las filas del portal no cuadran con sus totales (±1 USD) el dashboard lo avisa; no corrige nada.
- Los valores `portal:…` del selector no son archivos: la tarea solo debe elegir valores `data/compras/<id>.json`.
- Rankings y alertas (etapa 3, también en `core.js`): `elementos` + `ranking` dan top/bottom N y quién subió o bajó
  (en dólares o en %) por distribuidor, compañía, subterritorio, sucursal o nivel; `semaforo` pinta la variación
  (azul desde 0 %, rojo por debajo de −10 %, plateado en medio, "sin base" si no hubo compras en la base; los umbrales
  se cambian en pantalla y se guardan en el navegador); `filtrar` acepta `sem` para ver solo un color.
  "Comparar contra: periodo anterior" (`periodoPrevio` + `contraAnterior`) cambia la base del año pasado al tramo
  anterior (mes anterior, rango anterior del mismo largo o semana anterior); solo con periodos del portal ya cerrados.
- Compartir la vista (etapa 4): el periodo, los filtros, los rankings y el orden viajan después del `#` del link
  (`Core.vistaATexto` / `Core.textoAVista`; solo lo que cambió, p. ej. `#per=portal%3Ames&mes=202611&red=CHASEP`).
  Sin `#` la página abre en la vista general. "Copiar link" fija siempre el periodo. Al abrir un link, lo que no tiene
  la forma esperada se descarta y lo que ya no existe se avisa; el periodo solo puede ser un corte publicado o uno del
  portal. Los umbrales del semáforo que vengan en el link valen solo para esa visita.
- Vistas guardadas (etapa 5): "Vistas guardadas" en el panel de filtros (cerrado mientras no se usa; no sale en los
  PDF). Una vista = un nombre + el mismo texto del link; se guardan en el navegador (`localStorage`, clave
  `compras.vistas`). Guardada con el corte más reciente en pantalla no fija el periodo: abre siempre con el corte más
  nuevo. Lógica en `core.js`: `guardarVista`, `renombrarVista`, `borrarVista` (deja una marca con fecha para que la
  vista no reviva), `vistasVisibles`, `fusionarVistas` (de la misma vista gana el cambio más reciente).
  Sincronizar entre equipos: `nuevoCodigo` / `normalizarCodigo` (20 caracteres al azar) y `sincronizarVistas`
  (lee, junta y sube solo si hace falta; el código viaja en `Authorization: Bearer`, nunca en la dirección).
  El servicio es del Worker de chasep-app: `GET` y `PUT /compras/vistas` con cuerpo `{"vistas":[…]}` (404 = todavía no
  hay nada con ese código). Mientras `SYNC_URL` en `index.html` esté vacía la sección de sincronizar no se muestra y
  la página no llama a nadie; la página sin `#` sigue abriendo en la vista general aunque haya vistas guardadas.
- PDF: al imprimir (el botón, ⌘P o el PDF de la tarea) la tabla del ranking sale completa, con los títulos de columna
  en cada hoja; la página lo hace al recibir `beforeprint`, que también llega con el guion de la tarea. "PDF de esta
  vista" = resumen + tabla completa sin controles, en una sola hoja del alto del contenido (`prepararPdfVista` mide y
  pone `@page`); en pantallas angostas o tablas de más de 18,000 px sale en hojas carta.
- "Semana" es el único periodo del portal que necesita internet (lee `hycite-reportes/data/historial/`); sin conexión
  lo avisa. En el archivo sin internet de la tarjeta solo va el corte publicado que abre el dashboard: si se elige otro
  corte publicado (o un corte no se puede leer) la página dice "Sin datos" y lo avisa; no deja cifras de otro corte.
- Verificación: `tools/verificar.sh rapido | completo | publicado` (ver `CLAUDE.md`). `completo` y `publicado` hacen
  tres cosas y dejan todo en `pruebas/evidencia/<fecha-hora>-<nivel>/`:
  1. La página por dentro (`tools/verificar/pdf_tarea.py`): cada uno de los cortes más nuevos (3; `VERIFICAR_CORTES`)
     con el guion de respaldo de la tarea (PDF carta, tabla completa y títulos en cada hoja), un corte que no carga,
     las vistas guardadas, un mes del portal, la vista abierta desde su link y el PDF de esa vista.
  2. Lo que la tarea manda en su tarjeta (`tools/verificar/tarjeta_tarea.py`), con sus mismas herramientas:
     `captura.py "<link del corte>"` para el corte más nuevo (link sin `#`) y para el siguiente (link con `#per=…`):
     una hoja, completa, y el link abre ese corte con su total. Y `autocontenido.py` (de chasep-app) para el HTML sin
     internet: se abre con la red cortada y debe mostrar el corte más nuevo con su total, decir "Sin datos" en otro
     corte publicado y traer la foto fija para el iPhone. El respaldo con `ajustar.py` solo se prueba donde hay
     `pdftoppm`.
  3. El cuadre (`tools/verificar/cuadre.js`): CHASEP sin MEJAB entre tablero, portal y HyCite. Un corte semanal
     publicado se cuadra contra el año a la fecha del corte del portal de su misma fecha (HyCite no trae medio mes).
  En `completo` la página local se sirve con `tools/verificar/servidor.py`, que manda la misma cabecera
  `Access-Control-Allow-Origin` que GitHub Pages (sin ella el HTML sin internet no puede grabar los datos).
- Pruebas: `node --test tools/compras/tests/` y `python3 -I -m unittest discover -s tools/compras/tests`
  (incluyen las reglas de `tarjeta_tarea.py`: `test_verificar_tarjeta.py`).
  `tests/fixtures/` guarda dos cortes reales del portal (cierre de noviembre y semanal del 7-dic-2026), reducidos a
  compras y estructura, para comprobar que el año a la fecha del cierre es idéntico al corte oficial `2026-11`.
