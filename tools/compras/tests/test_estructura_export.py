"""Pruebas del export de la estructura oficial a data/compras/estructura.json (build.py --estructura).
Correr:  python3 -I -m unittest discover -s tools/compras/tests
No usan red: la estructura de entrada es la que devuelve estructura.construir()."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build  # noqa: E402


def estructura_falsa(activos=True):
    dist = {
        "13588": {"n": "ALEJANDRO & CHANTAL", "s": "FORZA", "pr": "CHASEP", "c": "13588", "cd": "13588", "nv": "PNL",
                  "sp": "", "suc": "BOULEVARES", "est": "activo", "fb": "", "telefono": "55 0000 0000"},
        "29365": {"n": "ABDUL MEJIA", "s": "MEJAB", "pr": "MEJAB", "c": "29365", "cd": "29365", "nv": "PNL",
                  "sp": "13588", "suc": "GUSTAVO BAZ", "est": "activo", "fb": ""},
        "90543": {"n": "AXEL HERNANDEZ", "s": "CYCLICO", "pr": "MEJAB", "c": "29365", "cd": "86449", "nv": "DJ",
                  "sp": "86449", "suc": "", "est": "baja", "fb": "2026-09-30"},
    }
    if not activos:
        dist = {k: v for k, v in dist.items() if v["est"] != "activo"}
    return {"distribuidores": dist,
            "companias": {"13588": {"lider": "13588", "nombre": "ALEJANDRO & CHANTAL", "s": "FORZA", "miembros": ["13588"]}},
            "subterritorios": {"FORZA": {"premier": "CHASEP", "lider": "13588", "lider_nombre": "ALEJANDRO & CHANTAL", "nivel": "PNL"}},
            "fuente": "https://docs.google.com/spreadsheets/d/XXXX", "avisos": ["uno"]}


class ExportEstructura(unittest.TestCase):
    def test_lleva_los_campos_de_la_hoja_y_nada_mas(self):
        j = build.estructura_json(estructura_falsa(), "2026-12-07")
        self.assertEqual(j["generado"], "2026-12-07")
        self.assertEqual(j["fuente"], "https://docs.google.com/spreadsheets/d/XXXX")
        self.assertEqual(j["distribuidores"]["13588"],
                         {"n": "ALEJANDRO & CHANTAL", "s": "FORZA", "pr": "CHASEP", "c": "13588", "nv": "PNL",
                          "suc": "BOULEVARES", "sp": "", "est": "activo", "fb": ""})
        self.assertEqual(j["distribuidores"]["90543"]["fb"], "2026-09-30")
        self.assertEqual((j["activos"], j["bajas"]), (2, 1))
        self.assertEqual(j["subterritorios"]["FORZA"]["premier"], "CHASEP")
        self.assertEqual(j["companias"]["13588"]["nombre"], "ALEJANDRO & CHANTAL")

    def test_escribe_el_archivo_en_data_compras(self):
        with tempfile.TemporaryDirectory() as raiz:
            ruta = build.escribir_estructura(estructura_falsa(), "2026-12-07", raiz)
            self.assertEqual(os.path.relpath(ruta, raiz), os.path.join("data", "compras", "estructura.json"))
            j = json.load(open(ruta, encoding="utf-8"))
            self.assertEqual(sorted(j["distribuidores"]), ["13588", "29365", "90543"])

    def test_hoja_sin_activos_es_error_y_no_pisa_el_archivo_anterior(self):
        with tempfile.TemporaryDirectory() as raiz:
            ruta = build.escribir_estructura(estructura_falsa(), "2026-12-01", raiz)
            antes = open(ruta, encoding="utf-8").read()
            with self.assertRaises(SystemExit) as ctx:
                build.escribir_estructura(estructura_falsa(activos=False), "2026-12-07", raiz)
            self.assertIn("ERROR", str(ctx.exception))
            self.assertEqual(open(ruta, encoding="utf-8").read(), antes)

    def test_hoja_sin_cambios_solo_mueve_la_fecha_de_revision(self):
        """`generado` = último cambio real de la hoja; `revisado` = última vez que se comparó."""
        with tempfile.TemporaryDirectory() as raiz:
            build.escribir_estructura(estructura_falsa(), "2026-12-01", raiz)
            ruta = build.escribir_estructura(estructura_falsa(), "2026-12-07", raiz)
            j = json.load(open(ruta, encoding="utf-8"))
            self.assertEqual((j["generado"], j["revisado"]), ("2026-12-01", "2026-12-07"))

    def test_cambio_en_la_hoja_actualiza_archivo_y_fecha(self):
        with tempfile.TemporaryDirectory() as raiz:
            build.escribir_estructura(estructura_falsa(), "2026-12-01", raiz)
            e = estructura_falsa()
            e["distribuidores"]["29365"]["suc"] = "SANTA FE"
            ruta = build.escribir_estructura(e, "2026-12-07", raiz)
            j = json.load(open(ruta, encoding="utf-8"))
            self.assertEqual((j["generado"], j["revisado"], j["distribuidores"]["29365"]["suc"]),
                             ("2026-12-07", "2026-12-07", "SANTA FE"))


if __name__ == "__main__":
    unittest.main()
