"""Lo que enseña la página del Reporte HyCite contra tools/hycite/data.json (tools/verificar/revisar_hycite.py)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "verificar"))
from revisar_hycite import esperado, pantalla, revisar  # noqa: E402


def fila(i, n, a, b):
    return {'id': i, 'n': n, 'a': a + [0] * (12 - len(a)), 'b': b + [0] * (12 - len(b)), 'y': [sum(a), sum(b)]}


DATOS = {'current': 2026, 'years': {
    '2025': {'year': 2025, 'cur': 11, 'cutDay': 1, 'T': [
        fila('13588', 'ALEJANDRO', [100.4] * 12, [200.4] * 12), fila('50000', 'OTRO', [10] * 12, [20] * 12)]},
    '2026': {'year': 2026, 'cur': 1, 'cutDay': 1, 'T': [
        fila('13588', 'ALEJANDRO', [100, 110], [120.6, 130.6]), fila('29365', 'ABDUL', [50, 60], [70, 80]),
        fila('50000', 'OTRO', [10, 10], [20, 20])]},
}}


def estado(compras, anterior, anio, atajo, resumen, extra=''):
    exactas = [] if compras is None else [{'k': f'Compras {anio}', 'c': [f'US${compras:,}']},
                                         {'k': f'Compras {anio - 1}', 'c': [f'US${anterior:,}']}]
    return {'exactas': exactas, 'atajo': atajo, 'resumen': resumen + ' · ' + extra,
            'tarjetas': [] if compras is not None else [{'k': 'tarjeta', 'c': ['Selecciona al menos un territorio']}]}


def foto_buena():
    return {'errores_de_pagina': [], 'cortes': {
        '2026': {'hycite': {
            'año a la fecha · CHASEP + MEJAB': estado(401, 320, 2026, 'CHASEP Global', 'CHASEP Global'),
            'año a la fecha · CHASEP': estado(251, 210, 2026, 'CHASEP', 'CHASEP'),
            'año a la fecha · MEJAB': estado(150, 110, 2026, 'MEJAB', 'MEJAB'),
            'año a la fecha · México completo': estado(441, 340, 2026, 'México completo', 'México'),
            'mes 02 · CHASEP': estado(131, 110, 2026, 'CHASEP', 'CHASEP'),
            'entre meses 01 a 02 · MEJAB': estado(150, 110, 2026, 'MEJAB', 'MEJAB'),
        }},
        '2025': {'hycite': {
            'año a la fecha · CHASEP + MEJAB': estado(2405, 1205, 2025, 'CHASEP Global', 'CHASEP Global'),
            'año a la fecha · CHASEP': estado(2405, 1205, 2025, 'CHASEP Global', 'CHASEP Global'),
            'año a la fecha · MEJAB': estado(None, None, 2025, '', 'Sin selección'),
        }},
    }}


class Esperado(unittest.TestCase):
    def test_chasep_es_la_fila_13588_y_mejab_la_29365(self):
        self.assertEqual(esperado(DATOS, '2026', 'c', 0, 1), (251.2, 210, 'CHASEP'))
        self.assertEqual(esperado(DATOS, '2026', 'm', 1, 1), (80, 60, 'MEJAB'))

    def test_chasep_global_suma_las_dos_filas(self):
        b, a, nombre = esperado(DATOS, '2026', 'cm', 0, 1)
        self.assertEqual((round(b, 1), a, nombre), (401.2, 320, 'CHASEP Global'))

    def test_en_un_anio_sin_fila_de_mejab_la_13588_es_chasep_global(self):
        self.assertEqual(esperado(DATOS, '2025', 'c', 0, 11)[2], 'CHASEP Global')
        self.assertEqual(esperado(DATOS, '2025', 'cm', 0, 11)[2], 'CHASEP Global')

    def test_mejab_no_existe_en_un_anio_sin_su_fila(self):
        self.assertIsNone(esperado(DATOS, '2025', 'm', 0, 11))


class Revisar(unittest.TestCase):
    def test_una_foto_que_coincide_con_los_datos_sale_verde(self):
        lineas, ok = revisar(foto_buena(), DATOS)
        self.assertTrue(ok, lineas)
        self.assertTrue(all(x.startswith('OK · ') for x in lineas), lineas)
        self.assertEqual(len(lineas), 2)   # una línea por año

    def test_una_cifra_distinta_en_pantalla_es_falla_y_dice_cual(self):
        f = foto_buena()
        f['cortes']['2026']['hycite']['mes 02 · CHASEP'] = estado(140, 110, 2026, 'CHASEP', 'CHASEP')
        lineas, ok = revisar(f, DATOS)
        self.assertFalse(ok)
        falla = [x for x in lineas if x.startswith('FALLA')][0]
        self.assertIn('mes 02 · CHASEP', falla)
        self.assertIn('140', falla)
        self.assertIn('131', falla)

    def test_el_nombre_de_la_red_equivocado_es_falla(self):
        f = foto_buena()
        f['cortes']['2025']['hycite']['año a la fecha · CHASEP'] = estado(2405, 1205, 2025, 'CHASEP', 'CHASEP')
        lineas, ok = revisar(f, DATOS)
        self.assertFalse(ok)
        self.assertTrue(any('CHASEP Global' in x and x.startswith('FALLA') for x in lineas), lineas)

    def test_un_nombre_viejo_de_red_en_pantalla_es_falla(self):
        f = foto_buena()
        f['cortes']['2026']['hycite']['año a la fecha · CHASEP + MEJAB']['resumen'] += ' CHASEP + MEJAB'
        lineas, ok = revisar(f, DATOS)
        self.assertFalse(ok)
        self.assertTrue(any('CHASEP + MEJAB' in x for x in lineas))

    def test_mejab_en_un_anio_sin_su_fila_no_debe_ensenar_cifras(self):
        f = foto_buena()
        f['cortes']['2025']['hycite']['año a la fecha · MEJAB'] = estado(5, 5, 2025, 'MEJAB', 'MEJAB')
        self.assertFalse(revisar(f, DATOS)[1])

    def test_un_error_de_la_pagina_es_falla(self):
        f = foto_buena()
        f['errores_de_pagina'] = ['ReferenceError: Core is not defined']
        lineas, ok = revisar(f, DATOS)
        self.assertFalse(ok)
        self.assertTrue(any('Core is not defined' in x for x in lineas))

    def test_una_foto_vieja_sin_cifras_exactas_avisa_y_no_da_verde(self):
        f = copy.deepcopy(foto_buena())
        for e in f['cortes']['2026']['hycite'].values():
            e.pop('exactas')
        lineas, ok = revisar(f, DATOS)
        self.assertFalse(ok)


class Pantalla(unittest.TestCase):
    def test_junta_lo_leido_por_anio_periodo_y_red(self):
        p = pantalla(foto_buena())
        self.assertEqual(p['2026']['año a la fecha']['CHASEP'], [251, 210])
        self.assertEqual(p['2026']['mes 02']['CHASEP'], [131, 110])
        self.assertEqual(p['2026']['año a la fecha']['CHASEP Global'], [401, 320])
        self.assertNotIn('MEJAB', p['2025']['año a la fecha'])


if __name__ == '__main__':
    unittest.main()
