"""Resumen de texto del Reporte HyCite (tools/hycite/build.py): nombres de red y la línea de las tres redes
que usan el indicador y el pie de la tarjeta."""
import importlib.util
import os
import unittest

# se carga por ruta y con otro nombre: tools/compras/build.py también se llama "build"
_RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hycite", "build.py")
_spec = importlib.util.spec_from_file_location("build_hycite", _RUTA)
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


def fila(i, a, b):
    """a = año anterior por mes, b = año actual por mes (como en data.json)."""
    return {'id': i, 'n': 'X', 'a': a + [0] * (12 - len(a)), 'b': b + [0] * (12 - len(b)),
            'd10': [None] * 12, 'd20': [None] * 12}


def datos(cur, cut_day, cut_date):
    return {'year': 2026, 'cur': cur, 'cutDay': cut_day, 'cutDate': cut_date,
            'nat': {'d10': [None] * 12, 'd20': [None] * 12},
            'T': [fila('13588', [1000.4, 2000, 3000], [900.2, 2100, 500]),
                  fila('29365', [400, 500, 600], [500, 450.6, 100]),
                  fila('50000', [10, 10, 10], [20, 20, 5])]}


CERRADO = datos(1, 1, '2026-03-01')      # día 1: febrero cerrado (cur = índice del último mes con datos)
ABIERTO = datos(2, 10, '2026-03-10')     # día 10: marzo va parcial; cerrados = ene-feb


class LineaRedes(unittest.TestCase):
    def test_tres_redes_con_dolares_enteros_y_variacion_contra_el_anio_anterior(self):
        r = build.linea_redes(CERRADO)
        # Global: 900.2+2100+500+450.6 = 3950.8 vs 1000.4+2000+400+500 = 3900.4 → +1.3 %
        self.assertEqual(r['linea'], 'CHASEP Global ene-feb: $3,951 (+1.3%) · CHASEP: $3,000 (-0.0%) · MEJAB: $951 (+5.6%)'
                         .replace('(-0.0%)', '(0.0%)'))

    def test_dice_de_que_meses_es(self):
        self.assertEqual(build.linea_redes(CERRADO)['periodo'], 'ene-feb 2026 vs 2025')

    def test_con_el_mes_abierto_solo_cuenta_los_meses_cerrados(self):
        r = build.linea_redes(ABIERTO)
        self.assertEqual(r['periodo'], 'ene-feb 2026 vs 2025')
        self.assertEqual(r['linea'], build.linea_redes(CERRADO)['linea'])

    def test_chasep_mas_mejab_es_global(self):
        r = build.linea_redes(CERRADO)
        self.assertAlmostEqual(r['cifras']['CHASEP'][0] + r['cifras']['MEJAB'][0], r['cifras']['CHASEP Global'][0], places=2)
        self.assertAlmostEqual(r['cifras']['CHASEP'][1] + r['cifras']['MEJAB'][1], r['cifras']['CHASEP Global'][1], places=2)

    def test_si_falta_una_fila_no_hay_linea(self):
        d = datos(1, 1, '2026-03-01')
        d['T'] = [t for t in d['T'] if t['id'] != '29365']
        with self.assertRaises(ValueError):
            build.linea_redes(d)

    def test_sin_ningun_mes_cerrado_no_hay_linea(self):
        with self.assertRaises(ValueError):
            build.linea_redes(datos(0, 10, '2026-01-10'))

    def test_con_solo_enero_cerrado_no_dice_ene_ene(self):
        r = build.linea_redes(datos(0, 1, '2026-02-01'))
        self.assertEqual(r['periodo'], 'ene 2026 vs 2025')
        self.assertTrue(r['linea'].startswith('CHASEP Global ene: $'))

    def test_caida_lleva_guion_normal(self):
        d = datos(1, 1, '2026-03-01')
        d['T'][0]['b'] = [100.0, 100.0] + [0] * 10
        self.assertIn('CHASEP: $200 (-93.3%)', build.linea_redes(d)['linea'])

    def test_con_el_archivo_real_sale_una_linea_con_las_tres_redes(self):
        r = build.linea_redes(build.load())
        self.assertRegex(r['linea'], r'^CHASEP Global ene(-[a-z]{3})?: \$[\d,]+ \([+-]?\d+\.\d%\) · CHASEP: \$[\d,]+ \([+-]?\d+\.\d%\) · MEJAB: \$[\d,]+ \([+-]?\d+\.\d%\)$')


class Resumen(unittest.TestCase):
    def test_nombra_las_redes_como_la_pagina_y_el_pdf(self):
        t = build.texto_resumen(CERRADO)
        self.assertIn('• CHASEP Global: ', t)
        self.assertIn('• CHASEP (fila 13588): ', t)
        self.assertIn('• MEJAB (fila 29365): ', t)
        self.assertIn('• México: ', t)
        self.assertNotIn('CHASEP + MEJAB', t)
        self.assertNotIn('Juntos', t)

    def test_global_va_primero(self):
        t = build.texto_resumen(CERRADO)
        self.assertLess(t.index('• CHASEP Global'), t.index('• CHASEP (fila 13588)'))
        self.assertLess(t.index('• CHASEP (fila 13588)'), t.index('• MEJAB (fila 29365)'))

    def test_trae_la_linea_de_las_tres_redes_con_su_periodo(self):
        t = build.texto_resumen(CERRADO)
        r = build.linea_redes(CERRADO)
        self.assertIn('*Compras ' + r['periodo'] + '*\n' + r['linea'], t)

    def test_con_mes_abierto_los_meses_cerrados_tambien_dicen_global(self):
        t = build.texto_resumen(ABIERTO)
        self.assertIn('*Meses cerrados (ene–feb)*', t)
        self.assertRegex(t, r'Global [+−]?\d')
        self.assertNotIn('Juntos', t)

    def test_los_porcentajes_del_anio_no_cambian(self):
        # mismas cifras que antes: solo cambian los nombres y el orden
        t = build.texto_resumen(CERRADO)
        self.assertIn('• CHASEP Global: +1.3%', t)
        self.assertIn('• MEJAB (fila 29365): +5.6%', t)

    def test_termina_con_el_link_del_dashboard(self):
        lineas = build.texto_resumen(CERRADO).split('\n')
        self.assertEqual(lineas[-2:], ['Dashboard con filtros por año, mes y territorio:', build.PAGE_URL])


if __name__ == '__main__':
    unittest.main()
