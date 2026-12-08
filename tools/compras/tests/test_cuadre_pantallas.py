"""Cuadre entre lo que enseñan las tres páginas: Compras, Reporte HyCite y CHASEP interno
(tools/verificar/cuadre_pantallas.py). CHASEP sin MEJAB debe dar lo mismo en las tres."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "verificar"))
from cuadre_pantallas import cuadrar, de_compras, de_hycite, de_interno, numero  # noqa: E402


COMPRAS = {'url': 'http://x/', 'mes': '202611', 'a': 234496, 'b': 239791}
HYCITE = {
    '2026': {'año a la fecha': {'CHASEP': [2449283, 2500000]},
             'mes 11': {'CHASEP Global': [322091, 341898], 'CHASEP': [234496, 239791], 'MEJAB': [87595, 102107]},
             'mes 10': {'CHASEP': [289873, 253023]},
             'entre meses 02 a 05': {'CHASEP': [1, 2]}},
    '2025': {'mes 11': {'CHASEP Global': [341898, 300000]}},
}


def estado(total, contra, red=''):
    return {'total': f'${total:,}USD', 'variacion': '▼ -2.2%',
            'contexto': f'Compras con premiums de noviembre 2026 (mes cerrado){red}, contra ${contra:,} de noviembre 2025.'}


INTERNO = {'url': 'http://y/', 'cortes': {
    '2026-12-01': {'compras': {'mes 202611 · CHASEP': estado(1, 2, ' · CHASEP')}},
    '2026-12-07': {'compras': {
        'mes del corte': estado(9, 9),
        'año a la fecha · CHASEP': estado(2486161, 2600000, ' · CHASEP'),
        'mes 202611': estado(322090, 341898),
        'mes 202611 · CHASEP': estado(234496, 239791, ' · CHASEP'),
        'mes 202611 · solo mercancía': estado(5, 6),
        'mes 202610 · CHASEP': estado(289873, 253023, ' · CHASEP'),
    }},
}}


class Numero(unittest.TestCase):
    def test_lee_dolares_con_comas_y_sufijo(self):
        self.assertEqual(numero('$234,496USD'), 234496)

    def test_lee_negativos(self):
        self.assertEqual(numero('-$5,296 de diferencia'), -5296)

    def test_sin_cifra_es_none(self):
        self.assertIsNone(numero('—'))
        self.assertIsNone(numero(None))


class Lecturas(unittest.TestCase):
    def test_compras_trae_el_mes_que_se_leyo_en_pantalla(self):
        self.assertEqual(de_compras(COMPRAS), {'CHASEP': {'202611': (234496, 239791)}})

    def test_compras_sin_cifras_no_trae_nada(self):
        self.assertEqual(de_compras({'mes': '202611'}), {})
        self.assertEqual(de_compras(None), {})

    def test_hycite_usa_solo_los_meses_sueltos_del_anio_mas_reciente(self):
        self.assertEqual(de_hycite(HYCITE), {
            'CHASEP Global': {'202611': (322091, 341898)},
            'CHASEP': {'202611': (234496, 239791), '202610': (289873, 253023)},
            'MEJAB': {'202611': (87595, 102107)}})

    def test_interno_usa_el_corte_mas_reciente_y_dice_cual(self):
        lecturas, corte = de_interno(INTERNO)
        self.assertEqual(corte, '2026-12-07')
        self.assertEqual(lecturas, {
            'CHASEP Global': {'202611': (322090, 341898)},
            'CHASEP': {'202611': (234496, 239791), '202610': (289873, 253023)}})

    def test_interno_ignora_un_estado_sin_cifra(self):
        foto = {'cortes': {'2026-12-07': {'compras': {'mes 202611 · CHASEP': {'total': '—', 'contexto': ''}}}}}
        self.assertEqual(de_interno(foto), ({}, '2026-12-07'))


class Cuadrar(unittest.TestCase):
    def todas(self, **cambios):
        f = {'Compras': de_compras(COMPRAS), 'HyCite': de_hycite(HYCITE), 'CHASEP interno': de_interno(INTERNO)[0]}
        f.update(cambios)
        return f

    def test_las_tres_iguales_es_verde(self):
        lineas, estado_ = cuadrar(self.todas())
        self.assertEqual(estado_, 'VERDE')
        self.assertEqual(lineas[-1], 'PANTALLAS: VERDE')
        self.assertTrue(any('nov 2026' in x and '$234,496' in x for x in lineas))

    def test_un_dolar_contra_hycite_es_redondeo(self):
        # CHASEP Global: 322,090 en CHASEP interno y 322,091 en HyCite
        self.assertEqual(cuadrar(self.todas())[1], 'VERDE')

    def test_hasta_cinco_dolares_contra_hycite_avisa_y_no_bloquea(self):
        h = de_hycite(HYCITE)
        h['CHASEP']['202611'] = (234499, 239791)
        lineas, estado_ = cuadrar(self.todas(HyCite=h))
        self.assertEqual(estado_, 'VERDE CON AVISOS')
        self.assertTrue(any(x.startswith('AVISO') and '$3' in x for x in lineas))

    def test_mas_de_cinco_dolares_contra_hycite_es_rojo(self):
        h = de_hycite(HYCITE)
        h['CHASEP']['202611'] = (234596, 239791)
        lineas, estado_ = cuadrar(self.todas(HyCite=h))
        self.assertEqual(estado_, 'ROJO')
        self.assertTrue(any(x.startswith('DESCUADRE') and 'HyCite' in x for x in lineas))

    def test_compras_y_chasep_interno_leen_el_mismo_portal_dos_dolares_es_rojo(self):
        i = de_interno(INTERNO)[0]
        i['CHASEP']['202611'] = (234498, 239791)
        h = de_hycite(HYCITE)
        del h['CHASEP']['202611']
        self.assertEqual(cuadrar(self.todas(**{'CHASEP interno': i, 'HyCite': h}))[1], 'ROJO')

    def test_el_anio_anterior_tambien_se_compara(self):
        i = de_interno(INTERNO)[0]
        i['CHASEP']['202611'] = (234496, 230000)
        self.assertEqual(cuadrar(self.todas(**{'CHASEP interno': i}))[1], 'ROJO')

    def test_si_falta_una_pagina_avisa_y_no_bloquea(self):
        lineas, estado_ = cuadrar(self.todas(**{'CHASEP interno': None}))
        self.assertEqual(estado_, 'VERDE CON AVISOS')
        self.assertTrue(any(x.startswith('AVISO') and 'CHASEP interno' in x for x in lineas))

    def test_un_mes_que_solo_esta_en_una_pagina_no_se_compara_ni_avisa(self):
        h = {'CHASEP': {'202611': (234496, 239791), '202603': (1, 2)}}
        lineas, estado_ = cuadrar({'Compras': de_compras(COMPRAS), 'HyCite': h})
        self.assertEqual(estado_, 'VERDE')
        self.assertFalse(any('mar 2026' in x for x in lineas))

    def test_si_no_hay_ningun_mes_de_chasep_en_dos_paginas_avisa(self):
        lineas, estado_ = cuadrar({'Compras': de_compras(COMPRAS), 'HyCite': {'CHASEP': {'202603': (1, 2)}}})
        self.assertEqual(estado_, 'VERDE CON AVISOS')
        self.assertTrue(any('ningún mes' in x for x in lineas))

    def test_con_una_sola_pagina_no_hay_cuadre_y_avisa(self):
        lineas, estado_ = cuadrar({'Compras': de_compras(COMPRAS), 'HyCite': None, 'CHASEP interno': None})
        self.assertEqual(estado_, 'VERDE CON AVISOS')


if __name__ == '__main__':
    unittest.main()
