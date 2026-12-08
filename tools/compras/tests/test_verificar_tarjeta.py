"""Pruebas de las reglas con que tools/verificar/tarjeta_tarea.py revisa lo que la tarea manda en su tarjeta
(PDF de captura.py y HTML sin internet). Correr:  python3 -I -m unittest discover -s tools/compras/tests
No abren navegador ni usan red: solo las decisiones."""
import os, sys, unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "..", "verificar"))
import tarjeta_tarea as T  # noqa: E402

BASE = "https://rp13588-eng.github.io/reportes-chasep/"
INDICE = [{"id": "2026-12-14", "archivo": "data/compras/2026-12-14.json"},
          {"id": "2026-11", "archivo": "data/compras/2026-11.json"},
          {"id": "2026-S1", "archivo": "data/compras/2026-S1.json"}]


class LinkDelCorte(unittest.TestCase):
    def test_el_corte_mas_nuevo_usa_el_link_sin_gato(self):
        self.assertEqual(T.link_del_corte(BASE, INDICE, "2026-12-14"), BASE)

    def test_otro_corte_lleva_su_archivo_despues_del_gato(self):
        self.assertEqual(T.link_del_corte(BASE, INDICE, "2026-11"), BASE + "#per=data%2Fcompras%2F2026-11.json")

    def test_la_base_sin_diagonal_final_da_el_mismo_link(self):
        self.assertEqual(T.link_del_corte(BASE.rstrip("/"), INDICE, "2026-11"), BASE + "#per=data%2Fcompras%2F2026-11.json")

    def test_un_corte_que_no_esta_publicado_no_tiene_link(self):
        with self.assertRaises(KeyError):
            T.link_del_corte(BASE, INDICE, "2025-01")


class CortesARevisar(unittest.TestCase):
    def test_con_pocos_cortes_se_revisan_todos(self):
        self.assertEqual(T.cortes_a_revisar(INDICE, 3), (INDICE, []))

    def test_con_muchos_solo_los_mas_nuevos_y_dice_cuales_no(self):
        revisados, omitidos = T.cortes_a_revisar(INDICE, 2)
        self.assertEqual([c["id"] for c in revisados], ["2026-12-14", "2026-11"])
        self.assertEqual([c["id"] for c in omitidos], ["2026-S1"])

    def test_nunca_se_queda_sin_revisar_ninguno(self):
        self.assertEqual(len(T.cortes_a_revisar(INDICE, 0)[0]), 1)


def captura(**cambios):
    """Una captura buena de una página de 1000 × 3200 px (captura.py la toma al doble y recorta la orilla)."""
    base = dict(ultima_linea="OK /tmp/c.png y /tmp/c.pdf · 1960x6300 px", hojas=1, pdf_pt=(705.6, 2268.0),
                png_px=(1960, 6300), alto_css=3200, bytes_pdf=900_000)
    base.update(cambios)
    return T.revisar_captura(**base)


class RevisarCaptura(unittest.TestCase):
    def test_una_captura_buena_no_tiene_problemas(self):
        self.assertEqual(captura(), [])

    def test_si_captura_py_no_termina_en_ok_es_problema(self):
        self.assertTrue(any("OK" in p for p in captura(ultima_linea="Traceback (most recent call last):")))

    def test_debe_salir_en_una_sola_hoja(self):
        self.assertTrue(any("una sola hoja" in p for p in captura(hojas=3)))

    def test_una_imagen_mas_corta_que_la_pagina_esta_cortada(self):
        self.assertTrue(any("cortada" in p for p in captura(png_px=(1960, 3000), pdf_pt=(705.6, 1080.0))))

    def test_el_pdf_debe_tener_la_misma_forma_que_la_imagen(self):
        self.assertTrue(any("forma" in p for p in captura(pdf_pt=(612.0, 792.0))))

    def test_una_imagen_muy_angosta_no_es_la_pagina_a_1000_px(self):
        self.assertTrue(any("ancho" in p for p in captura(png_px=(800, 6300), pdf_pt=(288.0, 2268.0))))

    def test_un_pdf_casi_vacio_es_problema(self):
        self.assertTrue(any("vacío" in p for p in captura(bytes_pdf=4_000)))


CORTE = {"periodo": "ene-dic 2026 (al 14 dic)", "dist": [{"a": 1000.4}, {"a": 2000.3}]}


def html(**cambios):
    visto = dict(badge="ene-dic 2026 (al 14 dic) vs ene-dic 2025 (al 14 dic)", total="$3,001", filas=40, red="",
                 errores=[], foto_fija=True)
    visto.update(cambios)
    return T.revisar_html(visto, CORTE)


class RevisarHtmlSinInternet(unittest.TestCase):
    def test_el_archivo_que_abre_el_corte_mas_nuevo_con_su_total_esta_bien(self):
        self.assertEqual(html(), [])

    def test_otro_periodo_en_pantalla_es_problema(self):
        self.assertTrue(any("periodo" in p for p in html(badge="Sin datos")))

    def test_un_total_distinto_al_del_corte_es_problema(self):
        self.assertTrue(any("total" in p for p in html(total="$2,900")))

    def test_un_peso_de_diferencia_por_redondeo_no_es_problema(self):
        self.assertEqual(html(total="$3,000"), [])

    def test_sin_total_en_pantalla_es_problema(self):
        self.assertTrue(any("total" in p for p in html(total="")))

    def test_el_ranking_vacio_es_problema(self):
        self.assertTrue(any("ranking" in p for p in html(filas=0)))

    def test_debe_abrir_en_la_vista_general(self):
        self.assertTrue(any("vista general" in p for p in html(red="MEJAB")))

    def test_los_errores_de_la_pagina_son_problema(self):
        self.assertTrue(any("errores" in p for p in html(errores=["TypeError: x is undefined"])))

    def test_sin_la_foto_fija_para_el_iphone_es_problema(self):
        self.assertTrue(any("foto fija" in p for p in html(foto_fija=False)))


class NavegadorDelHtmlSinInternet(unittest.TestCase):
    def test_si_ya_se_eligio_navegador_se_respeta(self):
        entorno, cual = T.entorno_autocontenido({"CHROME": "/opt/otro/chrome"}, hay=lambda r: True)
        self.assertEqual(entorno["CHROME"], "/opt/otro/chrome")
        self.assertIn("variable CHROME", cual)

    def test_en_la_mac_usa_el_chrome_instalado(self):
        entorno, cual = T.entorno_autocontenido({"PATH": "/usr/bin"}, hay=lambda r: r == T.CHROME_MAC)
        self.assertEqual(entorno["CHROME"], T.CHROME_MAC)
        self.assertIn("instalado", cual)

    def test_sin_chrome_instalado_no_elige_nada(self):
        entorno, cual = T.entorno_autocontenido({"PATH": "/usr/bin"}, hay=lambda r: False)
        self.assertNotIn("CHROME", entorno)
        self.assertIn("Playwright", cual)


if __name__ == "__main__":
    unittest.main()
