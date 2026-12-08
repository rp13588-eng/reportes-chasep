"""El PDF de HyCite (tools/hycite/pdf.py): nombres de red oficiales y diseño Mosaico F.

La prueba es estática: lee el texto de pdf.py sin correrlo (aquí no hay matplotlib ni reportlab).
"""
import ast
import colorsys
import os
import re
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
FUENTE = open(os.path.join(RAIZ, 'tools', 'hycite', 'pdf.py'), encoding='utf-8').read()
ARBOL = ast.parse(FUENTE)

# Todo lo que el guion escribe como texto (letreros, notas, nombres de archivo); los f-string van por pedazos.
TEXTOS = [n.value for n in ast.walk(ARBOL) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
HEX = sorted({h.upper() for h in re.findall(r'#[0-9A-Fa-f]{6}\b', FUENTE)})

# Mosaico F: azul CHASEP, marino, blanco y plateado. Para lo negativo, solo este rojo-naranja y su fondo.
NEGATIVOS = {'#E2552F', '#FDEBE5'}
TONO_AZUL = (205.0, 235.0)      # grados HSV; el azul CHASEP #1E5EFF cae en 223 y el plateado #C3CBD8 en 217
TEXTO_SECUNDARIO = '#3E4A62'    # el texto secundario no puede ser más claro que este


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tono(h):
    r, g, b = rgb(h)
    return colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)[0] * 360.0


def sin_color(h):
    r, g, b = rgb(h)
    return max(r, g, b) - min(r, g, b) <= 4     # blanco, negro o gris parejo


def luminancia(h):
    def canal(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(h)
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def paleta():
    """Nombre -> color, siguiendo los alias (GOOD = BRAND)."""
    crudo = {}
    for nodo in ARBOL.body:
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1 and isinstance(nodo.targets[0], ast.Name):
            v = nodo.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', v.value):
                crudo[nodo.targets[0].id] = v.value.upper()
            elif isinstance(v, ast.Name) and v.id in crudo:
                crudo[nodo.targets[0].id] = crudo[v.id]
    return crudo


PALETA = paleta()


class NombresDeRed(unittest.TestCase):
    def test_la_suma_de_las_dos_filas_ya_no_se_llama_chasep_mas_mejab_ni_juntos(self):
        for t in TEXTOS:
            self.assertIsNone(re.search(r'CHASEP[^·|\n]{0,14}\+\s*MEJAB', t, re.I), t)
            self.assertIsNone(re.search(r'\bjunt[oa]s\b', t, re.I), t)

    def test_la_suma_de_las_dos_filas_se_llama_chasep_global(self):
        self.assertIn('CHASEP Global por año', TEXTOS)
        self.assertTrue(any('CHASEP GLOBAL' in t for t in TEXTOS), 'falta la columna CHASEP GLOBAL')
        self.assertGreaterEqual(sum('chasep global' in t.lower() for t in TEXTOS), 3)

    def test_las_columnas_van_por_fila_y_no_como_compras_de_una_red(self):
        encabezados = [t for t in TEXTOS if t in ('COMPRAS 13588', 'COMPRAS 29365')]
        self.assertEqual(encabezados, [], 'la fila 13588 no es "compras de CHASEP" antes de separar a MEJAB')

    def test_avisa_que_la_fila_13588_incluia_a_mejab(self):
        self.assertTrue(any('la fila 13588 incluía a MEJAB' in t for t in TEXTOS))

    def test_los_letreros_ya_no_hablan_de_verde(self):
        for t in TEXTOS:
            self.assertIsNone(re.search(r'\b(verde|dorad[oa]|ámbar|ambar|amarill[oa])\b', t, re.I), t)


class MosaicoF(unittest.TestCase):
    def test_trae_el_azul_y_el_marino_de_chasep(self):
        self.assertEqual(PALETA.get('BRAND'), '#1E5EFF')
        self.assertEqual(PALETA.get('BAND'), '#0E2350')

    def test_se_fueron_los_verdes_y_el_gris_claro_del_texto(self):
        for viejo in ('#E3F4EC', '#1E9E6A', '#5B6880'):
            self.assertNotIn(viejo, HEX)

    def test_ningun_color_es_verde_ambar_ni_dorado(self):
        self.assertGreater(len(HEX), 8, 'no se encontraron los colores del guion')
        for h in HEX:
            if h in NEGATIVOS or sin_color(h):
                continue
            self.assertTrue(TONO_AZUL[0] <= tono(h) <= TONO_AZUL[1],
                            '%s (tono %.0f°) no es azul, marino, blanco ni plateado' % (h, tono(h)))

    def test_la_regla_de_tono_si_atrapa_lo_prohibido(self):
        for prohibido in ('#E3F4EC', '#1E9E6A', '#D4AF37', '#F5A623', '#FFC107', '#2ECC71'):
            self.assertFalse(sin_color(prohibido))
            self.assertFalse(TONO_AZUL[0] <= tono(prohibido) <= TONO_AZUL[1], prohibido)

    def test_no_hay_colores_por_nombre_fuera_de_la_paleta(self):
        malos = re.compile(r'green|gold|orange|yellow|amber|lime|olive|khaki', re.I)
        for t in TEXTOS:
            self.assertIsNone(malos.search(t), t)
        self.assertIsNone(re.search(r'\bGREEN\b|\bGOLD\b|\bAMBER\b', FUENTE))

    def test_el_texto_secundario_no_es_mas_claro_que_3E4A62(self):
        tope = luminancia(TEXTO_SECUNDARIO)
        for nombre in ('MUTED', 'INK2', 'INK'):
            self.assertIn(nombre, PALETA)
            self.assertLessEqual(luminancia(PALETA[nombre]), tope + 1e-9,
                                 '%s = %s es más claro que %s' % (nombre, PALETA[nombre], TEXTO_SECUNDARIO))

    def test_el_plateado_no_se_usa_para_escribir(self):
        self.assertIsNone(re.search(r'setFillColor\([^\n;]*\bSILVER\b', FUENTE),
                          'hay texto pintado con el plateado (más claro que %s)' % TEXTO_SECUNDARIO)

    def test_los_tonos_claros_escritos_en_linea_solo_van_sobre_la_banda_marina(self):
        # "#A9BCE6" y "#C8D4EE" son más claros que el tope: solo valen en la tarjeta marina (hero) de kpi().
        kpi = [n for n in ARBOL.body if isinstance(n, ast.FunctionDef) and n.name == 'kpi'][0]
        en_hero = set()
        for n in ast.walk(kpi):
            if isinstance(n, (ast.If, ast.IfExp)) and isinstance(n.test, ast.Name) and n.test.id == 'hero':
                ramas = n.body if isinstance(n.body, list) else [n.body]
                for rama in ramas:
                    en_hero.update(id(c) for c in ast.walk(rama))
        tope = luminancia(TEXTO_SECUNDARIO)
        de_la_paleta = {id(n.value) for n in ARBOL.body if isinstance(n, ast.Assign)}
        no_son_texto = ('#FFFFFF', '#EEF1F5')       # relleno de tarjeta y rejilla de la gráfica
        sueltos = [n for n in ast.walk(ARBOL) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                   and re.fullmatch(r'#[0-9A-Fa-f]{6}', n.value) and id(n) not in de_la_paleta]
        self.assertTrue(sueltos, 'no se encontraron colores escritos en línea')
        for n in sueltos:
            if luminancia(n.value) > tope and n.value.upper() not in no_son_texto:
                self.assertIn(id(n), en_hero, '%s (línea %d) es texto claro fuera de la tarjeta marina' % (n.value, n.lineno))


class LoQueLaTareaUsa(unittest.TestCase):
    def test_no_cambian_los_argumentos_ni_el_nombre_del_archivo(self):
        self.assertIn('"--data"', FUENTE)
        self.assertIn('"--out"', FUENTE)
        self.assertTrue(any(t.startswith('Compras_HyCite_CHASEP_13588_MEJAB_29365_') for t in TEXTOS))
        self.assertIn('ultimo.pdf', TEXTOS)

    def test_no_cambian_las_llaves_del_json_que_imprime(self):
        llaves = None
        for n in ast.walk(ARBOL):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'dict' \
                    and any(k.arg == 'chasep_mejab' for k in n.keywords):
                llaves = [k.arg for k in n.keywords]
        self.assertEqual(llaves, ['pdf', 'file', 'cutDate', 'open', 'ytd', 'closed', 'g_closed', 'proj', 'chasep_mejab'])


if __name__ == '__main__':
    unittest.main()
