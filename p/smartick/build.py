#!/usr/bin/env python3
"""Genera el dashboard Smartick (index.html), el reporte del día (HTML + PDF) y el resumen de WhatsApp.
Uso: python3 build.py [carpeta_salida_pdf]
Lee data.json y template.html de esta misma carpeta.
"""
import json, sys, datetime as dt, html, pathlib

HERE = pathlib.Path(__file__).resolve().parent
D = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
OUT.mkdir(parents=True, exist_ok=True)

# ---------- validación ----------
DONE = {"completa", "prueba", "incompleta"}
VALID = DONE | {"sin_sesion", "sin_reporte", "pendiente"}
vistos = set()
for s in D["sesiones"]:
    assert s["estado"] in VALID, s
    assert s["nina"] in {n["id"] for n in D["ninas"]}, s
    k = (s["fecha"], s["nina"])
    assert k not in vistos, f"duplicado {k}"
    vistos.add(k)
    if s["estado"] in DONE:
        suma = sum(t["total"] for t in s["temas"])
        ok = sum(t["ok"] for t in s["temas"])
        if suma != s["ejercicios"] and "suman" not in (s.get("nota") or ""):
            print(f"AVISO {k}: ejercicios {s['ejercicios']} vs temas {suma}")
        if suma == s["ejercicios"] and abs(round(ok * 100 / suma) - s["efectividad"]) > 1:
            print(f"AVISO {k}: efectividad {s['efectividad']} vs calculada {round(ok*100/suma)}")

# ---------- dashboard ----------
tpl = (HERE / "template.html").read_text(encoding="utf-8")
data_js = json.dumps(D, ensure_ascii=False).replace("</", "<\\/")
(HERE / "index.html").write_text(tpl.replace("/*DATA*/null", data_js), encoding="utf-8")

# ---------- reporte del día ----------
P = lambda s: dt.date.fromisoformat(s)
MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAL = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
fmt = lambda s: f"{DIAL[P(s).weekday()]} {P(s).day}-{MES[P(s).month-1]}"
TIPOS = {"completa": "Completa", "prueba": "Prueba de nivel", "incompleta": "Incompleta",
         "sin_sesion": "Sin sesión", "sin_reporte": "Sin reporte", "pendiente": "Sin reporte aún"}
corte = D["corte"]
lunes = (P(corte) - dt.timedelta(days=P(corte).weekday())).isoformat()
e = html.escape


def kid_stats(n):
    ss = sorted([s for s in D["sesiones"] if s["nina"] == n["id"]], key=lambda s: s["fecha"])
    by = {s["fecha"]: s for s in ss}
    hoy = by.get(corte)
    done = [s for s in ss if s["estado"] in DONE]
    prev = [s for s in done if s["fecha"] < corte]
    # semana L-V
    meta = hechos = 0
    d = max(P(lunes), P(n["inicio"]))
    while d <= P(corte):
        if d.weekday() < 5:
            s = by.get(d.isoformat())
            if not (s and s["estado"] == "pendiente"):
                meta += 1
                hechos += 1 if s and s["estado"] in DONE else 0
        d += dt.timedelta(days=1)
    ej = sum(s["ejercicios"] for s in done)
    ef = round(sum(s["efectividad"] * s["ejercicios"] for s in done) / ej) if ej else None
    agg = {}
    for s in done:
        for t in s["temas"]:
            a = agg.setdefault(t["tema"], [0, 0]); a[0] += t["ok"]; a[1] += t["total"]
    debiles = sorted([(k, v[0], v[1]) for k, v in agg.items() if v[0] / v[1] < 0.5], key=lambda x: (x[1] / x[2], -x[2]))[:3]
    fuertes = sorted([(k, v[0], v[1]) for k, v in agg.items() if v[1] >= 3 and v[0] / v[1] >= 0.7], key=lambda x: -x[1] / x[2])[:2]
    return dict(n=n, hoy=hoy, prev=prev[-1] if prev else None, meta=meta, hechos=hechos, ef=ef, ses=len(done), debiles=debiles, fuertes=fuertes, ss=ss)


K = [kid_stats(n) for n in D["ninas"]]


def card(k):
    n, h = k["n"], k["hoy"]
    if h and h["estado"] in DONE:
        delta = ""
        if k["prev"]:
            dd = h["efectividad"] - k["prev"]["efectividad"]
            delta = f"<span class='{'up' if dd > 0 else 'dn' if dd < 0 else ''}'>{'▲' if dd > 0 else '▼' if dd < 0 else '='} {abs(dd)} pts vs. {fmt(k['prev']['fecha'])}</span>"
        temas = "".join(f"<tr><td>{e(t['tema'])}</td><td class='{'bad' if t['ok']/t['total'] < .5 else ''}'>{t['ok']}/{t['total']}</td></tr>" for t in h["temas"])
        extra = "".join(f"<div class='ach'>🏅 {e(x)}</div>" for x in h.get("logros", [])) + "".join(f"<div class='ach'>📘 Tutorial: {e(x)}</div>" for x in h.get("tutoriales", []))
        body = f"""<div class='big {'bad' if h['efectividad'] < 50 else ''}'>{h['efectividad']}%</div>
        <div class='meta'>{TIPOS[h['estado']]}{' · ' + h['rendimiento'] if h.get('rendimiento') else ''} · {e(h['inicio'])}{('–' + e(h['fin'])) if h.get('fin') else ''} · {h['minutos'] or '–'} min · {h['ejercicios']} ejercicios · velocidad {e(h['velocidad']).lower()}</div>
        <div class='delta'>{delta}</div><table>{temas}</table>{extra}"""
    else:
        est = h["estado"] if h else "sin_reporte"
        body = f"<div class='big bad'>{'⏳' if est == 'pendiente' else '✕'}</div><div class='meta'>{TIPOS[est]} hoy</div>"
    deb = ", ".join(f"{e(t)} ({o}/{tt})" for t, o, tt in k["debiles"]) or "—"
    fue = ", ".join(f"{e(t)} ({o}/{tt})" for t, o, tt in k["fuertes"]) or "—"
    return f"""<div class='card' style='--c:{n['color']}'><h2>{n['nombre']}</h2>{body}
    <div class='row'><div><b>{k['hechos']}/{k['meta']}</b><span>Semana L-V</span></div><div><b>{k['ses']}</b><span>Sesiones totales</span></div><div><b>{k['ef'] if k['ef'] is not None else '–'}%</b><span>Efectividad prom.</span></div></div>
    <p><b>Refuerzo:</b> {deb}</p><p><b>Fuerte en:</b> {fue}</p></div>"""


rep = f"""<!doctype html><html lang='es'><head><meta charset='utf-8'><style>
@page{{size:A4;margin:14mm}}body{{font-family:-apple-system,system-ui,'Segoe UI',sans-serif;color:#1f1640;margin:0}}
.hd{{display:flex;align-items:center;gap:12px;margin-bottom:14px}}.lg{{width:44px;height:44px;border-radius:12px;background:linear-gradient(135deg,#7c3aed,#f43f5e);color:#fff;display:grid;place-items:center;font-size:22px;font-weight:800}}
h1{{font-size:20px;margin:0}}.sub{{color:#6b6488;font-size:12px}}.g{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.card{{border:1px solid #efe6f7;border-top:6px solid var(--c);border-radius:16px;padding:14px;font-size:12px}}h2{{margin:0 0 6px;color:var(--c);font-size:18px}}
.big{{font-size:40px;font-weight:800;color:var(--c);line-height:1}}.big.bad{{color:#e11d48}}.meta{{color:#6b6488;margin:4px 0}}.delta .up{{color:#059669;font-weight:700}}.delta .dn{{color:#e11d48;font-weight:700}}
table{{width:100%;border-collapse:collapse;margin:8px 0}}td{{padding:3px 0;border-bottom:1px dashed #efe6f7}}td:last-child{{text-align:right;font-weight:700}}td.bad{{color:#e11d48}}
.row{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:10px 0}}.row div{{background:#faf7ff;border-radius:10px;padding:6px 8px}}.row b{{display:block;font-size:16px}}.row span{{font-size:10px;color:#6b6488}}
p{{margin:4px 0}}.ach{{background:#fff7e6;border-radius:10px;padding:5px 8px;margin-top:4px}}.ft{{margin-top:14px;color:#6b6488;font-size:10px}}
</style></head><body><div class='hd'><div class='lg'>∑</div><div><h1>Reporte Smartick · {fmt(corte)} {P(corte).year}</h1><div class='sub'>Antonella y Luciana · meta: sesión de lunes a viernes</div></div></div>
<div class='g'>{''.join(card(k) for k in K)}</div>
<div class='ft'>Fuente: correos diarios de Smartick. Dashboard interactivo: https://rp13588-eng.github.io/reportes-chasep/p/smartick/</div></body></html>"""
rep_path = OUT / f"Smartick_{corte}.html"
rep_path.write_text(rep, encoding="utf-8")

pdf_path = OUT / f"Smartick_{corte}.pdf"
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = b.new_page()
        pg.goto(rep_path.as_uri())
        pg.pdf(path=str(pdf_path), format="A4", print_background=True)
        b.close()
except Exception as ex:
    print("PDF ERROR:", ex)

# ---------- resumen WhatsApp ----------
def linea(k):
    n, h = k["n"], k["hoy"]
    sem = f" · semana L-V {k['hechos']}/{k['meta']}" if k["meta"] else ""
    if h and h["estado"] in DONE:
        d = ""
        if k["prev"]:
            dd = h["efectividad"] - k["prev"]["efectividad"]
            d = f" ({'▲' if dd > 0 else '▼' if dd < 0 else '='}{abs(dd)})"
        al = " ⚠️ incompleta" if h["estado"] == "incompleta" else (" 📉" if h["efectividad"] < 50 else "")
        lg = "".join(f" · 🏅 {x}" for x in h.get("logros", []))
        return f"{n['nombre']}: {h['efectividad']}%{d} · {h['ejercicios']} ejercicios · {h['minutos'] or '–'} min{al}{lg}{sem}"
    est = h["estado"] if h else "sin_reporte"
    marca = "⏳" if est == "pendiente" else ("❌" if P(corte).weekday() < 5 else "·")
    ult = f" · última sesión {k['prev']['efectividad']}% ({fmt(k['prev']['fecha'])})" if k["prev"] else ""
    return f"{n['nombre']}: {marca} {TIPOS[est].lower()} hoy{ult}{sem}"

resumen = f"📚 *Smartick · {fmt(corte)}*\n" + "\n".join(linea(k) for k in K)
(OUT / "resumen.txt").write_text(resumen, encoding="utf-8")
print(resumen)
print("OK", pdf_path if pdf_path.exists() else "(sin PDF)")
