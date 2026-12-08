#!/usr/bin/env python3
"""Cuadre entre lo que ENSEÑAN las tres páginas: Compras, Reporte HyCite y CHASEP interno.

  cuadre_pantallas.py [--compras pantalla.json] [--hycite pantalla-hycite.json] [--interno foto.json]

Cada archivo es lo leído en la página ya pintada (no los datos de origen):
  --compras   lo que deja captura.py de la página de Compras: {mes, a, b}
  --hycite    lo que deja revisar_hycite.py --pantalla: {año: {periodo: {red: [año, año anterior]}}}
  --interno   la foto de CHASEP interno (tools/verificar/foto.py del repo hycite-reportes)

Regla: CHASEP (sin MEJAB) debe dar lo mismo, mes cerrado por mes cerrado, en toda página que lo enseñe.
Compras y CHASEP interno leen el mismo portal: hasta $1. Contra HyCite: hasta $1 es redondeo,
hasta $5 avisa con las cifras y no bloquea, más es rojo. Si falta una página, avisa y sigue.
Última línea: PANTALLAS: VERDE | VERDE CON AVISOS | ROJO. Código 1 solo si hay descuadre.
"""
import json
import re
import sys

TOL = 1          # misma fuente (portal), o redondeo a dólares enteros
MAX_LEVE = 5     # contra HyCite: hasta aquí avisa y no bloquea (igual que cuadre.js)
MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
REDES = ['CHASEP', 'CHASEP Global', 'MEJAB']   # la primera es la regla; las otras, si dos páginas las enseñan


def numero(texto):
    """'$234,496USD' → 234496 · '-$5,296 de diferencia' → -5296 · sin cifra → None."""
    m = re.search(r'(-)?\s*(?:US)?\$\s*(-)?([\d,]+(?:\.\d+)?)', texto or '')
    if not m:
        return None
    v = float(m.group(3).replace(',', ''))
    return int(round(-v if (m.group(1) or m.group(2)) else v))


def de_compras(p):
    if not p or p.get('a') is None or p.get('b') is None or not p.get('mes'):
        return {}
    return {'CHASEP': {str(p['mes']): (p['a'], p['b'])}}


def de_hycite(p):
    """Solo los meses sueltos del año más reciente: son los que las otras páginas también enseñan."""
    if not p:
        return {}
    anio = max(p, key=int)
    out = {}
    for periodo, redes in p[anio].items():
        m = re.fullmatch(r'mes (\d\d)', periodo)
        if not m:
            continue
        for red, (a, b) in redes.items():
            if red in REDES and a is not None and b is not None:
                out.setdefault(red, {})[anio + m.group(1)] = (a, b)
    return out


def de_interno(foto):
    """Del corte más reciente: 'mes AAAAMM' es CHASEP Global y 'mes AAAAMM · CHASEP' es CHASEP sin MEJAB."""
    cortes = (foto or {}).get('cortes') or {}
    if not cortes:
        return {}, None
    corte = max(cortes)
    out = {}
    for nombre, est in (cortes[corte].get('compras') or {}).items():
        m = re.fullmatch(r'mes (\d{6})(?: · (.+))?', nombre)
        if not m:
            continue
        red = m.group(2) or 'CHASEP Global'
        if red not in REDES:
            continue
        a = numero(est.get('total'))
        c = re.search(r'contra (\S+)', est.get('contexto') or '')
        b = numero(c.group(1)) if c else None
        if a is not None and b is not None:
            out.setdefault(red, {})[m.group(1)] = (a, b)
    return out, corte


def usd(v):
    return ('-' if v < 0 else '') + '$' + format(abs(v), ',')


def etiqueta(mes):
    return f'{MES[int(mes[4:]) - 1]} {mes[:4]}'


def cuadrar(fuentes):
    """fuentes: {nombre de la página: {red: {AAAAMM: (año, año anterior)}} o None si no se pudo leer}."""
    avisos, descuadres, tabla = [], [], []
    for nombre, lectura in fuentes.items():
        if not lectura:
            avisos.append(f'No pude leer la página de {nombre}: no entra al cuadre.')
    leidas = {n: f for n, f in fuentes.items() if f}
    comparados = 0
    for red in REDES:
        meses = sorted({m for f in leidas.values() for m in f.get(red, {})}, reverse=True)
        for mes in meses:
            quien = [(n, f[red][mes]) for n, f in leidas.items() if mes in f.get(red, {})]
            if len(quien) < 2:
                continue
            if red == 'CHASEP':
                comparados += 1
            peor, estado = 0, 'OK'
            for i, (n1, v1) in enumerate(quien):
                for n2, v2 in quien[i + 1:]:
                    dif = max(abs(v1[0] - v2[0]), abs(v1[1] - v2[1]))
                    peor = max(peor, dif)
                    leve = MAX_LEVE if 'HyCite' in (n1, n2) else TOL
                    cifras = (f'{etiqueta(mes)} · {red}: {n1} {usd(v1[0])} ({usd(v1[1])} el año anterior) '
                              f'y {n2} {usd(v2[0])} ({usd(v2[1])})')
                    if dif > leve:
                        descuadres.append(f'{cifras}. Diferencia {usd(dif)}.')
                        estado = 'DESCUADRE'
                    elif dif > TOL:
                        avisos.append(f'{cifras}. Diferencia {usd(dif)}, menos de {usd(MAX_LEVE)}: no bloquea.')
                        if estado == 'OK':
                            estado = 'AVISO'
            celdas = ' · '.join(f'{n} {usd(v[0])} ({usd(v[1])})' for n, v in quien)
            tabla.append(f'- {etiqueta(mes)} · {red}: {celdas} → {estado}' + (f' (dif. {usd(peor)})' if peor else ''))
    if len(leidas) < 2:
        avisos.append('Con una sola página leída no hay cuadre entre páginas.')
    elif not comparados:
        avisos.append('No hay ningún mes de CHASEP (sin MEJAB) que dos páginas enseñen a la vez: no hubo qué comparar.')
    estado = 'ROJO' if descuadres else 'VERDE CON AVISOS' if avisos else 'VERDE'
    lineas = [f'Páginas leídas: {", ".join(leidas) or "ninguna"}. Cada renglón: compra del mes (mismo mes del año anterior).']
    lineas += tabla
    lineas += ['DESCUADRE · ' + d for d in descuadres]
    lineas += ['AVISO · ' + a for a in avisos]
    lineas.append('PANTALLAS: ' + estado)
    return lineas, estado


def leer(ruta):
    if not ruta:
        return None
    try:
        with open(ruta, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv):
    def arg(n):
        return argv[argv.index('--' + n) + 1] if '--' + n in argv[:-1] else None
    interno, corte = de_interno(leer(arg('interno')))
    fuentes = {'Compras': de_compras(leer(arg('compras'))), 'HyCite': de_hycite(leer(arg('hycite'))),
               'CHASEP interno': interno}
    lineas, estado = cuadrar(fuentes)
    if interno:
        lineas.insert(1, f'CHASEP interno: corte {corte}, leído de {arg("interno")}')
    print('\n'.join(lineas))
    return 1 if estado == 'ROJO' else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
