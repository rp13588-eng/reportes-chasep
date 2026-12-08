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
PORTAL_URL = "https://raw.githubusercontent.com/rp13588-eng/hycite-reportes/main/data/latest.json"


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


def escribir_corte(data, pid, per, per_cmp, fecha, label=None):
    os.makedirs(os.path.join(ROOT, "data", "compras"), exist_ok=True)
    out = os.path.join(ROOT, "data", "compras", pid + ".json")
    json.dump(data, open(out, "w"), ensure_ascii=False, indent=1)
    idx_p = os.path.join(ROOT, "data", "compras", "index.json")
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


def main_portal(ruta, pid, fecha):
    P = cargar_portal(ruta)
    C = P.get("compras") or {}
    Y = C.get("YTD")
    if not Y or not Y.get("filas") or not P.get("distribuidores"):
        sys.exit("ERROR: el JSON no trae compras.YTD.filas o distribuidores. Formato no reconocido.")
    periodo = str(Y.get("periodo") or "")
    if not re.match(r"^\d{6}$", periodo):
        sys.exit(f"ERROR: compras.YTD.periodo no es AAAAMM: {periodo!r}")
    y, m = int(periodo[:4]), int(periodo[4:])
    tramo = MESES[0] if m == 1 else f"{MESES[0]}-{MESES[m-1]}"
    per, per_cmp = f"{tramo} {y}", f"{tramo} {y-1}"
    avisos = []
    if P.get("tipo_corte") != "cierre":
        per += f" (al {P.get('fecha_corte', '')})"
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
    corte = (f"cierre de {MESES_L[m-1].lower()} {y}, extraído el {fc}" if P.get("tipo_corte") == "cierre"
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
    label = f"{T} {y} (vs {T2} {y-1})" + ("" if P.get("tipo_corte") == "cierre" else f" · al {fc}")
    out = escribir_corte(data, pid, per, per_cmp, fecha, label)
    print(json.dumps({"ok": True, "fuente": "portal", "distribuidores": len(salida), "total_actual": ta,
                      "total_anterior": tb, "variacion_pct": round((ta / tb - 1) * 100, 1) if tb else None,
                      "solo_mercancia": [round(sum(d["am"] for d in salida), 2), round(sum(d["bm"] for d in salida), 2)],
                      "por_premier": resumen_premier(salida), "sin_clasificar": sin, "premier_sin_resolver": sin_pr,
                      "avisos": avisos, "archivo": os.path.relpath(out, ROOT)}, ensure_ascii=False))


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
