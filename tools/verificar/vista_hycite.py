#!/usr/bin/env python3
"""Prueba en la página real del Reporte HyCite el link de la vista y las vistas guardadas.

  1. Sin link abre lo de siempre: año en curso, CHASEP Global, año a la fecha, y el link queda limpio.
  2. Con filtros puestos, el texto después del # abre lo mismo en otro navegador (mismas cifras).
  3. "Copiar link" entrega ese mismo link.
  4. Vistas guardadas: guardar, recargar, abrir, renombrar, borrar y deshacer.
  5. Un link con basura no rompe la página: abre lo de siempre.

Uso:  vista_hycite.py <url de la página> [carpeta para capturas]
Salida: líneas OK / FALLA y `VISTA: VERDE` o `VISTA: ROJO`. Código 0 = verde, 1 = rojo.
"""
import sys

LEER = r"""
() => {
  const txt = e => (e ? (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim() : '');
  return {
    hash: location.hash.replace(/^#/, ''),
    resumen: txt(document.getElementById('miniIn')),
    atajo: txt(document.querySelector('#presets .btn.on')),
    anio: txt(document.querySelector('#years button.on')).slice(0, 4),
    exactas: [...document.querySelectorAll('#kpis .kpi .v[title]')].map(v => v.title).join(' | '),
    tarjetas: [...document.querySelectorAll('#kpis .kpi')].map(txt).join(' | '),
    vistas: [...document.querySelectorAll('#fVista option')].map(o => o.textContent).slice(1),
    elegida: document.getElementById('fVista').selectedOptions[0].textContent,
    nota: txt(document.getElementById('notaVistasTxt')),
  };
}
"""


def probar(url, carpeta=None):
    from playwright.sync_api import sync_playwright
    lineas, fallas = [], []

    def ok(t):
        lineas.append('OK · ' + t)

    def falla(t):
        lineas.append('FALLA · ' + t)
        fallas.append(t)

    def revisa(cond, bien, mal):
        ok(bien) if cond else falla(mal)

    with sync_playwright() as p:
        nav = p.chromium.launch()
        errores = []

        def abrir(direccion, contexto=None):
            ctx = contexto or nav.new_context(viewport={'width': 1280, 'height': 900})
            pag = ctx.new_page()
            pag.on('pageerror', lambda e: errores.append(str(e)))
            pag.goto(direccion, wait_until='load', timeout=60000)
            pag.wait_for_selector('#kpis .kpi', timeout=30000)
            return ctx, pag

        # 1. Sin link
        ctx_a, a = abrir(url)
        ini = a.evaluate(LEER)
        revisa(ini['hash'] == '' and ini['atajo'] == 'CHASEP Global' and ini['resumen'].startswith('CHASEP Global'),
               f'sin link abre lo de siempre: {ini["anio"]}, {ini["atajo"]}, link limpio · {ini["exactas"]}',
               f'sin link no abre lo de siempre: hash "{ini["hash"]}", atajo "{ini["atajo"]}", resumen "{ini["resumen"]}"')

        # 2. Filtros → link → otro navegador
        a.click('#years button[data-y="2025"]')
        a.click('#presets [data-p="c"]')
        a.click('#seg button[data-mode="mes"]')
        a.select_option('#selM', '2')
        con = a.evaluate(LEER)
        revisa(bool(con['hash']) and 'anio=2025' in con['hash'] and 'modo=mes' in con['hash'] and 'mes=03' in con['hash'],
               f'con filtros el link lleva la vista: #{con["hash"]}', f'el link no lleva la vista: #{con["hash"]}')
        ctx_b, b = abrir(url + '#' + con['hash'])
        otro = b.evaluate(LEER)
        iguales = all(otro[k] == con[k] for k in ('resumen', 'atajo', 'anio', 'exactas', 'tarjetas', 'hash'))
        revisa(iguales, f'el link abre lo mismo en otro navegador: {otro["anio"]} · {otro["resumen"]} · {otro["exactas"]}',
               f'el link abre otra cosa: aquí "{con["resumen"]} · {con["exactas"]}" y allá "{otro["resumen"]} · {otro["exactas"]}"')
        ctx_b.close()

        # 3. Copiar link
        a.click('#btnLink')
        copiado = a.get_attribute('#btnLink', 'data-link') or ''
        revisa(copiado == url + '#' + con['hash'], f'"Copiar link" entrega esa misma vista: …#{copiado.split("#")[-1]}',
               f'"Copiar link" entregó "{copiado}" y debía ser "{url}#{con["hash"]}"')

        # 4. Vistas guardadas
        a.fill('#vistaNombre', 'Marzo 2025 CHASEP')
        a.click('#btnVistaGuardar')
        g = a.evaluate(LEER)
        revisa(g['vistas'] == ['Marzo 2025 CHASEP'] and 'guardada' in g['nota'], f'guardar: {g["nota"]}', f'guardar falló: {g["vistas"]} · {g["nota"]}')
        a.click('#years button[data-y="2026"]')
        a.click('#presets [data-p="cm"]')
        a.click('#seg button[data-mode="ytd"]')
        a.reload(wait_until='load')
        a.wait_for_selector('#kpis .kpi')
        r = a.evaluate(LEER)
        revisa(r['vistas'] == ['Marzo 2025 CHASEP'] and r['hash'] == '', 'al recargar la vista guardada sigue ahí y la página abre sin filtros',
               f'al recargar: vistas {r["vistas"]}, hash "{r["hash"]}"')
        a.select_option('#fVista', label='Marzo 2025 CHASEP')
        v = a.evaluate(LEER)
        revisa(all(v[k] == con[k] for k in ('resumen', 'atajo', 'anio', 'exactas', 'hash')),
               f'abrir la vista guardada regresa lo mismo: {v["anio"]} · {v["resumen"]}',
               f'la vista guardada abre otra cosa: "{v["anio"]} · {v["resumen"]} · {v["exactas"]}"')
        if carpeta:
            a.locator('section.filters').screenshot(path=f'{carpeta}/hycite-vistas-guardadas.png')
        a.fill('#vistaNombre', 'Marzo del año pasado')
        a.click('#btnVistaRenombrar')
        n = a.evaluate(LEER)
        revisa(n['vistas'] == ['Marzo del año pasado'], f'renombrar: {n["nota"]}', f'renombrar falló: {n["vistas"]} · {n["nota"]}')
        a.click('#btnVistaBorrar')
        d = a.evaluate(LEER)
        revisa(d['vistas'] == [] and 'borrada' in d['nota'], f'borrar: {d["nota"]}', f'borrar falló: {d["vistas"]} · {d["nota"]}')
        a.click('#btnVistaDeshacer')
        u = a.evaluate(LEER)
        revisa(u['vistas'] == ['Marzo del año pasado'], f'deshacer: {u["nota"]}', f'deshacer falló: {u["vistas"]} · {u["nota"]}')
        a.select_option('#fVista', label='Marzo del año pasado')
        a.click('#btnVistaBorrar')
        if carpeta:
            a.set_viewport_size({'width': 390, 'height': 844})
            a.wait_for_timeout(400)
            a.locator('section.filters').screenshot(path=f'{carpeta}/hycite-filtros-celular.png')
        ctx_a.close()

        # 5. Link con basura
        ctx_c, c = abrir(url + '#anio=1999&filas=%3Cscript%3E&modo=zzz&mes=44&otra=1&dir=%E0%A4%A')
        m = c.evaluate(LEER)
        revisa(m['atajo'] == '' and m['anio'] == ini['anio'] and 'Selecciona' in m['tarjetas'],
               'un link con basura no rompe nada: abre el año en curso y pide elegir territorio (las filas no existen)',
               f'un link con basura abrió: año {m["anio"]}, atajo "{m["atajo"]}", {m["tarjetas"][:80]}')
        ctx_c.close()
        nav.close()

    for e in errores:
        falla('la página tuvo un error: ' + e)
    return lineas, not fallas


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    lineas, ok = probar(argv[1], argv[2] if len(argv) > 2 else None)
    print('\n'.join(lineas))
    print('VISTA: VERDE' if ok else 'VISTA: ROJO')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
