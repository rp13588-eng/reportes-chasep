"""PDF 'Compras HyCite México por año' (carta horizontal, 2 páginas) a partir de data.json.

Uso:  python3 pdf.py [--data data.json] [--out <archivo.pdf>]
Por defecto escribe ../../p/crecimiento-hycite/pdf/Compras_HyCite_CHASEP_13588_MEJAB_29365_<cutDate>.pdf
y una copia fija ../../p/crecimiento-hycite/pdf/ultimo.pdf. Imprime JSON con cifras clave y la ruta.
Cifras: COMPRAS en USD (no ventas, no pesos).
"""
import argparse, json, os, shutil, tempfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ap = argparse.ArgumentParser()
ap.add_argument("--data", default=os.path.join(HERE, "data.json"))
ap.add_argument("--out", default=None)
args = ap.parse_args()
ALL = json.load(open(args.data)); D = ALL["years"]; Y = int(ALL["current"]); d = D[str(Y)]

# ---------- fuentes: diseño F (Outfit números/títulos + Plus Jakarta Sans texto) ----------
# Busca las TTF estáticas en ../fonts (tools/fonts) o $CHASEP_FONTS_DIR; si faltan, Poppins; si no, DejaVu.
GF = "/usr/share/fonts/truetype/google-fonts/"; DV = "/usr/share/fonts/truetype/dejavu/"
_FD = [os.environ.get("CHASEP_FONTS_DIR", ""), os.path.join(HERE, "..", "fonts"), os.path.join(HERE, "fonts"),
       os.path.expanduser("~/.local/share/fonts"), os.path.expanduser("~/Library/Fonts"), GF]
def _ff(n):
    for d_ in _FD:
        if d_ and os.path.isfile(os.path.join(d_, n)): return os.path.join(d_, n)
    return None
if _ff("Outfit-Regular.ttf") and _ff("PlusJakartaSans-Regular.ttf"):
    F = {"P": _ff("PlusJakartaSans-Regular.ttf"), "PM": _ff("PlusJakartaSans-Medium.ttf"), "PS": _ff("PlusJakartaSans-SemiBold.ttf"),
         "PB": _ff("PlusJakartaSans-Bold.ttf"), "PI": _ff("PlusJakartaSans-Italic.ttf"),
         "NL": _ff("Outfit-Light.ttf"), "N": _ff("Outfit-Regular.ttf"), "NM": _ff("Outfit-Medium.ttf"), "NS": _ff("Outfit-SemiBold.ttf")}
    FAM = "Outfit"
elif os.path.exists(GF + "Poppins-Regular.ttf"):
    F = {"P": GF + "Poppins-Regular.ttf", "PM": GF + "Poppins-Regular.ttf", "PS": GF + "Poppins-Medium.ttf", "PB": GF + "Poppins-Bold.ttf", "PI": GF + "Poppins-Regular.ttf",
         "NL": GF + "Poppins-Regular.ttf", "N": GF + "Poppins-Regular.ttf", "NM": GF + "Poppins-Medium.ttf", "NS": GF + "Poppins-Bold.ttf"}; FAM = "Poppins"
else:
    F = {"P": DV + "DejaVuSans.ttf", "PM": DV + "DejaVuSans.ttf", "PS": DV + "DejaVuSans-Bold.ttf", "PB": DV + "DejaVuSans-Bold.ttf", "PI": DV + "DejaVuSans-Oblique.ttf",
         "NL": DV + "DejaVuSans.ttf", "N": DV + "DejaVuSans.ttf", "NM": DV + "DejaVuSans-Bold.ttf", "NS": DV + "DejaVuSans-Bold.ttf"}; FAM = "DejaVu Sans"
for n, f in F.items(): pdfmetrics.registerFont(TTFont(n, f))
for f in set(F.values()): font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = FAM

# ---------- paleta F "Mosaico": azul CHASEP, marino, blanco y plateado (sin dorado, ámbar ni verde) ----------
# Texto secundario: #3E4A62 o más oscuro sobre fondos claros. Lo negativo: solo el rojo-naranja BAD y su fondo.
BG = "#E9EDF3"; PANEL = "#FFFFFF"; INK = "#0F1B33"; INK2 = "#3E4A62"; MUTED = INK2; LINE = "#D9DFE8"
BRAND = "#1E5EFF"; BAND = "#0E2350"; HERO = "#8FB2FF"; SILVER = "#C3CBD8"; BAD = "#E2552F"
GOODBG = "#E6EDFF"; BADBG = "#FDEBE5"; SEL = "#EEF3FF"
HIBG = GOODBG; HITX = BRAND          # mejor mes: azul (igual que las variaciones positivas)
PARBG = LINE; PARTX = INK2           # mes parcial: plata, para no confundirlo con el mejor mes
NAVY = BAND; BLUE = BRAND; GOOD = BRAND

MES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESL = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

def M(v, dec=2): return f"{v/1e6:,.{dec}f} M USD"
def Ms(v, dec=2): return f"{v/1e6:,.{dec}f} M"
def P(v): return "—" if v is None else f"{v*100:+.1f}%"
def money(v): return f"US${v:,.0f}"
def sgn(v): return ("+" if v >= 0 else "−") + f"{abs(v)/1e6:,.2f} M"

# ---------- periodo actual ----------
cur = d["cur"]; cutDay = d["cutDay"]; OPEN = cutDay != 1
nclosed = cur if OPEN else cur + 1           # meses cerrados del año en curso
cd = d["cutDate"]; cdd, cmm = int(cd[8:10]), int(cd[5:7])
CUTLBL = f"{cdd}-{MES[cmm-1].lower()}"         # 20-oct
CUTLBL_Y = f"{CUTLBL}-{Y}"
rng = (f"{MES[0]}–{MES[nclosed-1]}" if nclosed > 1 else MES[0]) if nclosed else ""
FULLYEAR = (not OPEN) and cur == 11
nat = d["nat"]
ytd, ytd_prev = nat["y"][1], nat["y"][0]
cs = sum(nat["m26"][:nclosed]); cs_prev = sum(nat["m25"][:nclosed])
g_cl = (cs / cs_prev - 1) if nclosed and cs_prev else None
prev = D.get(str(Y - 1)); fy_prev = prev["nat"]["y"][1] if prev else ytd_prev
prev_months = prev["nat"]["m26"] if prev else nat["m25"]

part_proj = None; avgp = None; pct_months = []
if OPEN:
    key = f"d{cutDay}"; arr = nat.get(key) or []
    for i in range(cur - 1, -1, -1):
        if i < len(arr) and arr[i] and nat["m26"][i]:
            pct_months.append(i)
        if len(pct_months) == 3: break
    if pct_months:
        avgp = sum(arr[i] / nat["m26"][i] for i in pct_months) / len(pct_months)
        part_proj = nat["m26"][cur] / avgp
proj = None
if FULLYEAR:
    proj = ytd
elif g_cl is not None and (part_proj is not None or not OPEN):
    rest = sum(prev_months[cur + 1:]) * (1 + g_cl)
    proj = cs + (part_proj or 0) + rest

# ---------- historia anual ----------
yrs_all = sorted(int(y) for y in D)
F0 = yrs_all[0]
ann = [(F0 - 1, D[str(F0)]["nat"]["y"][0], None, None)]
for y in yrs_all:
    if y == Y: continue
    n = D[str(y)]["nat"]; ann.append((y, n["y"][1], n["y"][0], n["y"][1] / n["y"][0] - 1))
closed_years = [a for a in ann]
best = max(closed_years, key=lambda a: a[1])

monthly = {F0 - 1: D[str(F0)]["nat"]["m25"]}
for y in yrs_all:
    mv = D[str(y)]["nat"]["m26"]
    monthly[y] = mv if y != Y else (mv[: cur + 1] + [None] * (11 - cur))
totals = {F0 - 1: D[str(F0)]["nat"]["y"][0]}
for y in yrs_all: totals[y] = D[str(y)]["nat"]["y"][1]

# ---------- CHASEP Global = fila 13588 (CHASEP) + fila 29365 (MEJAB) ----------
# Mientras el reporte no trae la 29365 aparte, la 13588 ya incluye a MEJAB: esos años la 13588 ES CHASEP Global.
# Por eso la serie comparable por año es "tot" (13588 + 29365 cuando existe) y no la 13588 sola.
def rank(y, tid):
    T = sorted([t for t in D[str(y)]["T"] if t["id"] != "OTROS"], key=lambda t: -t["y"][1])
    for i, t in enumerate(T, 1):
        if t["id"] == tid: return i, len(T)
    return None, len(T)
cm = []
for y in yrs_all:
    by = {t["id"]: t for t in D[str(y)]["T"]}
    tc, tm = by.get("13588"), by.get("29365")
    if not tc: continue
    c_ = tc["y"][1]; m_ = tm["y"][1] if tm else None
    tot = c_ + (m_ or 0); base = tc["y"][0] + (tm["y"][0] if tm else 0)
    if y == Y and nclosed:
        sb = sum(tc["b"][:nclosed]) + (sum(tm["b"][:nclosed]) if tm else 0)
        sa = sum(tc["a"][:nclosed]) + (sum(tm["a"][:nclosed]) if tm else 0)
        g = sb / sa - 1 if sa else None
        gc = sum(tc["b"][:nclosed]) / sum(tc["a"][:nclosed]) - 1 if sum(tc["a"][:nclosed]) else None
        gm = (sum(tm["b"][:nclosed]) / sum(tm["a"][:nclosed]) - 1) if tm and sum(tm["a"][:nclosed]) else None
    else:
        g = tot / base - 1 if base else None; gc = gm = None
    rc, nT = rank(y, "13588"); rm = rank(y, "29365")[0] if tm else None
    cm.append(dict(y=y, c=c_, m=m_, tot=tot, g=g, gc=gc, gm=gm, share=tot / D[str(y)]["nat"]["y"][1], rc=rc, rm=rm, nT=nT))
cm = cm[-8:]
_sin = [r["y"] for r in cm if r["m"] is None]; _con = [r["y"] for r in cm if r["m"] is not None]
if _sin and _con and max(_sin) < min(_con):
    NOTA_RED = f"Hasta {max(_sin)} la fila 13588 incluía a MEJAB (era CHASEP Global). Desde {min(_con)}: CHASEP = fila 13588 · MEJAB = fila 29365."
elif _con and not _sin:
    NOTA_RED = "CHASEP = fila 13588 · MEJAB = fila 29365 · CHASEP Global = las dos filas."
else:
    NOTA_RED = "Donde dice «incluido en 13588», la fila 13588 incluía a MEJAB (era CHASEP Global)."

restat = []
for y in yrs_all[:-1]:
    nx = D[str(y + 1)]
    if not (nx["cutDay"] == 1 and nx["cur"] == 11): continue   # solo contra cierres anuales completos
    a = D[str(y)]["nat"]["y"][1]; b = nx["nat"]["y"][0]
    if abs(b - a) >= 1000: restat.append((y, b - a))

# ---------- salida ----------
OUTDIR = os.path.join(ROOT, "p", "crecimiento-hycite", "pdf")
OUT = args.out or os.path.join(OUTDIR, f"Compras_HyCite_CHASEP_13588_MEJAB_29365_{cd}.pdf")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
TMP = tempfile.mkdtemp()

# gráfica anual
W, H = landscape(letter)
ky = H - 160; PW = 430; PH = ky - 48 - 36   # ky = base de las tarjetas KPI

# ---------- gráfica anual (barras redondeadas: años previos plata, pico navy, año actual azul) ----------
from matplotlib.patches import FancyBboxPatch
fig, ax = plt.subplots(figsize=((PW - 16) / 72, (PH - 46) / 72), dpi=220)
labels = [str(a[0]) for a in ann] + [f"{Y}\nal {CUTLBL}" if not FULLYEAR else str(Y)]
vals = [a[1] / 1e6 for a in ann] + [ytd / 1e6]
n = len(vals); colsb = [SILVER] * (n - 1) + [BRAND]
pk = max(range(n - 1), key=lambda i: vals[i]); colsb[pk] = BAND
top = max(vals + [(proj or 0) / 1e6])
BW = 0.62
ax.set_xlim(-0.6, n - 0.4); ax.set_ylim(0, top * 1.17)
plt.tight_layout(pad=0.4); fig.canvas.draw()
_bb = ax.get_window_extent()
ASP = ((top * 1.17) / _bb.height) / ((n - 0.4 + 0.6) / _bb.width)   # unidades y por unidad x (en pantalla)
def rbar(x, y0, h, **kw):
    r_ = min(0.14, h / ASP / 2) if h > 0 else 0
    p = FancyBboxPatch((x - BW / 2, y0), BW, h, boxstyle=f"round,pad=0,rounding_size={r_}",
                       mutation_aspect=ASP, zorder=3, **kw)
    ax.add_patch(p); return p
for i, v in enumerate(vals):
    rbar(i, 0, v, facecolor=colsb[i], edgecolor="none")
    if i == n - 1 and v > 0:   # base recta (sin redondeo abajo)
        ax.add_patch(plt.Rectangle((i - BW / 2, 0), BW, min(v, 0.14 * ASP), facecolor=colsb[i], edgecolor="none", zorder=3))
    elif v > 0:
        ax.add_patch(plt.Rectangle((i - BW / 2, 0), BW, min(v, 0.14 * ASP), facecolor=colsb[i], edgecolor="none", zorder=3))
if proj and not FULLYEAR and proj > ytd:
    rbar(n - 1, ytd / 1e6, (proj - ytd) / 1e6, facecolor="none", edgecolor=BRAND, hatch="////", linewidth=0.8, linestyle=(0, (2, 1.5)))
    ax.text(n - 1, proj / 1e6 + top * 0.015, f"proy. {proj/1e6:,.1f}", ha="center", fontsize=6.5, color=BRAND)
for k, v in enumerate(vals):
    last = k == n - 1 and not FULLYEAR and proj
    ax.text(k, v - top * 0.028 if last else v + top * 0.015, f"{v:,.1f}", ha="center",
            va="top" if last else "bottom", fontsize=7.5, color="white" if last else (BRAND if k == n - 1 else INK), fontweight="medium")
ax.set_ylim(0, top * 1.17); ax.set_ylabel("Millones de USD", fontsize=7, color=MUTED)
ax.tick_params(labelsize=7.5, colors=MUTED, length=0); ax.grid(axis="y", color="#EEF1F5", lw=0.5, zorder=0)
for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(INK2); ax.spines["bottom"].set_linewidth(0.6); ax.set_xticks(range(n)); ax.set_xticklabels(labels)
CH = os.path.join(TMP, "chart.png"); fig.savefig(CH, transparent=True); plt.close(fig)

c = canvas.Canvas(OUT, pagesize=(W, H))
c.setTitle("Compras HyCite México por año"); c.setAuthor("CHASEP 13588")
logo = ImageReader(os.path.join(HERE, "logo_chasep.png"))
RP = 18   # radio de paneles (≈24 px)

def fit(txt, font, size, maxw, minsize=9):
    while size > minsize and pdfmetrics.stringWidth(txt, font, size) > maxw: size -= 0.5
    return size

def wrap(txt, font, size, maxw):
    out, cur = [], ""
    for w_ in txt.split(" "):
        t_ = (cur + " " + w_).strip()
        if pdfmetrics.stringWidth(t_, font, size) <= maxw or not cur: cur = t_
        else: out.append(cur); cur = w_
    return out + ([cur] if cur else [])

def panel(x, y, w, h, fill=PANEL):
    c.setFillColor(HexColor(fill)); c.roundRect(x, y, w, h, RP, fill=1, stroke=0)

def header(sub):
    c.setFillColor(HexColor(BG)); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.drawImage(logo, 28, H - 66, 42, 44, mask="auto", preserveAspectRatio=True)
    c.setFillColor(HexColor(INK)); c.setFont("NS", 22); c.drawString(80, H - 42, "Compras HyCite México por año")
    c.setFont("P", 9.5); c.setFillColor(HexColor(MUTED)); c.drawString(80, H - 58, sub)
    t1 = "Fuente: HyCite Mexico Purchase Growth by Territory Director"
    t2 = f"{'Corte' if OPEN else 'Cierre'}: {CUTLBL_Y} · compras en USD"
    bw = max(pdfmetrics.stringWidth(t1, "PM", 8), pdfmetrics.stringWidth(t2, "PS", 8.5)) + 28
    c.setFillColor(white); c.roundRect(W - 28 - bw, H - 66, bw, 38, 14, fill=1, stroke=0)
    c.setFillColor(HexColor(MUTED)); c.setFont("PM", 8); c.drawRightString(W - 42, H - 44, t1)
    c.setFillColor(HexColor(INK)); c.setFont("PS", 8.5); c.drawRightString(W - 42, H - 58, t2)

def footer(p):
    c.setFont("P", 7); c.setFillColor(HexColor(MUTED))
    c.drawString(28, 16, "CHASEP 13588 · MEJAB 29365 · Elaborado a partir de los reportes corporativos ReportingServices@hycite.com")
    c.drawRightString(W - 28, 16, f"Página {p} de 2")

def kpi(x, y, w, h, label, value, sub, color=INK, fill="#FFFFFF", sub_color=MUTED, hero=False):
    panel(x, y, w, h, fill)
    c.setFillColor(HexColor("#A9BCE6" if hero else MUTED)); c.setFont("PS", 8); c.drawString(x + 14, y + h - 19, label)
    if hero:
        fs = fit(value, "NL", 38, w - 28, 20); c.setFillColor(HexColor(HERO)); c.setFont("NL", fs); c.drawString(x + 13, y + 27, value)
        c.setFillColor(HexColor("#C8D4EE")); c.setFont("P", 8.5); c.drawString(x + 14, y + 10, sub)
    else:
        fs = fit(value, "NM", 21, w - 28, 12); c.setFillColor(HexColor(color)); c.setFont("NM", fs); c.drawString(x + 14, y + h - 44, value)
        c.setFillColor(HexColor(sub_color)); c.setFont("P", 7.5)
        ls = wrap(sub, "P", 7.5, w - 28)[:2]; yy_ = y + 10 + 9.5 * (len(ls) - 1)
        for t_ in ls: c.drawString(x + 14, yy_, t_); yy_ -= 9.5

def tri(x, y, up, col, s=3.2):
    c.setFillColor(HexColor(col)); p_ = c.beginPath()
    if up: p_.moveTo(x, y); p_.lineTo(x + 2 * s, y); p_.lineTo(x + s, y + 1.7 * s)
    else: p_.moveTo(x, y + 1.7 * s); p_.lineTo(x + 2 * s, y + 1.7 * s); p_.lineTo(x + s, y)
    p_.close(); c.drawPath(p_, fill=1, stroke=0)

def vchip(xr, y, txt, pos, size=7.5):
    """chip de variación alineado a la derecha en xr (texto intacto; flecha dibujada)"""
    tw = pdfmetrics.stringWidth(txt, "NM", size); w_ = tw + 22
    c.setFillColor(HexColor(GOODBG if pos else BADBG)); c.roundRect(xr - w_ + 4, y - 4, w_, 14, 7, fill=1, stroke=0)
    tri(xr - w_ + 10, y - 0.2, pos, BRAND if pos else BAD)
    c.setFillColor(HexColor(BRAND if pos else BAD)); c.setFont("NM", size); c.drawRightString(xr - 3, y, txt)

def thead(x0, x1, y, items, size=7):
    c.setFillColor(HexColor(MUTED)); c.setFont("PB", size)
    for x, t, r in items: (c.drawRightString if r else c.drawString)(x, y, t)
    c.setStrokeColor(HexColor(INK)); c.setLineWidth(0.9); c.line(x0, y - 7, x1, y - 7)

def rline(x0, x1, y):
    c.setStrokeColor(HexColor(LINE)); c.setLineWidth(0.5); c.line(x0, y, x1, y)

# ===== Página 1 =====
header(f"Total nacional de compras a HyCite {F0-1} – {Y} · México · USD")
kw = (W - 56 - 30) / 5; KH = 78; hw = 2 * kw + 10
sub1 = (f"{rng} {Ms(cs)}" if nclosed else "") + (f" · {MES[cur]} parcial {Ms(nat['m26'][cur])}" if OPEN else "")
kpi(28, ky, hw, KH, f"Compras {Y} al {CUTLBL}", M(ytd), sub1.strip(" ·"), fill=BAND, hero=True)
x2 = 28 + hw + 10
if g_cl is not None:
    kpi(x2, ky, kw, KH, f"{rng} {Y} vs {Y-1}", P(g_cl), f"{Ms(cs)} vs {Ms(cs_prev)} USD (meses cerrados)", color=GOOD if g_cl >= 0 else BAD)
else:
    kpi(x2, ky, kw, KH, f"{Y} vs {Y-1}", "—", "Aún no hay meses cerrados")
if FULLYEAR:
    kpi(x2 + (kw + 10), ky, kw, KH, f"Cierre {Y}", M(ytd, 1), f"{P(ytd/ytd_prev-1)} vs {Y-1} ({Ms(ytd_prev,1)})", color=BLUE)
elif proj:
    kpi(x2 + (kw + 10), ky, kw, KH, f"Proyección cierre {Y}", M(proj, 1), f"{P(proj/fy_prev-1)} vs {Y-1} ({Ms(fy_prev,1)}) · estimado", color=BLUE)
else:
    kpi(x2 + (kw + 10), ky, kw, KH, f"Proyección cierre {Y}", "—", "Sin datos suficientes", color=BLUE)
kpi(x2 + 2 * (kw + 10), ky, kw, KH, "Mejor año del periodo", f"{best[0]} · {M(best[1],1)}", f"{Y-1} quedó {P(fy_prev/best[1]-1)} vs el pico", color=INK)

px, py, pw, ph = 28, 36, PW, ky - 48
panel(px, py, pw, ph)
c.setFillColor(HexColor(INK)); c.setFont("PB", 12); c.drawString(px + 16, py + ph - 24, "Compras anuales (millones de USD)")
c.setFont("P", 7.5); c.setFillColor(HexColor(MUTED))
c.drawString(px + 16, py + ph - 37, "Barra oscura = año pico" + ("" if FULLYEAR else f" · {Y} sólido = real al {CUTLBL}, rayado = proyección al cierre"))
c.drawImage(CH, px + 8, py + 8, pw - 16, ph - 50, mask="auto", preserveAspectRatio=True)

tx, tw = px + pw + 12, W - 28 - (px + pw + 12)
panel(tx, py, tw, ph)
c.setFillColor(HexColor(INK)); c.setFont("PB", 12); c.drawString(tx + 16, py + ph - 24, "Detalle por año")
yy = py + ph - 48
thead(tx + 12, tx + tw - 12, yy, [(tx + 16, "AÑO", 0), (tx + 132, "COMPRAS USD", 1), (tx + 196, "CREC.", 1), (tx + tw - 16, "VAR. USD", 1)])
rows = [(str(y), money(v), g, sgn(v - b) if b else "—") for y, v, b, g in ann[-10:]]
if FULLYEAR: rows.append((f"{Y}", money(ytd), ytd / ytd_prev - 1, sgn(ytd - ytd_prev)))
else: rows.append((f"{Y}*", money(ytd), g_cl, sgn(cs - cs_prev) if nclosed else "—"))
yy -= 23
for i, (a, v, gv, dd) in enumerate(rows):
    cur_row = a.startswith(str(Y))
    if cur_row: c.setFillColor(HexColor(SEL)); c.roundRect(tx + 10, yy - 6.5, tw - 20, 19, 7, fill=1, stroke=0)
    c.setFillColor(HexColor(INK)); c.setFont("PB" if cur_row else "PS", 8.5); c.drawString(tx + 16, yy, a)
    c.setFillColor(HexColor(BRAND if cur_row else INK)); c.setFont("NM" if cur_row else "N", 9); c.drawRightString(tx + 132, yy, v)
    if gv is not None: vchip(tx + 200, yy, P(gv), gv >= 0)
    else: c.setFillColor(HexColor(MUTED)); c.setFont("N", 9); c.drawRightString(tx + 196, yy, "—")
    c.setFillColor(HexColor(MUTED)); c.setFont("N", 8); c.drawRightString(tx + tw - 16, yy, dd)
    if not cur_row: rline(tx + 12, tx + tw - 12, yy - 6.5)
    yy -= 19
notes = ["Crecimiento = el que marca el reporte de cierre de cada año", "(contra el año anterior reexpresado por HyCite)."]
if not FULLYEAR:
    notes.append(f"* {Y} al {CUTLBL}." + (f" Crec. y Var. USD comparan {rng} cerrados." if nclosed else ""))
if OPEN:
    rep = ytd / ytd_prev - 1 if ytd_prev else None
    notes += [f"Ojo: el reporte compara {Y} al {CUTLBL} contra {Y-1} con", f"{MESL[cur]} completo; por eso marca {P(rep)} (no comparable)."]
if OPEN and avgp:
    notes += [f"Proyección: {MES[cur]} al día {cutDay} ÷ {avgp*100:.1f}% (avance típico al",
              f"día {cutDay} en {MES[min(pct_months)]}–{MES[max(pct_months)]}) + resto de {Y-1} × (1 {g_cl*100:+.2f}%)." if g_cl is not None else ""]
elif not OPEN and not FULLYEAR and g_cl is not None:
    notes += [f"Proyección: meses cerrados + resto de {Y-1} × (1 {g_cl*100:+.2f}%)."]
c.setFont("P", 6.6); c.setFillColor(HexColor(MUTED))
ny = py + 16 + 9 * (len(notes) - 1)
for t in notes: c.drawString(tx + 16, ny, t); ny -= 9
footer(1); c.showPage()

# ===== Página 2 =====
header("Detalle mensual nacional y CHASEP Global (filas 13588 + 29365)")
px, pw = 28, W - 56
myears = sorted(monthly)[-8:]
ph = 86 + 22 * len(myears); py = H - 84 - ph
panel(px, py, pw, ph)
c.setFillColor(HexColor(INK)); c.setFont("PB", 12); c.drawString(px + 16, py + ph - 24, "Compras nacionales por mes (miles de USD)")
c.setFont("P", 7.5); c.setFillColor(HexColor(MUTED))
c.drawString(px + 16, py + ph - 37, "Azul = mejor mes del año · Rojo = peor mes" + (f" · Plata* = {MES[cur]} {Y} parcial al día {cutDay}" if OPEN else ""))
x0 = px + 16; cw = (pw - 28 - 46 - 70) / 12
yy = py + ph - 58
thead(px + 12, px + pw - 12, yy, [(x0, "AÑO", 0)] + [(x0 + 46 + cw * (i + 1) - 4, m.upper(), 1) for i, m in enumerate(MES)] + [(px + pw - 16, "TOTAL", 1)])
yy -= 22
for k, y in enumerate(myears):
    mv = monthly[y]; closed = [v for v in mv[: (nclosed if y == Y else 12)] if v is not None]
    hi, lo = (max(closed), min(closed)) if len(closed) > 1 else (None, None)
    c.setFillColor(HexColor(INK)); c.setFont("PB", 8.5); c.drawString(x0, yy, str(y))
    for i, v in enumerate(mv):
        xr = x0 + 46 + cw * (i + 1) - 4
        if v is None: c.setFillColor(HexColor(MUTED)); c.setFont("N", 8.5); c.drawRightString(xr, yy, "—"); continue
        partial = (y == Y and OPEN and i == cur)
        if not partial and v == hi: c.setFillColor(HexColor(HIBG)); c.roundRect(xr - cw + 8, yy - 5, cw, 16, 6, fill=1, stroke=0)
        if not partial and v == lo: c.setFillColor(HexColor(BADBG)); c.roundRect(xr - cw + 8, yy - 5, cw, 16, 6, fill=1, stroke=0)
        if partial: c.setFillColor(HexColor(PARBG)); c.roundRect(xr - cw + 8, yy - 5, cw, 16, 6, fill=1, stroke=0)
        col = PARTX if partial else (HITX if (v == hi) else (BAD if v == lo else INK))
        c.setFillColor(HexColor(col)); c.setFont("NM" if (partial or v in (hi, lo)) else "N", 8.5)
        c.drawRightString(xr, yy, f"{v/1e3:,.0f}" + ("*" if partial else ""))
    c.setFillColor(HexColor(BRAND if y == Y else INK)); c.setFont("NM", 9); c.drawRightString(px + pw - 16, yy, f"{totals[y]/1e3:,.0f}")
    if k < len(myears) - 1: rline(px + 12, px + pw - 12, yy - 8)
    yy -= 22
c.setFont("P", 6.6); c.setFillColor(HexColor(MUTED))
c.drawString(px + 16, py + 10, f"{F0-1} tomado del comparativo del reporte de cierre {F0}. Totales = cifra oficial del reporte de cada año (cuadra al dólar con la suma mensual).")

py2 = 36; ph2 = py - 12 - py2
panel(px, py2, pw, ph2)
TIT_RED = "CHASEP Global por año"
c.setFillColor(HexColor(INK)); c.setFont("PB", 12); c.drawString(px + 16, py2 + ph2 - 24, TIT_RED)
nx_ = px + 16 + pdfmetrics.stringWidth(TIT_RED, "PB", 12) + 18
c.setFont("P", fit(NOTA_RED, "P", 7.5, px + pw - 16 - nx_, 6)); c.setFillColor(HexColor(MUTED))
c.drawString(nx_, py2 + ph2 - 24, NOTA_RED)
hx = [px + 16, px + 70, px + 210, px + 330, px + 450, px + 540, px + 640, px + pw - 16]
yy = py2 + ph2 - 46
thead(px + 12, px + pw - 12, yy, [(hx[0], "AÑO", 0), (hx[1], "FILAS", 0), (hx[2], "FILA 13588", 1), (hx[3], "FILA 29365 · MEJAB", 1), (hx[4], "CHASEP GLOBAL", 1), (hx[5], "CREC.", 1), (hx[6], "% NACIONAL", 1), (hx[7], "POSICIÓN NACIONAL", 1)])
yy -= 20
def badge(x, y, txt, col):
    c.setFillColor(HexColor(col)); c.roundRect(x, y - 3, 30, 12, 4, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("NS", 7); c.drawCentredString(x + 15, y, txt)
for i, r in enumerate(cm):
    isY = r["y"] == Y and not FULLYEAR
    if isY: c.setFillColor(HexColor(SEL)); c.roundRect(px + 10, yy - 6, pw - 20, 17, 7, fill=1, stroke=0)
    c.setFillColor(HexColor(INK)); c.setFont("PB" if isY else "PS", 8.5); c.drawString(hx[0], yy, f"{r['y']}" + ("*" if isY else ""))
    badge(hx[1], yy, "13588", BAND)
    if r["m"] is not None: badge(hx[1] + 33, yy, "29365", BRAND)
    c.setFillColor(HexColor(INK)); c.setFont("N", 9); c.drawRightString(hx[2], yy, money(r["c"]))
    if r["m"] is None: c.setFillColor(HexColor(MUTED)); c.setFont("P", 8.5); c.drawRightString(hx[3], yy, "incluido en 13588")
    else: c.drawRightString(hx[3], yy, money(r["m"]))
    c.setFillColor(HexColor(BRAND)); c.setFont("NM", 9); c.drawRightString(hx[4], yy, money(r["tot"]))
    if r["g"] is not None: vchip(hx[5] + 4, yy, P(r["g"]), r["g"] >= 0)
    c.setFillColor(HexColor(INK)); c.setFont("N", 9); c.drawRightString(hx[6], yy, f"{r['share']*100:.1f}%")
    pos = f"{r['rc']}°" + (f" / {r['rm']}°" if r["rm"] else "") + f" de {r['nT']}"
    c.drawRightString(hx[7], yy, pos)
    if not isY and i < len(cm) - 1: rline(px + 12, px + pw - 12, yy - 6)
    yy -= 17
c.setFont("P", 6.6); c.setFillColor(HexColor(MUTED))
last = cm[-1]
if last["y"] == Y and not FULLYEAR and nclosed:
    extra = (f" (CHASEP 13588 {P(last['gc'])} · MEJAB 29365 {P(last['gm'])})" if last["gm"] is not None else f" (fila 13588 {P(last['gc'])})")
    c.drawString(px + 16, py2 + 10, f"* {Y} al {CUTLBL}; crecimiento de CHASEP Global {rng} cerrados vs {Y-1} reexpresado{extra}. Posición = lugar por compras entre directores del reporte (sin 'Otros').")
else:
    c.drawString(px + 16, py2 + 10, "Posición = lugar por compras entre directores del reporte (sin 'Otros').")
if restat:
    txt = " · ".join(f"{y} {'+' if v >= 0 else '−'}{abs(v)/1e3:,.1f} mil" for y, v in restat)
    c.drawString(px + 16, py2 + 20, f"Reexpresiones de HyCite (cierre propio vs base del año siguiente): {txt}. Se respeta el cierre oficial de cada año.")
footer(2); c.save()


if args.out is None: shutil.copyfile(OUT, os.path.join(OUTDIR, "ultimo.pdf"))
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(dict(pdf=OUT, file=os.path.basename(OUT), cutDate=cd, open=OPEN, ytd=round(ytd, 2), closed=rng, g_closed=None if g_cl is None else round(g_cl * 100, 2),
                      proj=None if proj is None else round(proj, 2), chasep_mejab=[(r["y"], round(r["tot"]), None if r["g"] is None else round(r["g"] * 100, 2)) for r in cm]), ensure_ascii=False))
