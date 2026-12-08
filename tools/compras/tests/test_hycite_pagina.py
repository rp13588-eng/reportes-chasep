"""La página del Reporte HyCite (tools/hycite): se arma con la base común adentro y nombra las redes como los demás."""
import importlib.util
import os
import re
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
HYCITE = os.path.join(RAIZ, 'tools', 'hycite')


def cargar():
    spec = importlib.util.spec_from_file_location('hycite_build', os.path.join(HYCITE, 'build.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build = cargar()
PLANTILLA = open(os.path.join(HYCITE, 'template.html'), encoding='utf-8').read()
CORE = open(os.path.join(RAIZ, 'assets', 'compras', 'core.js'), encoding='utf-8').read()


class Armar(unittest.TestCase):
    def test_pone_la_base_los_datos_y_el_logo_en_su_lugar(self):
        html = build.armar('<img src="__LOGO__"><script>__CORE__</script><script>const ALL=__DATA__;</script>',
                           {'current': 2026}, 'data:image/png;base64,AAAA', 'const base = 1;')
        self.assertEqual(html, '<img src="data:image/png;base64,AAAA"><script>const base = 1;</script>'
                               '<script>const ALL={"current":2026};</script>')

    def test_un_texto_de_los_datos_que_parece_marca_no_se_vuelve_a_reemplazar(self):
        html = build.armar('<script>__CORE__</script><script>const ALL=__DATA__;</script>',
                           {'n': '__CORE__ y __LOGO__'}, 'logo', 'const base = 1;')
        self.assertIn('"n":"__CORE__ y __LOGO__"', html)
        self.assertEqual(html.count('const base = 1;'), 1)

    def test_una_base_que_cerraria_el_script_no_se_mete(self):
        with self.assertRaises(ValueError):
            build.armar('<script>__CORE__</script>', {}, 'logo', 'const a = "</script>";')

    def test_la_base_que_se_mete_es_la_del_repo(self):
        self.assertEqual(build.leer_core(), CORE)


class Plantilla(unittest.TestCase):
    def test_la_base_va_antes_del_guion_de_la_pagina(self):
        self.assertEqual(PLANTILLA.count('__CORE__'), 1)
        self.assertEqual(PLANTILLA.count('__DATA__'), 1)
        self.assertLess(PLANTILLA.index('<script>__CORE__</script>'), PLANTILLA.index('__DATA__'))

    def test_la_pagina_armada_no_pide_ningun_guion_de_fuera(self):
        html = build.armar(PLANTILLA, build.load_all(), 'data:image/png;base64,AAAA', CORE)
        self.assertNotRegex(html, r'<script[^>]+src=')
        self.assertNotRegex(html, r'__(CORE|DATA|LOGO)__')
        self.assertIn('ComprasCore', html)

    def test_los_atajos_usan_los_nombres_de_red(self):
        atajos = dict(re.findall(r'data-p="(\w+)">([^<]+)<', PLANTILLA))
        self.assertEqual(atajos['cm'], 'CHASEP Global')
        self.assertEqual(atajos['c'], 'CHASEP')
        self.assertEqual(atajos['m'], 'MEJAB')

    def test_ya_no_hay_nombres_viejos_de_red(self):
        for viejo in ('CHASEP + MEJAB', 'Solo CHASEP', 'Solo MEJAB', 'Juntos'):
            self.assertNotIn(viejo, PLANTILLA, viejo)

    def test_el_nombre_de_la_red_y_el_semaforo_salen_de_la_base(self):
        self.assertIn('Core.redHycite(', PLANTILLA)
        self.assertIn('Core.semaforoPct(', PLANTILLA)
        self.assertIn('Core.variacion(', PLANTILLA)


if __name__ == '__main__':
    unittest.main()
