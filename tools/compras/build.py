#!/usr/bin/env python3
"""Reporte Compras CHASEP: Excel de Vanessa (TerritoryPurchases del portal Hycite) -> data/compras/<periodo_id>.json
y data/compras/index.json para el dashboard https://rp13588-eng.github.io/reportes-chasep/

Uso (dos formas):
  python3 -I tools/compras/build.py <carpeta_o_archivo> <distrib.xlsx> <id>          (la usa la tarea programada)
  python3 -I tools/compras/build.py <carpeta_o_archivo> <id> "<periodo>" "<periodo comparativo>"
  <carpeta>: toma el .xls/.xlsx cuyo nombre diga "compra"/"purchase" (si no, el primero). Si no das los textos
  del periodo, se leen del encabezado del Excel ("MES HASTA LA FECHA - <MES AAAA>" o "AAAA-MM-DD - AAAA-MM-DD").
  Opcional: --fecha AAAA-MM-DD (fecha de generado; por omisión hoy).

Entrada alternativa SIN Excel: el JSON del portal (hycite-reportes/data/latest.json, cierre o corte del portal):
  python3 -I tools/compras/build.py --portal <latest.json> <id>        ej. --portal latest.json 2026-11
  Toma compras.YTD (propias de cada distribuidor, año actual vs año anterior): a/b = mercancía + premiums,
  am/bm = solo mercancía. Clasifica con distribuidores{s,c,pr,est,p} del mismo JSON (estructura oficial).
  python3 -I tools/compras/build.py --reclasificar <latest.json> <id>  re-clasifica un corte ya publicado
  (solo filas "SIN CLASIFICAR" y premier): no cambia montos.
Corte de la semana, sin Excel y sin correo (la usa la tarea programada del lunes):
  python3 -I tools/compras/build.py --corte-portal [<base>] [--hoy AAAA-MM-DD]
  Lee lo que publicó el portal (<base>/latest.json y <base>/historial/; por omisión hycite-reportes en GitHub Pages)
  y arma los cortes que falten: el semanal de esta semana (id = fecha del corte) y los cierres del último mes
  (id = AAAA-MM). Imprime {"ok", "nuevos": [...], "ultimo_portal", "motivo"}; sin corte nuevo no escribe nada.
Estructura oficial para el dashboard (sucursal, nivel, sponsor, compañía, subterritorio de cada distribuidor):
  python3 -I tools/compras/build.py --estructura        escribe data/compras/estructura.json desde la hoja
  "DISTRUBUCIONES CHASEP & MEJAB" (solo librería estándar + curl; no necesita pandas ni Excel).
Premier: nunca CHASEP por omisión. Si el distribuidor no está en la estructura se sube por la cadena de
patrocinadores (p) hasta 29365 (MEJAB) o 13588 (CHASEP); si no se puede, queda "SIN CLASIFICAR" y se avisa.

Formato esperado (el mismo del Excel "Export > EXCEL" del portal y de los reportes de Vanessa):
  hoja "TODOS" si existe (USD; se ignoran "MX" y "Vendedor"); columna D = "ID-NOMBRE";
  columna J = compras propias periodo actual; columna K = propias año anterior; fila "TOTALS" al final.
Clasificación: hoja "DISTRUBUCIONES CHASEP & MEJAB" (tools/compras/estructura.py).
Valida que la suma de filas cuadre con TOTALS (tolerancia 1 USD). Si el formato no se reconoce, sale con error
y NO escribe nada (la tarea debe avisar a Alejandro).
"""
import json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import estructura  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def num(v):
    try:
        if v is None or (isinstance(v, float) and v != v):
            return 0.0
        if isinstance(v, str):
            v = v.replace(",", "").replace("$", "").strip() or 0
        return round(float(v), 2)
    except Exception:
        return None


def leer(path):
    import pandas as pd
    xl = pd.ExcelFile(path)
    hoja = next((h for h in xl.sheet_names if h.strip().upper() == "TODOS"), xl.sheet_names[0])
    df = xl.parse(hoja, header=None)
    filas, total = [], None
    for _, r in df.iterrows():
        vals = list(r.values) + [None] * 12
        d = str(vals[3]) if vals[3] is not None else ""
        m = re.match(r"^\s*(\d{3,7})\s*-\s*(.+?)\s*$", d)
        if m:
            a, b = num(vals[9]), num(vals[10])
            if a is None or b is None:
                sys.exit(f"ERROR: montos no numéricos en la fila de {m.group(1)}: J={vals[9]!r} K={vals[10]!r}")
            filas.append((m.group(1), m.group(2).upper(), a, b))
        elif any(isinstance(x, str) and x.strip().upper().startswith("TOTALS") for x in vals[:6]):
            total = (num(vals[9]), num(vals[10]))
    if not filas:
        sys.exit(f"ERROR: no encontré filas 'ID-NOMBRE' en la columna D de la hoja '{hoja}'. Formato no reconocido.")
    return hoja, filas, total


MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_L = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]


# ---------------------------------------------------------------- estructura del portal (hycite-reportes)
RAIZ_CHASEP, RAIZ_MEJAB = "13588", "29365"
# Copia de Cloudflare de hycite-reportes (se actualiza sola desde GitHub). raw.githubusercontent deja de servir
# cuando el repo se vuelve privado.
PORTAL_URL = "https://hycite-reportes.chasep13588.workers.dev/data/latest.json"


def cargar_portal(ruta):
    """latest.json de hycite-reportes (ruta local o URL)."""
    if re.match(r"^https?://", ruta or ""):
        import subprocess
        out = subprocess.run(["curl", "-sfL", "--max-time", "30", ruta], capture_output=True, check=True).stdout
        return json.loads(out.decode("utf-8"))
    return json.load(open(ruta))


def premier_por_cadena(i, D):
    """Sube por los patrocinadores (p) hasta 29365 (MEJAB) o 13588 (CHASEP). None si la cadena no llega."""
    vistos, cur = set(), i
    while cur and cur not in vistos:
        if cur == RAIZ_MEJAB:
            return "MEJAB"
        if cur == RAIZ_CHASEP:
            return "CHASEP"
        vistos.add(cur)
        cur = (D.get(cur) or {}).get("p") or ""
    return None


def nombre_compania(c, P, nombres=None):
    if nombres and c in nombres:
        return nombres[c]
    comp = (P.get("companias") or {}).get(c) or {}
    return (comp.get("nombre") or (P["distribuidores"].get(c) or {}).get("n") or c).strip().upper()


def clasificar_portal(i, P, nombres=None):
    """-> (st, co, pr, bj, ld, est) con la estructura del JSON del portal."""
    D = P["distribuidores"]
    x = D.get(i)
    pr_cad = premier_por_cadena(i, D) if x else None
    if x and x.get("s"):
        c = x.get("c") or i
        est = x.get("est") or "activo"
        pr = x.get("pr") or pr_cad or "SIN CLASIFICAR"
        return x["s"], nombre_compania(c, P, nombres), pr, est == "baja", (c == i and est == "activo"), est
    est = (x or {}).get("est") or ""
    return "SIN CLASIFICAR", "SIN CLASIFICAR", pr_cad or "SIN CLASIFICAR", est == "baja", False, est


def escribir_corte(data, pid, per, per_cmp, fecha, label=None, raiz=None):
    raiz = raiz or ROOT
    os.makedirs(os.path.join(raiz, "data", "compras"), exist_ok=True)
    out = os.path.join(raiz, "data", "compras", pid + ".json")
    json.dump(data, open(out, "w"), ensure_ascii=False, indent=1)
    idx_p = os.path.join(raiz, "data", "compras", "index.json")
    idx = json.load(open(idx_p)) if os.path.exists(idx_p) else {"periodos": []}
    previo = next((p for p in idx["periodos"] if p.get("id") == pid), None)
    entrada = {"id": pid, "label": label or f"{per} (vs {per_cmp})", "archivo": f"data/compras/{pid}.json",
               "generado": fecha, "tipo": "compras"}
    if previo:   # re-generar no cambia el orden del índice
        previo.clear(); previo.update(entrada)
    else:
        idx["periodos"].insert(0, entrada)
    json.dump(idx, open(idx_p, "w"), ensure_ascii=False, indent=2)
    return out


CAMPOS_ESTRUCTURA = ("n", "s", "pr", "c", "nv", "suc", "sp", "est", "fb")


def estructura_json(e, fecha):
    """estructura.construir() -> contenido de data/compras/estructura.json. Solo los campos de la hoja oficial
    que usa el dashboard (nombre, subterritorio, premier, compañía, nivel, sucursal, sponsor, estado, fecha de baja)."""
    orden = lambda i: (0, int(i)) if str(i).isdigit() else (1, str(i))
    dist = {i: {k: (e["distribuidores"][i].get(k) or "") for k in CAMPOS_ESTRUCTURA}
            for i in sorted(e["distribuidores"], key=orden)}
    return {"generado": fecha, "revisado": fecha, "hoja": "DISTRUBUCIONES CHASEP & MEJAB", "fuente": e.get("fuente", ""),
            "activos": sum(1 for d in dist.values() if d["est"] == "activo"),
            "bajas": sum(1 for d in dist.values() if d["est"] != "activo"),
            "distribuidores": dist,
            "companias": {c: {"nombre": v.get("nombre", ""), "s": v.get("s", "")} for c, v in sorted(e.get("companias", {}).items())},
            "subterritorios": e.get("subterritorios", {}), "avisos": e.get("avisos", [])}


def escribir_estructura(e, fecha, root=None):
    """Escribe data/compras/estructura.json. Hoja sin activos = ERROR y no se toca el archivo anterior.
    `generado` solo cambia cuando cambió la hoja; `revisado` es la fecha de esta corrida."""
    data = estructura_json(e, fecha)
    if not data["activos"]:
        sys.exit("ERROR: la hoja DISTRUBUCIONES CHASEP & MEJAB vino sin distribuidores activos; no escribí la estructura.")
    out = os.path.join(root or ROOT, "data", "compras", "estructura.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        try:
            previo = json.load(open(out, encoding="utf-8"))
            sin_fechas = lambda j: {k: v for k, v in j.items() if k not in ("generado", "revisado")}
            if sin_fechas(previo) == sin_fechas(data):
                data["generado"] = previo.get("generado", fecha)
        except Exception:
            pass   # archivo anterior ilegible: se reemplaza
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out


def main_estructura(fecha):
    e = estructura.construir()
    out = escribir_estructura(e, fecha)
    j = json.load(open(out, encoding="utf-8"))
    print(json.dumps({"ok": True, "activos": j["activos"], "bajas": j["bajas"], "generado": j["generado"],
                      "revisado": j["revisado"], "avisos": j["avisos"][:5], "archivo": os.path.relpath(out, ROOT)},
                     ensure_ascii=False))


def resumen_premier(salida):
    r = {}
    for d in salida:
        x = r.setdefault(d["pr"], {"actual": 0.0, "anterior": 0.0})
        x["actual"] += d["a"]; x["anterior"] += d["b"]
    return {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in sorted(r.items())}


REDES = ("CHASEP Global", "CHASEP", "MEJAB")
def _pct_linea(a, b):
    if not b:
        return "—"
    r = round((a / b - 1) * 100, 1)
    return ("+" if r > 0 else "-" if r < 0 else "") + f"{abs(r):.1f}%"


def linea_redes(salida, etiqueta=""):
    """Las tres redes del corte (campo `pr`), año a la fecha contra el año anterior. `etiqueta` es el periodo que
    va junto a lo grande ("al 7 dic" en un corte semanal, "ene-nov" en un cierre de mes).
    -> (redes {nombre: {actual, anterior, variacion_pct}}, línea para el indicador y el pie de la tarjeta, aviso).
    Si las redes no suman CHASEP Global (compras sin red), no hay línea y el aviso dice cuánto falta."""
    t = {n: [0.0, 0.0] for n in REDES}
    for d in salida:
        for n in ("CHASEP Global", d["pr"]):
            if n in t:
                t[n][0] += d["a"]; t[n][1] += d["b"]
    redes = {n: {"actual": round(a, 2), "anterior": round(b, 2), "variacion_pct": round((a / b - 1) * 100, 1) if b else None}
             for n, (a, b) in t.items()}
    falta = [t["CHASEP Global"][k] - t["CHASEP"][k] - t["MEJAB"][k] for k in (0, 1)]
    if max(abs(x) for x in falta) > 1:
        return redes, None, (f"Las redes no suman CHASEP Global: hay ${falta[0]:,.0f} de este año y ${falta[1]:,.0f} "
                             "del año anterior sin red (ni CHASEP ni MEJAB).")
    nombre = lambda n: f"{n} {etiqueta}" if etiqueta and n == REDES[0] else n
    return redes, " · ".join(f"{nombre(n)}: ${round(t[n][0]):,} ({_pct_linea(*t[n])})" for n in REDES), None


def periodo_portal(P):
    """-> (año, mes, cierre, día). El cierre de mes trae compras.YTD.periodo = AAAAMM; el corte semanal trae
    "CURRENT" y su mes es el de fecha_corte (el portal compara contra el mismo tramo, al mismo día, del año anterior)."""
    periodo = str(((P.get("compras") or {}).get("YTD") or {}).get("periodo") or "")
    fc = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(P.get("fecha_corte") or ""))
    cierre = P.get("tipo_corte") == "cierre"
    if re.match(r"^\d{6}$", periodo):
        return int(periodo[:4]), int(periodo[4:]), cierre, int(fc.group(3)) if fc else None
    if periodo == "CURRENT" and fc and not cierre:
        return int(fc.group(1)), int(fc.group(2)), False, int(fc.group(3))
    sys.exit(f"ERROR: no pude saber el periodo del corte del portal (compras.YTD.periodo = {periodo!r}, "
             f"fecha_corte = {P.get('fecha_corte')!r}, tipo_corte = {P.get('tipo_corte')!r}).")


def id_corte(P):
    """Id del corte de Compras: AAAA-MM (el mes que cierra) si es cierre; la fecha del corte si es semanal."""
    y, m, cierre, _ = periodo_portal(P)
    return f"{y}-{m:02d}" if cierre else str(P["fecha_corte"])


def armar_portal(P, pid, fecha):
    """Corte de Compras (año a la fecha) desde un corte del portal. No escribe nada.
    -> (data con el formato de data/compras/<id>.json, etiqueta para index.json, resumen para la tarea)."""
    C = P.get("compras") or {}
    Y = C.get("YTD")
    if not Y or not Y.get("filas") or not P.get("distribuidores"):
        sys.exit("ERROR: el JSON no trae compras.YTD.filas o distribuidores. Formato no reconocido.")
    y, m, cierre, dia = periodo_portal(P)
    tramo = MESES[0] if m == 1 else f"{MESES[0]}-{MESES[m-1]}"
    cola = "" if cierre else f" (al {dia} {MESES[m-1]})"
    per, per_cmp = f"{tramo} {y}{cola}", f"{tramo} {y-1}{cola}"
    avisos = []
    if not cierre:
        avisos.append(f"Corte '{P.get('tipo_corte')}' (no es cierre de mes): el último mes va parcial.")
    # validaciones: filas = totales del portal; meses cerrados + mes en curso = año a la fecha
    tot = Y.get("totales") or {}
    sa = round(sum(r[1] + r[2] for r in Y["filas"]), 2); sb = round(sum(r[4] + r[5] for r in Y["filas"]), 2)
    if tot and (abs(sa - tot["M"] - tot["P"]) > 1 or abs(sb - tot["pM"] - tot["pP"]) > 1):
        sys.exit(f"ERROR: la suma de distribuidores no cuadra con los totales del portal: {sa} vs {tot['M'] + tot['P']}, {sb} vs {tot['pM'] + tot['pP']}")
    meses = C.get("meses") or {}
    if meses and C.get("MTD"):
        s = sum(r[1] + r[2] for f in meses.values() for r in f) + sum(r[1] + r[2] for r in C["MTD"]["filas"])
        if abs(s - sa) > 5:
            avisos.append(f"Meses cerrados + mes en curso (${s:,.2f}) no cuadran con el año a la fecha (${sa:,.2f}).")
    for e in P.get("errores") or []:
        if e.startswith("compras"):
            avisos.append("Portal: " + e)
    D = P["distribuidores"]
    salida, sin, sin_pr = [], [], []
    for r in Y["filas"]:
        i = str(r[0])
        am, ap, bm, bp = r[1], r[2], r[4], r[5]
        a, b = round(am + ap, 2), round(bm + bp, 2)
        st, co, pr, bj, ld, est = clasificar_portal(i, P)
        if a == 0 and b == 0 and bj:
            continue   # baja sin compras en ningún año: no aporta
        x = D.get(i) or {}
        nm = (x.get("pn") or x.get("n") or i).strip().upper()
        if st == "SIN CLASIFICAR" and (a or b):
            sin.append(f"{i} {nm}")
        if pr == "SIN CLASIFICAR":
            sin_pr.append(f"{i} {nm}")
        salida.append({"id": i, "nm": nm, "st": st, "co": co, "pr": pr, "ld": ld, "bj": bj,
                       "a": a, "b": b, "am": round(am, 2), "bm": round(bm, 2),
                       "nv": (est == "nuevo") or (b == 0 and not bj)})
    salida.sort(key=lambda d: -d["a"])
    ta, tb = round(sum(d["a"] for d in salida), 2), round(sum(d["b"] for d in salida), 2)
    if abs(ta - sa) > 0.05 or abs(tb - sb) > 0.05:
        sys.exit(f"ERROR: el corte ({ta}, {tb}) no cuadra con el portal ({sa}, {sb})")
    fc = P.get("fecha_corte", "")
    corte = (f"cierre de {MESES_L[m-1].lower()} {y}, extraído el {fc}" if cierre
             else f"corte {P.get('tipo_corte', '')} al {fc}")
    nota = (f"Fuente: portal Hycite, compras propias de cada distribuidor (año a la fecha {per} vs {per_cmp}), "
            f"{corte}. Clasificación: estructura oficial DISTRUBUCIONES CHASEP & MEJAB "
            f"cruzada con el árbol del portal (bajas suman al subterritorio de su patrocinador).")
    if sin:
        nota += " Sin clasificar: " + ", ".join(sin[:15]) + "."
    data = {"periodo": per, "periodo_comparativo": per_cmp, "periodo_id": pid, "generado": fecha,
            "fuente": "portal Hycite · " + corte,
            "conceptos": {"MP": "Mercancía + premiums", "M": "Solo mercancía"},
            "nota": nota, "dist": salida}
    T = MESES[0].capitalize() if m == 1 else f"{MESES[0].capitalize()} - {MESES[m-1].capitalize()}"
    T2 = T.replace(" - ", "-")
    label = f"{T} {y} (vs {T2} {y-1})" + ("" if cierre else f" · al {dia} {MESES[m-1]}")
    res = {"id": pid, "fecha_corte": fc, "tipo_corte": P.get("tipo_corte", ""), "periodo": per,
           "periodo_comparativo": per_cmp, "label": label, "distribuidores": len(salida), "total_actual": ta,
           "total_anterior": tb, "variacion_pct": round((ta / tb - 1) * 100, 1) if tb else None,
           "solo_mercancia": [round(sum(d["am"] for d in salida), 2), round(sum(d["bm"] for d in salida), 2)],
           "por_premier": resumen_premier(salida), "sin_clasificar": sin, "premier_sin_resolver": sin_pr,
           "avisos": avisos, "archivo": f"data/compras/{pid}.json"}
    res["redes"], res["linea_redes"], aviso = linea_redes(salida, tramo if cierre else f"al {dia} {MESES[m-1]}")
    if aviso:
        avisos.append(aviso)
    return data, label, res


def main_portal(ruta, pid, fecha):
    data, label, res = armar_portal(cargar_portal(ruta), pid, fecha)
    escribir_corte(data, pid, data["periodo"], data["periodo_comparativo"], fecha, label)
    print(json.dumps({"ok": True, "fuente": "portal", **res}, ensure_ascii=False))


PORTAL_BASE = "https://hycite-reportes.chasep13588.workers.dev/data"  # copia de Cloudflare de hycite-reportes
DIAS_SEMANAL, DIAS_CIERRE = 6, 31


def hoy_cdmx(utc=None):
    """Fecha de hoy en CDMX (UTC-6 todo el año), aunque la máquina esté en UTC."""
    utc = utc or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    return (utc - datetime.timedelta(hours=6)).date().isoformat()


def elegir_cortes(cortes, publicados, hoy):
    """De los cortes del portal [{fecha, tipo, id}], los que toca publicar hoy, del más viejo al más nuevo:
    el semanal más reciente de esta semana (hoy y los 6 días anteriores) y los cierres de mes del último mes.
    Nunca uno ya publicado ni uno con fecha futura."""
    h = datetime.date.fromisoformat(hoy)

    def edad(c):
        return (h - datetime.date.fromisoformat(c["fecha"])).days

    cierres = [c for c in cortes if c["tipo"] == "cierre" and 0 <= edad(c) <= DIAS_CIERRE]
    semanales = sorted((c for c in cortes if c["tipo"] != "cierre" and 0 <= edad(c) <= DIAS_SEMANAL),
                       key=lambda c: c["fecha"])
    elegidos, vistos = [], set(publicados)
    for c in sorted(cierres + semanales[-1:], key=lambda c: c["fecha"]):
        if c["id"] not in vistos:
            vistos.add(c["id"]); elegidos.append(c)
    return elegidos


def leer_portal(base, rel):
    """Un archivo de hycite-reportes/data: `base` puede ser la URL publicada o una carpeta local."""
    ruta = base.rstrip("/") + "/" + rel
    try:
        return cargar_portal(ruta)
    except Exception as e:
        raise OSError(f"no pude leer {ruta}: {type(e).__name__}") from e


def corte_portal(base=None, hoy=None, raiz=None):
    """Lo que corre la tarea del lunes: mira qué cortes publicó el portal (CHASEP interno o el cierre de mes),
    arma los que falten en data/compras/ y los agrega a index.json (el más nuevo queda primero).
    Si no hay corte nuevo no escribe nada y lo dice en `motivo`. Si un corte no cuadra, no se escribe ninguno."""
    base, hoy, raiz = base or os.environ.get("COMPRAS_PORTAL_BASE") or PORTAL_BASE, hoy or hoy_cdmx(), raiz or ROOT
    try:
        ultimo = leer_portal(base, "latest.json")
    except OSError as e:
        sys.exit(f"ERROR: el corte del portal no respondió ({e}). No se publicó nada.")
    try:
        indice = leer_portal(base, "historial/index.json")
    except OSError:
        indice = []
    fechas = {str(x.get("fecha")): str(x.get("tipo") or "") for x in indice if isinstance(x, dict) and x.get("fecha")}
    fechas[str(ultimo.get("fecha_corte"))] = str(ultimo.get("tipo_corte") or "")
    h = datetime.date.fromisoformat(hoy)
    cortes, cuerpos = [], {}
    for f, t in fechas.items():
        try:
            edad = (h - datetime.date.fromisoformat(f)).days
        except ValueError:
            continue
        if not 0 <= edad <= DIAS_CIERRE:
            continue
        try:
            P = ultimo if f == ultimo.get("fecha_corte") else leer_portal(base, f"historial/{f}.json")
        except OSError as e:
            sys.exit(f"ERROR: {e}. No se publicó nada.")
        cortes.append({"fecha": f, "tipo": str(P.get("tipo_corte") or t), "id": id_corte(P)})
        cuerpos[f] = P
    idx_p = os.path.join(raiz, "data", "compras", "index.json")
    publicados = {p.get("id") for p in (json.load(open(idx_p))["periodos"] if os.path.exists(idx_p) else [])}
    armados = [armar_portal(cuerpos[c["fecha"]], c["id"], c["fecha"]) for c in elegir_cortes(cortes, publicados, hoy)]
    # el semanal de esta semana que ya estaba publicado: la tarea lo usa para completar su tarjeta si no salió
    repetir = [c for c in elegir_cortes(cortes, set(), hoy) if c["tipo"] != "cierre" and c["id"] in publicados]
    ya = [armar_portal(cuerpos[c["fecha"]], c["id"], c["fecha"])[2] for c in repetir]
    for data, label, res in armados:      # solo se escribe si todos cuadraron
        escribir_corte(data, res["id"], data["periodo"], data["periodo_comparativo"], data["generado"], label, raiz)
    r = {"ok": True, "fuente": "portal", "hoy": hoy,
         "ultimo_portal": {"fecha": ultimo.get("fecha_corte"), "tipo": ultimo.get("tipo_corte")},
         "nuevos": [res for _, _, res in armados], "ya_publicados": ya}
    if not armados:
        fu = str(ultimo.get("fecha_corte"))
        r["motivo"] = (f"El corte del portal del {fu} ya está publicado en Compras." if id_corte(ultimo) in publicados
                       else f"Esta semana no hay corte nuevo del portal: el último es del {fu}.")
    return r


def main_corte_portal(base, hoy):
    print(json.dumps(corte_portal(base, hoy), ensure_ascii=False))


def main_reclasificar(ruta, pid, fecha):
    """Re-clasifica un corte existente con la estructura del portal: solo filas SIN CLASIFICAR (y premier
    que no venga de la estructura). Montos intactos."""
    P = cargar_portal(ruta)
    f = os.path.join(ROOT, "data", "compras", pid + ".json")
    texto = open(f).read()
    data = json.loads(texto)
    compacto = "\n" not in texto.strip()   # respeta el formato del archivo original
    # nombres de compañía que ya usa ese corte (fila del propio líder)
    D = P["distribuidores"]
    nombres = {d["id"]: d["co"] for d in data["dist"] if d["st"] != "SIN CLASIFICAR" and d["id"] in D and D[d["id"]].get("c") == d["id"]}
    cambios, sin_pr, sa0 = [], [], (sum(d["a"] for d in data["dist"]), sum(d["b"] for d in data["dist"]))
    for d in data["dist"]:
        if d["st"] == "SIN CLASIFICAR":
            st, co, pr, _bj, ld, est = clasificar_portal(d["id"], P, nombres)
            if (st, co, pr) != (d["st"], d["co"], d["pr"]):
                cambios.append(f"{d['id']} {d['nm']}: {d['st']}/{d['pr']} -> {st}/{pr}")
            d.update(st=st, co=co, pr=pr, ld=ld and not d["bj"])
            if pr == "SIN CLASIFICAR":
                sin_pr.append(f"{d['id']} {d['nm']}")
        d["nv"] = bool(d.get("nv")) and not d["bj"]   # una baja nunca es "nuevo"
    sa1 = (sum(d["a"] for d in data["dist"]), sum(d["b"] for d in data["dist"]))
    assert abs(sa0[0] - sa1[0]) < 0.01 and abs(sa0[1] - sa1[1]) < 0.01
    data["nota"] = (f"Clasificación corregida el {fecha} con la estructura oficial DISTRUBUCIONES CHASEP & MEJAB del portal "
                    f"(antes {len(cambios)} distribuidores dados de alta después del organigrama de marzo 2026 estaban en "
                    f"\"SIN CLASIFICAR\" y contaban como CHASEP). Montos sin cambio.")
    data.setdefault("fuente", "corte semestral compras (Excel TerritoryPurchases)")
    if compacto:
        json.dump(data, open(f, "w"), ensure_ascii=False, separators=(",", ":"))
    else:
        json.dump(data, open(f, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"ok": True, "reclasificados": len(cambios), "sin_premier": sin_pr,
                      "por_premier": resumen_premier(data["dist"]),
                      "quedan_sin_clasificar": sum(1 for d in data["dist"] if d["st"] == "SIN CLASIFICAR")}, ensure_ascii=False))


def elegir(path):
    if os.path.isdir(path):
        xs = sorted(f for f in os.listdir(path) if f.lower().endswith((".xls", ".xlsx")))
        if not xs:
            sys.exit(f"ERROR: no hay archivos .xls/.xlsx en {path}")
        pref = [f for f in xs if re.search(r"compra|purchase", f, re.I)]
        return os.path.join(path, (pref or xs)[0])
    return path


def periodo_de_excel(path):
    import pandas as pd
    xl = pd.ExcelFile(path)
    hoja = next((h for h in xl.sheet_names if h.strip().upper() == "TODOS"), xl.sheet_names[0])
    df = xl.parse(hoja, header=None, nrows=11)
    texto = " | ".join(str(v) for v in df.values.flatten() if v is not None and str(v) != "nan")
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})\s*-\s*(\d{4})-(\d{2})-(\d{2})", texto)
    if m:
        y1, m1, d1, y2, m2, d2 = map(int, m.groups())
        a = f"{d1} {MESES[m1-1]} – {d2} {MESES[m2-1]} {y2}"
        b = f"{d1} {MESES[m1-1]} – {d2} {MESES[m2-1]} {y2-1}"
        return a, b
    m = re.search(r"HASTA LA FECHA\s*-\s*([A-ZÁÉÍÓÚ]+)\s+(\d{4})", texto.upper())
    if m and m.group(1) in MESES_L:
        k = MESES_L.index(m.group(1)); y = int(m.group(2))
        return f"{MESES[k]} {y} a la fecha", f"{MESES[k]} {y-1} mismo tramo"
    return None, None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fecha = datetime.date.today().isoformat()
    if "--fecha" in sys.argv:
        fecha = sys.argv[sys.argv.index("--fecha") + 1]
        args = [a for a in args if a != fecha]
    if "--estructura" in sys.argv:
        return main_estructura(fecha)
    if "--corte-portal" in sys.argv:
        hoy = None
        if "--hoy" in sys.argv:
            hoy = sys.argv[sys.argv.index("--hoy") + 1]
            args = [a for a in args if a != hoy]
        if len(args) > 1:
            sys.exit(__doc__)
        return main_corte_portal(args[0] if args else None, hoy)
    for modo, fn in (("--portal", main_portal), ("--reclasificar", main_reclasificar)):
        if modo in sys.argv:
            ruta = sys.argv[sys.argv.index(modo) + 1]
            resto = [a for a in args if a != ruta]
            if len(resto) != 1:
                sys.exit(__doc__)
            return fn(ruta, resto[0], fecha)
    if len(args) >= 3 and args[1].lower().endswith(".xlsx") and len(args) == 3:
        path, pid, per, per_cmp = args[0], args[2], None, None   # forma de la tarea: <carpeta> <distrib.xlsx> <id>
    elif len(args) >= 4:
        path, pid, per, per_cmp = args[:4]
    elif len(args) == 2:
        path, pid, per, per_cmp = args[0], args[1], None, None
    else:
        sys.exit(__doc__)
    path = elegir(path)
    if not per:
        per, per_cmp = periodo_de_excel(path)
        per = per or pid
        per_cmp = per_cmp or "mismo periodo año anterior"
    hoja, filas, total = leer(path)
    sa, sb = round(sum(f[2] for f in filas), 2), round(sum(f[3] for f in filas), 2)
    avisos = []
    if total:
        if abs(sa - (total[0] or 0)) > 1 or abs(sb - (total[1] or 0)) > 1:
            sys.exit(f"ERROR: la suma de distribuidores no cuadra con TOTALS: actual {sa} vs {total[0]}, anterior {sb} vs {total[1]}")
    else:
        avisos.append("El Excel no trae fila TOTALS: no se pudo validar la suma.")

    e = estructura.construir()
    dist_e, comps = e["distribuidores"], e["companias"]
    activos_raw, _ = estructura.cargar()
    # Premier de quien no está en la hoja: cadena de patrocinadores del portal (nunca CHASEP por omisión)
    portal_D = {}
    try:
        portal_D = cargar_portal(os.environ.get("COMPRAS_PORTAL_JSON") or PORTAL_URL).get("distribuidores") or {}
    except Exception as ex:   # sin red / sin archivo: se marcan como SIN CLASIFICAR y se avisa
        avisos.append(f"No pude leer la estructura del portal para el premier de los no clasificados: {ex}")

    def premier_sin_hoja(i):
        x = portal_D.get(i) or {}
        return x.get("pr") or premier_por_cadena(i, portal_D) or "SIN CLASIFICAR"

    salida, sin = [], []
    for i, nm, a, b in filas:
        x = dist_e.get(i)
        if x:
            c = x["c"]
            co = (activos_raw.get(c, {}).get("COMPAÑÍA") or comps.get(c, {}).get("nombre") or c).upper()
            st, pr, bj, ld = x["s"] or "SIN CLASIFICAR", x["pr"] or premier_sin_hoja(i), x["est"] != "activo", (c == i and x["est"] == "activo")
        else:
            st, co, pr, bj, ld = "SIN CLASIFICAR", "SIN CLASIFICAR", premier_sin_hoja(i), False, False
            if a > 0:
                sin.append(f"{i} {nm}")
        salida.append({"id": i, "nm": nm, "st": st, "co": co, "pr": pr, "ld": ld, "bj": bj,
                       "a": a, "b": b, "nv": (b == 0 and not bj)})
    salida.sort(key=lambda d: -d["a"])
    nota = "Clasificación por la hoja DISTRUBUCIONES CHASEP & MEJAB al " + fecha + "."
    if sin:
        nota += " Sin clasificar (compraron y no están en la hoja): " + ", ".join(sin[:15]) + "."
    data = {"periodo": per, "periodo_comparativo": per_cmp, "periodo_id": pid, "generado": fecha,
            "fuente": "Excel TerritoryPurchases (reporte de Vanessa)", "nota": nota, "dist": salida}
    out = escribir_corte(data, pid, per, per_cmp, fecha)
    tot_a = sum(d["a"] for d in salida); tot_b = sum(d["b"] for d in salida)
    var = (tot_a / tot_b - 1) * 100 if tot_b else 0
    print(json.dumps({"ok": True, "hoja": hoja, "distribuidores": len(salida), "total_actual": round(tot_a, 2),
                      "total_anterior": round(tot_b, 2), "variacion_pct": round(var, 1), "por_premier": resumen_premier(salida),
                      "sin_clasificar": sin,
                      "avisos": avisos + e["avisos"][:5], "archivo": os.path.relpath(out, ROOT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
