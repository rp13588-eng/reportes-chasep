#!/bin/bash
# Verificación del dashboard de Compras CHASEP. Siempre deja evidencia.
#
#   tools/verificar.sh rapido      Pruebas (node + python). ~1 s. Se corre en cada cambio.
#   tools/verificar.sh completo    Rápido + la página por dentro (cortes, vistas, PDF de respaldo; página local)
#                                  + lo que la tarea manda en su tarjeta (PDF de captura.py y HTML sin internet)
#                                  + la página del Reporte HyCite contra su archivo de datos
#                                  + cuadre de CHASEP sin MEJAB: tablero vs portal vs HyCite
#                                  + cuadre entre páginas: Compras, Reporte HyCite y CHASEP interno
#                                  + copias de Cloudflare: lo mismo que github.io y con permiso de lectura. Antes de publicar.
#   tools/verificar.sh publicado   Lo mismo que completo, pero contra el link publicado. Después de publicar.
#                                  Para revisar la copia de Cloudflare completa:
#                                  VERIFICAR_URL=https://reportes-chasep.chasep13588.workers.dev/ tools/verificar.sh publicado
#   tools/verificar.sh preparar    Instala lo necesario para los PDF (Playwright y PyMuPDF) en pruebas/.venv.
#
# Evidencia (no se sube al repo): pruebas/evidencia/<fecha-hora>-<nivel>/resumen.md, PDF e imágenes.
# Código de salida: 0 = verde (con o sin avisos) · 1 = rojo. Si a una fuente le falta un mes, avisa y no bloquea.
set -u
cd "$(dirname "$0")/.." || exit 1
RAIZ="$PWD"
NIVEL="${1:-rapido}"
PUBLICADO="${VERIFICAR_URL:-https://rp13588-eng.github.io/reportes-chasep/}"
PORTAL="${VERIFICAR_PORTAL:-https://hycite-reportes.chasep13588.workers.dev/data/latest.json}"   # la copia que lee Compras
PUERTO="${VERIFICAR_PUERTO:-8766}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

pruebas() {   # 0 = verde · 1 = alguna prueba falla · 3 = no se pudieron correr (falta node o python)
  local rc=0
  if ! command -v node >/dev/null 2>&1 || [ ! -x /usr/bin/python3 ]; then
    echo "AVISO · no encontré node o python3: no corrí las pruebas"; return 3
  fi
  echo "\$ node --test tools/compras/tests/"
  node --test tools/compras/tests/ 2>&1 | grep -E '^(#|ℹ) (tests|pass|fail) |^not ok|^✖' ; [ "${PIPESTATUS[0]}" = 0 ] || rc=1
  echo "\$ python3 -I -m unittest discover -s tools/compras/tests"
  /usr/bin/python3 -I -m unittest discover -s tools/compras/tests 2>&1 | tail -4 ; [ "${PIPESTATUS[0]}" = 0 ] || rc=1
  return $rc
}

python_pdf() {   # python que tenga Playwright
  local c
  for c in "${VERIFICAR_PY:-}" "$RAIZ/pruebas/.venv/bin/python"; do
    [ -n "$c" ] && [ -x "$c" ] && "$c" -c 'import playwright' 2>/dev/null && { echo "$c"; return 0; }
  done
  return 1
}

case "$NIVEL" in
  rapido)
    salida="$(pruebas)"; rc=$?
    echo "$salida"
    [ $rc = 0 ] && { echo "RÁPIDO: VERDE"; exit 0; }
    [ $rc = 3 ] && { echo "RÁPIDO: NO SE PUDO CORRER"; exit 3; }
    node --test tools/compras/tests/ 2>&1 | grep -A14 -E '^not ok|^✖' | head -60
    echo "RÁPIDO: ROJO"; exit 1 ;;

  preparar)
    /usr/bin/python3 -m venv pruebas/.venv && pruebas/.venv/bin/pip -q install --upgrade pip \
      && pruebas/.venv/bin/pip -q install 'playwright==1.60.0' pymupdf pillow && pruebas/.venv/bin/playwright install chromium \
      && echo "Listo: pruebas/.venv"
    exit $? ;;

  completo|publicado) ;;
  *) sed -n '2,12p' "$0"; exit 2 ;;
esac

EVID="$RAIZ/pruebas/evidencia/$(date +%Y-%m-%d_%H%M)-$NIVEL"
mkdir -p "$EVID"
RES="$EVID/resumen.md"
ROJO=0; AVISOS=0
nota() { printf '%s\n' "$*" | tee -a "$RES"; }
bloque() { printf '\n```\n%s\n```\n' "$1" >> "$RES"; printf '%s\n' "$1"; }

nota "# Verificación $NIVEL · Compras CHASEP · $(date '+%Y-%m-%d %H:%M')"
nota ""
nota "- Versión: $(git log -1 --format='%h %s' 2>/dev/null) · rama $(git rev-parse --abbrev-ref HEAD 2>/dev/null)$( [ -n "$(git status --porcelain 2>/dev/null)" ] && echo ' · con cambios sin guardar')"

# 1. Pruebas
nota ""; nota "## 1. Pruebas"
salida="$(pruebas)"; rc=$?
bloque "$salida"
case $rc in
  0) nota "Resultado: VERDE" ;;
  3) nota "Resultado: AVISO · no se pudieron correr las pruebas"; AVISOS=1 ;;
  *) nota "Resultado: ROJO"; ROJO=1 ;;
esac

# 2. Página a revisar
if [ "$NIVEL" = completo ]; then
  URL="http://127.0.0.1:$PUERTO/"
  /usr/bin/python3 -I tools/verificar/servidor.py "$PUERTO" >/dev/null 2>&1 &   # como GitHub Pages: con Access-Control-Allow-Origin
  SERVIDOR=$!
  trap 'kill $SERVIDOR 2>/dev/null' EXIT
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -sf -o /dev/null "$URL" && break; sleep 0.3; done
else
  URL="$PUBLICADO"
fi
nota "- Página revisada: $URL"

# 3. La página por dentro, y lo que la tarea manda en su tarjeta
nota ""; nota "## 2. La página: cortes publicados, vistas y PDF de respaldo"
if PY="$(python_pdf)"; then
  salida="$("$PY" tools/verificar/pdf_tarea.py "$URL" "$EVID" 2>&1)"; rc=$?
  bloque "$salida"
  [ $rc = 0 ] || ROJO=1
  printf '%s' "$salida" | grep -q '^AVISO' && AVISOS=1
  nota ""; nota "## 3. Lo que la tarea manda en su tarjeta: PDF de captura.py y HTML sin internet"
  salida="$("$PY" tools/verificar/tarjeta_tarea.py "$URL" "$EVID" 2>&1)"; rc=$?
  bloque "$salida"
  [ $rc = 0 ] || ROJO=1
  printf '%s' "$salida" | grep -q '^AVISO' && AVISOS=1
else
  nota "FALLA · no hay Playwright para sacar el PDF. Corre: tools/verificar.sh preparar"
  ROJO=1
fi

# 4. Reporte HyCite (p/crecimiento-hycite): la página contra su archivo de datos, y la base común
nota ""; nota "## 4. Reporte HyCite: lo que enseña la página contra tools/hycite/data.json"
DATOS_HYCITE="tools/hycite/data.json"
if [ "$NIVEL" = publicado ]; then   # la página publicada se armó con el archivo que está en GitHub, no con el de este clon
  if git fetch -q origin 2>/dev/null && git show origin/main:tools/hycite/data.json > "$EVID/hycite-data.json" 2>/dev/null; then
    DATOS_HYCITE="$EVID/hycite-data.json"
  else
    rm -f "$EVID/hycite-data.json"
    nota "AVISO · no pude leer el archivo de datos publicado; comparo contra el de este clon"; AVISOS=1
  fi
fi
if [ -n "${PY:-}" ]; then
  salida="$("$PY" tools/verificar/foto_hycite.py "${URL}p/crecimiento-hycite/" "$EVID/foto-hycite.json" --captura "$EVID" 2>&1)"; rc=$?
  bloque "$(printf '%s' "$salida" | tail -2)"
  [ $rc = 0 ] || ROJO=1
  if [ -f "$EVID/foto-hycite.json" ]; then
    salida="$(/usr/bin/python3 -I tools/verificar/revisar_hycite.py "$EVID/foto-hycite.json" "$DATOS_HYCITE" --pantalla "$EVID/pantalla-hycite.json" 2>&1)"; rc=$?
    bloque "$salida"
    [ $rc = 0 ] || ROJO=1
  fi
  salida="$("$PY" tools/verificar/vista_hycite.py "${URL}p/crecimiento-hycite/" "$EVID" 2>&1)"; rc=$?   # link de la vista y vistas guardadas
  bloque "$salida"
  [ $rc = 0 ] || ROJO=1
else
  nota "FALLA · no hay Playwright para abrir la página. Corre: tools/verificar.sh preparar"; ROJO=1
fi
salida="$(/usr/bin/python3 -I tools/verificar/core_igual.py $([ "$NIVEL" = publicado ] && echo --publicado) 2>&1)"
bloque "$salida"
printf '%s' "$salida" | grep -q '^AVISO' && AVISOS=1

# 4 bis. "Quitar todos" en cada filtro de selección múltiple (Compras y Reporte HyCite)
nota ""; nota "## 4 bis. Botón \"Quitar todos\" en los filtros de selección múltiple"
if [ -n "${PY:-}" ]; then
  salida="$("$PY" tools/verificar/quitar_todos.py listas "$URL" "$EVID" quitar-todos-compras 2>&1)"; rc=$?
  bloque "Compras
$salida"
  [ $rc = 0 ] || ROJO=1
  salida="$("$PY" tools/verificar/quitar_todos.py territorios "${URL}p/crecimiento-hycite/" "$EVID" quitar-todos-hycite 2>&1)"; rc=$?
  bloque "Reporte HyCite
$salida"
  [ $rc = 0 ] || ROJO=1
else
  nota "FALLA · no hay Playwright para abrir la página. Corre: tools/verificar.sh preparar"; ROJO=1
fi

# 5. Cuadre de tres fuentes
nota ""; nota "## 5. Cuadre CHASEP sin MEJAB: tablero vs portal vs HyCite"
if curl -sf --max-time 40 -o "$EVID/portal-latest.json" "$PORTAL"; then
  ARG_PORTAL=(--portal "$EVID/portal-latest.json")
else
  ARG_PORTAL=(); rm -f "$EVID/portal-latest.json"
fi
ARG_PANT=(); [ -f "$EVID/pantalla.json" ] && ARG_PANT=(--pantalla "$EVID/pantalla.json")
salida="$(node tools/verificar/cuadre.js ${ARG_PORTAL[@]+"${ARG_PORTAL[@]}"} ${ARG_PANT[@]+"${ARG_PANT[@]}"} --json "$EVID/cuadre.json" 2>&1)"; rc=$?
printf '\n%s\n' "$salida" >> "$RES"; printf '%s\n' "$salida"
[ $rc = 0 ] || ROJO=1
printf '%s' "$salida" | grep -q 'VERDE CON AVISOS' && AVISOS=1

# 6. Cuadre entre páginas: lo que ENSEÑAN Compras, Reporte HyCite y CHASEP interno (CHASEP sin MEJAB, mes por mes)
nota ""; nota "## 6. Cuadre entre páginas: Compras, Reporte HyCite y CHASEP interno"
# CHASEP interno vive en otro repo: se usa la última foto de su propia verificación (la que diga VERIFICAR_FOTO_INTERNO
# o la más nueva del clon). Si no hay, avisa y no bloquea.
FOTO_INTERNO="${VERIFICAR_FOTO_INTERNO:-$(ls -t "${VERIFICAR_CLON_HYCITE:-$HOME/dashboards-hycite}"/pruebas/evidencia/*/foto.json 2>/dev/null | head -1)}"
salida="$(/usr/bin/python3 -I tools/verificar/cuadre_pantallas.py --compras "$EVID/pantalla.json" --hycite "$EVID/pantalla-hycite.json" --interno "${FOTO_INTERNO:-no-hay}" 2>&1)"; rc=$?
bloque "$salida"
[ $rc = 0 ] || ROJO=1
printf '%s' "$salida" | grep -q 'VERDE CON AVISOS' && AVISOS=1

# 7. Copias de Cloudflare (siguen sirviendo cuando los repos sean privados; Compras ya lee los cortes de una)
nota ""; nota "## 7. Copias de Cloudflare contra github.io"
salida="$(/usr/bin/python3 -I tools/verificar/copias.py --espera "${VERIFICAR_ESPERA_COPIAS:-180}" 2>&1)"; rc=$?
bloque "$salida"
[ $rc = 0 ] || ROJO=1
printf '%s' "$salida" | grep -q '^AVISO' && AVISOS=1

nota ""; nota "## Resultado"
if [ $ROJO = 1 ]; then nota "**ROJO — no publicar.**"
elif [ $AVISOS = 1 ]; then nota "**VERDE CON AVISOS** (los avisos no bloquean; están arriba)."
else nota "**VERDE**"; fi
nota ""
nota "Evidencia: $EVID"
ls -1 "$EVID" | sed 's/^/  - /' | tee -a "$RES"
exit $ROJO
