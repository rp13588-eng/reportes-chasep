#!/usr/bin/env python3
"""Foto de las cifras que enseña la página de Reporte HyCite (p/crecimiento-hycite), año por año.

Abre la página como la abre Alejandro y, para cada año, recorre los atajos (CHASEP Global, CHASEP, MEJAB,
México completo) y los periodos (año a la fecha, cada mes, un tramo entre meses). Guarda lo que se lee en pantalla:
tarjetas, tabla por territorio, tabla de México, historia por año y contexto nacional. No calcula nada.

Con `comparar_fotos.py` se ve qué cifra cambió entre la foto de antes y la de después de un cambio.

Uso:  foto_hycite.py <url de la página> <salida.json> [--anios N] [--captura carpeta]
"""
import json
import sys

# Los nombres de los estados no cambian aunque cambie el letrero del botón: así dos fotos se pueden comparar.
ATAJOS = (('cm', 'CHASEP + MEJAB'), ('c', 'CHASEP'), ('m', 'MEJAB'), ('all', 'México completo'))

LEER = r"""
(conTabla) => {
  const txt = e => (e ? (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim() : '');
  const celdas = tr => [...tr.cells].map(txt);
  const clave = tr => txt(tr.querySelector('.badge, .id')) || txt(tr.querySelector('.nm')) || txt(tr.cells[0]);
  const d = {
    corte: txt(document.getElementById('cutline')),
    seleccion: txt(document.getElementById('selcount')),
    aviso: [...document.querySelectorAll('#chips .note')].map(txt).join(' '),
    atajo: txt(document.querySelector('#presets .btn.on')),
    etiquetas: [...document.querySelectorAll('#chips .chip span')].map(txt),
    historia_nota: txt(document.getElementById('hsub')),
    historia_huecos: document.querySelectorAll('#chartH circle[fill="var(--surface)"]').length,
    tarjetas: [...document.querySelectorAll('#kpis .kpi')].map(k => ({ k: txt(k.querySelector('.eyebrow')) || 'tarjeta', c: [...k.children].map(txt) })),
    exactas: [...document.querySelectorAll('#kpis .kpi .v[title]')].map(v => ({ k: txt(v.parentElement.querySelector('.eyebrow')), c: [v.title] })),
    resumen: txt(document.getElementById('miniIn')),
    juntos: document.getElementById('splitPanel').hidden ? [] : [...document.querySelectorAll('#splitTb tr')].map(tr => ({ k: clave(tr), c: celdas(tr) })),
    participacion: [...document.querySelectorAll('#chartP .lg > div')].map(x => ({ k: txt(x.querySelector('span')), c: [...x.children].map(txt) })),
    meses: [...document.querySelectorAll('#chartM text')].map(txt),
    acumulado: [...document.querySelectorAll('#chartC .c')].map(x => ({ k: txt(x.querySelector('span')), c: [txt(x.querySelector('div'))] })),
    historia: [...document.querySelectorAll('#chartH text')].map(txt),
    contexto: [...document.querySelectorAll('#ctx > div')].map(x => ({ k: txt(x.querySelector('.eyebrow')), c: [...x.children].map(txt) })),
  };
  if (conTabla) d.mexico = [...document.querySelectorAll('#tb tr')].map(tr => ({ k: tr.dataset.id, c: celdas(tr) }));
  return d;
}
"""


def foto(url, cuantos=None, captura=None):
    from playwright.sync_api import sync_playwright
    errores = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        pag = nav.new_page(viewport={'width': 1280, 'height': 900})
        pag.on('pageerror', lambda e: errores.append(str(e)))
        pag.goto(url, wait_until='load', timeout=60000)
        pag.wait_for_selector('#kpis .kpi', timeout=30000)
        anios = pag.eval_on_selector_all('#years button', 'bs => bs.map(b => b.dataset.y)')
        anios = sorted(anios, reverse=True)[:cuantos] if cuantos else sorted(anios, reverse=True)
        salida = {'url': url, 'cortes': {}}
        if captura:
            pag.screenshot(path=f'{captura}/reporte-hycite.png', full_page=True)
        for anio in anios:
            pag.click(f'#years button[data-y="{anio}"]')
            estados = {}

            def leer(nombre, tabla=False):
                estados[nombre] = pag.evaluate(LEER, tabla)

            modos = pag.eval_on_selector_all('#seg button', 'bs => bs.filter(b => !b.disabled).map(b => b.dataset.mode)')
            for atajo, nombre in ATAJOS:
                pag.click(f'#presets [data-p="{atajo}"]')
                pag.click('#seg button[data-mode="ytd"]')
                leer(f'año a la fecha · {nombre}', tabla=(atajo == 'cm'))
                if 'mes' in modos:
                    pag.click('#seg button[data-mode="mes"]')
                    for m in pag.eval_on_selector_all('#selM option', 'os => os.map(o => o.value)'):
                        pag.select_option('#selM', m)
                        leer(f'mes {int(m) + 1:02d} · {nombre}', tabla=(atajo == 'cm' and m in ('0', '5')))
                if 'rango' in modos and atajo != 'all':
                    pag.click('#seg button[data-mode="rango"]')
                    n = len(pag.eval_on_selector_all('#selS option', 'os => os.map(o => o.value)'))
                    if n >= 4:
                        pag.select_option('#selS', '1')
                        pag.select_option('#selE', str(min(n - 1, 4)))
                        leer(f'entre meses 02 a {min(n - 1, 4) + 1:02d} · {nombre}')
                    pag.click('#seg button[data-mode="ytd"]')
            pag.click('#presets [data-p="cm"]')
            salida['cortes'][anio] = {'etiqueta': anio, 'hycite': estados}
            print(f'OK · año {anio}: {len(estados)} estados leídos')
        nav.close()
    salida['errores_de_pagina'] = errores
    return salida


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    url, destino = argv[1], argv[2]
    cuantos = int(argv[argv.index('--anios') + 1]) if '--anios' in argv else None
    captura = argv[argv.index('--captura') + 1] if '--captura' in argv else None
    salida = foto(url, cuantos, captura)
    with open(destino, 'w', encoding='utf-8') as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)
    if salida['errores_de_pagina']:
        print('FALLA · la página tuvo errores:', '; '.join(salida['errores_de_pagina'][:3]))
        return 1
    print(f'FOTO: {len(salida["cortes"])} años en {destino}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
