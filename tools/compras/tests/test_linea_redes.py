"""La línea de las tres redes que la tarea de Compras pone en el indicador y en el pie de la tarjeta:
"CHASEP Global: $… (±x%) · CHASEP: $… (±x%) · MEJAB: $… (±x%)", del mismo corte, contra el año anterior."""
import json, os, sys, unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import build  # noqa: E402

SEMANAL = os.path.join(AQUI, "fixtures", "portal-semanal-2026-12-07.json")
CIERRE = os.path.join(AQUI, "fixtures", "portal-cierre-2026-12-01.json")


def fila(pr, a, b):
    return {"pr": pr, "a": a, "b": b}


class LineaRedes(unittest.TestCase):
    def test_tres_redes_con_dolares_enteros_y_variacion(self):
        redes, linea, aviso = build.linea_redes([fila("CHASEP", 900.2, 1000.4), fila("CHASEP", 2100, 2000),
                                                 fila("MEJAB", 500, 400), fila("MEJAB", 450.6, 500)])
        self.assertEqual(linea, "CHASEP Global: $3,951 (+1.3%) · CHASEP: $3,000 (0.0%) · MEJAB: $951 (+5.6%)")
        self.assertIsNone(aviso)
        self.assertEqual(redes["CHASEP Global"], {"actual": 3950.8, "anterior": 3900.4, "variacion_pct": 1.3})
        self.assertEqual(redes["MEJAB"]["variacion_pct"], 5.6)

    def test_lo_grande_lleva_el_periodo(self):
        filas = [fila("CHASEP", 100, 200), fila("MEJAB", 50, 50)]
        self.assertEqual(build.linea_redes(filas, "al 7 dic")[1],
                         "CHASEP Global al 7 dic: $150 (-40.0%) · CHASEP: $100 (-50.0%) · MEJAB: $50 (0.0%)")
        self.assertEqual(build.linea_redes(filas, "ene-nov")[1],
                         "CHASEP Global ene-nov: $150 (-40.0%) · CHASEP: $100 (-50.0%) · MEJAB: $50 (0.0%)")

    def test_caida_lleva_guion_normal(self):
        _, linea, _ = build.linea_redes([fila("CHASEP", 100, 200), fila("MEJAB", 50, 50)])
        self.assertEqual(linea, "CHASEP Global: $150 (-40.0%) · CHASEP: $100 (-50.0%) · MEJAB: $50 (0.0%)")

    def test_sin_anio_anterior_no_inventa_porcentaje(self):
        _, linea, _ = build.linea_redes([fila("CHASEP", 100, 200), fila("MEJAB", 50, 0)])
        self.assertTrue(linea.endswith("MEJAB: $50 (—)"))

    def test_si_chasep_mas_mejab_no_da_global_no_hay_linea_y_avisa(self):
        redes, linea, aviso = build.linea_redes([fila("CHASEP", 100, 200), fila("MEJAB", 50, 50),
                                                 fila("SIN CLASIFICAR", 30, 0)])
        self.assertIsNone(linea)
        self.assertIn("Las redes no suman CHASEP Global", aviso)
        self.assertIn("$30", aviso)
        self.assertEqual(redes["CHASEP Global"]["actual"], 180)

    def test_sin_clasificar_en_ceros_no_estorba(self):
        _, linea, aviso = build.linea_redes([fila("CHASEP", 100, 200), fila("MEJAB", 50, 50), fila("SIN CLASIFICAR", 0, 0)])
        self.assertIsNotNone(linea)
        self.assertIsNone(aviso)


class EnElCorte(unittest.TestCase):
    def setUp(self):
        self.P = json.load(open(SEMANAL, encoding="utf-8"))
        self.data, _, self.res = build.armar_portal(self.P, "2026-12-07", "2026-12-07")

    def test_el_resumen_del_corte_trae_la_linea(self):
        self.assertRegex(self.res["linea_redes"],
                         r"^CHASEP Global al 7 dic: \$[\d,]+ \([+-]?\d+\.\d%\) · CHASEP: \$[\d,]+ \([+-]?\d+\.\d%\) · MEJAB: \$[\d,]+ \([+-]?\d+\.\d%\)$")

    def test_el_cierre_de_mes_dice_de_que_meses_es(self):
        P = json.load(open(CIERRE, encoding="utf-8"))
        res = build.armar_portal(P, "2026-11", "2026-12-01")[2]
        self.assertRegex(res["linea_redes"], r"^CHASEP Global ene-nov: \$[\d,]+ \([+-]?\d+\.\d%\) · CHASEP: ")
        r = res["redes"]
        for k in ("actual", "anterior"):
            self.assertAlmostEqual(r["CHASEP"][k] + r["MEJAB"][k], r["CHASEP Global"][k], places=1)

    def test_global_es_el_total_del_corte(self):
        g = self.res["redes"]["CHASEP Global"]
        self.assertEqual(g["actual"], self.res["total_actual"])
        self.assertEqual(g["anterior"], self.res["total_anterior"])
        self.assertEqual(g["variacion_pct"], self.res["variacion_pct"])
        self.assertIn(f"CHASEP Global al 7 dic: ${round(self.res['total_actual']):,} ", self.res["linea_redes"])

    def test_chasep_mas_mejab_es_global(self):
        r = self.res["redes"]
        for k in ("actual", "anterior"):
            self.assertAlmostEqual(r["CHASEP"][k] + r["MEJAB"][k], r["CHASEP Global"][k], places=1)

    def test_el_archivo_del_corte_no_cambia_de_formato(self):
        self.assertEqual(sorted(self.data), ["conceptos", "dist", "fuente", "generado", "nota", "periodo",
                                             "periodo_comparativo", "periodo_id"])


if __name__ == "__main__":
    unittest.main()
