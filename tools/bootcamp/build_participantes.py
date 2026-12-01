"""Genera p/iteam-bootcamp/participantes.json.
Uso: python3 -I build_participantes.py CHASEP.json BAJAS.json SALIDA.json FECHA [REGISTRO.json|REGISTRO.csv]
CHASEP.json / BAJAS.json = lista de filas (sin encabezado) tal como las regresa Google Sheets get_values
de las pestañas CHASEP (A:H) y BAJAS (A:H) del Sheet "DISTRUBUCIONES CHASEP & MEJAB".
REGISTRO = filas A:I de "Respuestas de formulario 1" del Sheet "I-TEAM Bootcamp · Registro (respuestas)"
(JSON de get_values, con o sin encabezado) o el CSV público de la pestaña "Publico".

Regla de pareja (Alejandro, 1-dic-2026): se mide como PAREJA (36,000 V + 12,000 C, 2 boletos) quien
registró 2 boletos de participante (personas distintas, sin acompañantes, sin folios cancelados ni
duplicados). Con 1 boleto de participante se mide con la meta individual aunque el nombre tenga " & ".
Campos: pareja = se mide como pareja (regla de boletos) · boletos_part = boletos de participante
registrados · pareja_nombre = el nombre trae " & " (solo para prellenar 2 lugares en el formulario).
ACOMPANANTES_CONFIRMADOS = excepciones confirmadas: boletos marcados "Participante" que cuentan como acompañante."""
import csv, json, re, sys, unicodedata
from collections import Counter, defaultdict
chasep = json.load(open(sys.argv[1], encoding='utf-8'))
bajas = {str(r[0]).strip() for r in json.load(open(sys.argv[2], encoding='utf-8')) if r and str(r[0]).strip()}
SUBS = {'FORZA', 'DAMARO', 'HENKEM', 'ARLISSA'}
SMALL = {'de', 'la', 'del', 'y', 'las', 'los'}
def nice(s):
    s = re.sub(r'\s+', ' ', s).strip()
    return ' '.join(w.capitalize() if w.lower() not in SMALL else w.lower() for w in s.split(' '))
def key(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', s).strip()

# Excepciones confirmadas por Alejandro: personas registradas como "Participante" que en realidad son
# ACOMPAÑANTES de ese ID (no cuentan para la pareja). (id, nombre normalizado) -> quién/cuándo lo confirmó.
ACOMPANANTES_CONFIRMADOS = {
    ('92378', 'diego velarde cadena'): 'Alejandro, 1-dic-2026: acompañante de Nicolle Velarde (folio BC-92378-ZO43Z)',
}

# --- boletos de participante registrados por ID ---
reg = None
if len(sys.argv) > 5:
    src = sys.argv[5]
    if src.lower().endswith('.csv'):
        rows = list(csv.reader(open(src, encoding='utf-8-sig')))
    else:
        rows = json.load(open(src, encoding='utf-8'))
    reg, folios = defaultdict(set), set()
    for r in rows:
        r = [str(x).strip() for x in r] + [''] * 9
        rid, det, folio, est = r[1], r[5], r[7], r[8]
        if not rid.isdigit() or 'CANCEL' in est.upper():
            continue
        if folio:
            if folio in folios:  # mismo folio repetido = mismo envío
                continue
            folios.add(folio)
        for t in filter(None, det.split(';')):
            p = t.split('|') + ['', '']
            if p[1].strip().lower().startswith('particip') and key(p[0]) and (rid, key(p[0])) not in ACOMPANANTES_CONFIRMADOS:
                reg[rid].add(key(p[0]))  # misma persona en otro folio = duplicado, cuenta 1
        if not det.strip():
            reg[rid].add('(sin detalle %s)' % folio)
else:
    print('AVISO: sin REGISTRO; nadie se mide como pareja (meta individual)', file=sys.stderr)

res = []
for r in chasep:
    r = [str(x).strip() for x in r] + [''] * 8
    i, nom, comp, sub, prem, niv, spon = r[:7]
    if not i or sub not in SUBS or i in bajas:
        continue
    m = re.search(r'\(([^)]+)\)', nom)  # paréntesis = código a nombre de familiar; lo trabaja quien está entre paréntesis
    bp = len(reg.get(i, ())) if reg is not None else 0
    res.append({'id': i, 'nombre': nice(m.group(1)) if m else nice(nom), 'titular': nice(nom) if m else None,
                'sub': sub, 'nivel': niv, 'tipo': 'DJ' if niv == 'DJ' else 'Distribuidor',
                'sponsor': spon, 'pareja': bp >= 2, 'boletos_part': bp,
                'pareja_nombre': ' & ' in nom, 'anfitrion': i == '13588'})
json.dump({'actualizado': sys.argv[4], 'participantes': res}, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(res), dict(Counter((p['sub'], p['tipo']) for p in res if not p['anfitrion'])))
print('parejas (2 boletos de participante):', [p['id'] for p in res if p['pareja'] and not p['anfitrion']])
print('nombre con & y 1 boleto (meta individual):', [p['id'] for p in res if p['pareja_nombre'] and p['boletos_part'] == 1])
