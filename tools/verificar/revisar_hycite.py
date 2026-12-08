#!/usr/bin/env python3
"""Revisa la foto de la página del Reporte HyCite (foto_hycite.py) contra tools/hycite/data.json.

Para cada año y cada vista (año a la fecha, cada mes, un tramo; CHASEP Global, CHASEP, MEJAB, México completo):
  - la compra del año y la del año anterior que se ven en pantalla son las del archivo (suma de sus filas, ±$1);
  - la red se llama como en los demás reportes: CHASEP Global = filas 13588 + 29365, CHASEP = 13588, MEJAB = 29365;
    en un año sin fila 29365 la 13588 es CHASEP Global y MEJAB no enseña cifras;
  - no queda ningún nombre viejo ("CHASEP + MEJAB", "Juntos", "Solo CHASEP").

Uso:  revisar_hycite.py <foto.json> <data.json> [--pantalla salida.json]
Salida: una línea por año (OK / FALLA) y `HYCITE: VERDE` o `HYCITE: ROJO`. Código 0 = verde, 1 = rojo.
"""
import json
import re
import sys

CHASEP, MEJAB = '13588', '29365'
ATAJO = {'CHASEP + MEJAB': 'cm', 'CHASEP Global': 'cm', 'CHASEP': 'c', 'MEJAB': 'm', 'México completo': 'all'}
VIEJOS = ('CHASEP + MEJAB', 'Juntos', 'Solo CHASEP', 'Solo MEJAB')
MAX_FALLAS = 12


def esperado(datos, anio, atajo, s, e):
    """(compra del año, compra del año anterior, nombre de la red) según el archivo, o None si esas filas no existen."""
    d = datos['years'][str(anio)]
    filas = {str(t['id']): t for t in d['T']}
    ids = list(filas) if atajo == 'all' else {'cm': [CHASEP, MEJAB], 'c': [CHASEP], 'm': [MEJAB]}[atajo]
    lista = [filas[i] for i in ids if i in filas]
    if not lista:
        return None
    if d.get('annualOnly'):
        b, a = sum(t['y'][1] for t in lista), sum(t['y'][0] for t in lista)
    else:
        b = sum(t['b'][i] for t in lista for i in range(s, e + 1))
        a = sum(t['a'][i] for t in lista for i in range(s, e + 1))
    if atajo == 'all':
        nombre = 'México'
    elif MEJAB not in filas:
        nombre = 'CHASEP Global'          # ese año la 13588 traía a MEJAB dentro
    else:
        nombre = {'cm': 'CHASEP Global', 'c': 'CHASEP', 'm': 'MEJAB'}[atajo]
    return round(b, 2), round(a, 2), nombre


def tramo(periodo, cur):
    if periodo == 'año a la fecha':
        return 0, cur
    m = re.fullmatch(r'mes (\d\d)', periodo)
    if m:
        return int(m.group(1)) - 1, int(m.group(1)) - 1
    m = re.fullmatch(r'entre meses (\d\d) a (\d\d)', periodo)
    if m:
        return int(m.group(1)) - 1, int(m.group(2)) - 1
    return None


def entero(texto):
    d = re.sub(r'[^\d\-−]', '', texto or '')
    return int(d.replace('−', '-')) if re.search(r'\d', d) else None


def exactas(est, anio):
    """(compra del año, compra del año anterior) como se leen en pantalla; None la que no se enseña."""
    b = a = None
    for x in est.get('exactas') or []:
        if x['k'].startswith(f'Compras {anio}'):
            b = entero(x['c'][0])
        elif x['k'].startswith(f'Compras {int(anio) - 1}'):
            a = entero(x['c'][0])
    return b, a


def usd(v):
    return '—' if v is None else f'US${round(v):,}'


def revisar_anio(anio, estados, datos):
    fallas, resumen = [], []
    cur = datos['years'][str(anio)]['cur']
    for nombre, est in estados.items():
        periodo, _, etiqueta = nombre.rpartition(' · ')
        atajo, rango = ATAJO.get(etiqueta), tramo(periodo, cur)
        if not atajo or not rango:
            fallas.append(f'{nombre}: no sé qué vista es')
            continue
        if 'exactas' not in est:
            fallas.append(f'{nombre}: la foto no trae cifras exactas (es de una versión anterior de la página)')
            continue
        texto = json.dumps(est, ensure_ascii=False)
        for v in VIEJOS:
            if v in texto:
                fallas.append(f'{nombre}: en pantalla sigue el nombre viejo "{v}"')
        esp = esperado(datos, anio, atajo, *rango)
        b, a = exactas(est, anio)
        if esp is None:
            if b is not None or est.get('atajo'):
                fallas.append(f'{nombre}: {anio} no tiene esa fila y la página enseña {usd(b)} con el atajo "{est.get("atajo")}"')
            continue
        eb, ea, red = esp
        if b is None or abs(b - eb) > 1:
            fallas.append(f'{nombre}: en pantalla {usd(b)}, el archivo suma {usd(eb)}')
        if a is not None and abs(a - ea) > 1:
            fallas.append(f'{nombre}: año anterior en pantalla {usd(a)}, el archivo suma {usd(ea)}')
        boton = 'México completo' if atajo == 'all' else red
        if est.get('atajo') != boton:
            fallas.append(f'{nombre}: el atajo marcado es "{est.get("atajo")}" y debe ser "{boton}"')
        if not (est.get('resumen') or '').startswith(red):
            fallas.append(f'{nombre}: la red se llama "{(est.get("resumen") or "").split(" · ")[0]}" y debe ser "{red}"')
        if periodo == 'año a la fecha' and atajo != 'all' and f'{red} {usd(eb)}' not in resumen:
            resumen.append(f'{red} {usd(eb)}')
    return fallas, resumen


def revisar(foto, datos):
    lineas, ok = [], True
    for e in foto.get('errores_de_pagina') or []:
        lineas.append(f'FALLA · la página tuvo un error: {e}')
        ok = False
    for anio in sorted(foto.get('cortes', {}), reverse=True):
        estados = foto['cortes'][anio].get('hycite', {})
        if str(anio) not in datos['years']:
            lineas.append(f'FALLA · {anio}: la página enseña un año que el archivo no trae')
            ok = False
            continue
        fallas, resumen = revisar_anio(anio, estados, datos)
        if fallas:
            ok = False
            lineas += [f'FALLA · {anio} · {x}' for x in fallas[:MAX_FALLAS]]
            if len(fallas) > MAX_FALLAS:
                lineas.append(f'FALLA · {anio} · … y {len(fallas) - MAX_FALLAS} más')
        else:
            lineas.append(f'OK · {anio}: {len(estados)} vistas; en pantalla lo mismo que el archivo y las redes bien nombradas'
                          f' · año a la fecha: {", ".join(resumen) or "sin filas de CHASEP"}')
    return lineas, ok


def pantalla(foto):
    """Lo leído en pantalla: {año: {periodo: {red: [compra del año, compra del año anterior]}}}."""
    out = {}
    for anio, c in foto.get('cortes', {}).items():
        for nombre, est in c.get('hycite', {}).items():
            b, a = exactas(est, anio)
            if b is None:
                continue
            periodo = nombre.rpartition(' · ')[0]
            red = (est.get('resumen') or '').split(' · ')[0].strip()
            out.setdefault(str(anio), {}).setdefault(periodo, {})[red] = [b, a]
    return out


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    with open(argv[1], encoding='utf-8') as f:
        foto = json.load(f)
    with open(argv[2], encoding='utf-8') as f:
        datos = json.load(f)
    lineas, ok = revisar(foto, datos)
    print('\n'.join(lineas))
    if '--pantalla' in argv:
        with open(argv[argv.index('--pantalla') + 1], 'w', encoding='utf-8') as f:
            json.dump(pantalla(foto), f, ensure_ascii=False, indent=1)
    print('HYCITE: VERDE' if ok else 'HYCITE: ROJO')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
