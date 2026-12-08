"""Pruebas del corte de Compras armado desde el corte del portal (build.py --portal y --corte-portal).
Correr:  python3 -I -m unittest discover -s tools/compras/tests
No usan red: el "portal" es una carpeta temporal con los dos cortes reales de fixtures/."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import build  # noqa: E402

FIX = os.path.join(AQUI, "fixtures")
SEMANAL = os.path.join(FIX, "portal-semanal-2026-12-07.json")
CIERRE = os.path.join(FIX, "portal-cierre-2026-12-01.json")
PUBLICADO = os.path.join(build.ROOT, "data", "compras", "2026-11.json")


def leer(ruta):
    return json.load(open(ruta, encoding="utf-8"))


def portal_falso(carpeta, cortes, latest=None, con_indice=True):
    """Arma <carpeta>/latest.json y <carpeta>/historial/ como los publica hycite-reportes."""
    os.makedirs(os.path.join(carpeta, "historial"), exist_ok=True)
    indice = []
    for ruta in cortes:
        j = leer(ruta)
        shutil.copy(ruta, os.path.join(carpeta, "historial", j["fecha_corte"] + ".json"))
        indice.append({"fecha": j["fecha_corte"], "tipo": j["tipo_corte"]})
    indice.sort(key=lambda x: x["fecha"], reverse=True)
    if con_indice:
        json.dump(indice, open(os.path.join(carpeta, "historial", "index.json"), "w"))
    shutil.copy(latest or cortes[0], os.path.join(carpeta, "latest.json"))
    return carpeta


def repo_falso(raiz, publicados=("2026-11",)):
    os.makedirs(os.path.join(raiz, "data", "compras"), exist_ok=True)
    idx = {"periodos": [{"id": i, "label": i, "archivo": f"data/compras/{i}.json", "generado": "2026-12-01",
                         "tipo": "compras"} for i in publicados]}
    json.dump(idx, open(os.path.join(raiz, "data", "compras", "index.json"), "w"))
    return raiz


def ids_del_indice(raiz):
    return [p["id"] for p in leer(os.path.join(raiz, "data", "compras", "index.json"))["periodos"]]


class IdYPeriodo(unittest.TestCase):
    def test_el_semanal_toma_la_fecha_del_corte_como_id(self):
        self.assertEqual(build.id_corte(leer(SEMANAL)), "2026-12-07")

    def test_el_cierre_toma_el_mes_que_cierra_como_id(self):
        self.assertEqual(build.id_corte(leer(CIERRE)), "2026-11")

    def test_corte_sin_fecha_ni_periodo_es_error(self):
        P = leer(SEMANAL)
        P["fecha_corte"] = ""
        with self.assertRaises(SystemExit) as ctx:
            build.id_corte(P)
        self.assertIn("ERROR", str(ctx.exception))


class CorteSemanal(unittest.TestCase):
    def test_arma_el_anio_a_la_fecha_con_los_totales_del_portal(self):
        P = leer(SEMANAL)
        data, label, res = build.armar_portal(P, "2026-12-07", "2026-12-07")
        t = P["compras"]["YTD"]["totales"]
        self.assertAlmostEqual(res["total_actual"], t["M"] + t["P"], places=2)
        self.assertAlmostEqual(res["total_anterior"], t["pM"] + t["pP"], places=2)
        self.assertAlmostEqual(sum(d["a"] for d in data["dist"]), t["M"] + t["P"], places=1)
        self.assertAlmostEqual(sum(d["am"] for d in data["dist"]), t["M"], places=1)
        self.assertEqual(res["variacion_pct"], round(((t["M"] + t["P"]) / (t["pM"] + t["pP"]) - 1) * 100, 1))

    def test_el_periodo_dice_hasta_que_dia_llega_en_los_dos_anios(self):
        data, label, res = build.armar_portal(leer(SEMANAL), "2026-12-07", "2026-12-07")
        self.assertEqual(data["periodo"], "ene-dic 2026 (al 7 dic)")
        self.assertEqual(data["periodo_comparativo"], "ene-dic 2025 (al 7 dic)")
        self.assertEqual(label, "Ene - Dic 2026 (vs Ene-Dic 2025) · al 7 dic")
        self.assertEqual(data["periodo_id"], "2026-12-07")
        self.assertEqual(data["generado"], "2026-12-07")
        self.assertIn("corte semanal al 2026-12-07", data["fuente"])

    def test_mismo_formato_que_los_cortes_publicados(self):
        data, _, _ = build.armar_portal(leer(SEMANAL), "2026-12-07", "2026-12-07")
        pub = leer(PUBLICADO)
        self.assertEqual(sorted(data), sorted(pub))
        self.assertEqual(sorted(data["dist"][0]), sorted(pub["dist"][0]))
        self.assertEqual(data["conceptos"], pub["conceptos"])

    def test_enero_no_lleva_rango_de_meses(self):
        P = leer(SEMANAL)
        P["fecha_corte"] = "2027-01-04"
        data, label, _ = build.armar_portal(P, "2027-01-04", "2027-01-04")
        self.assertEqual(data["periodo"], "ene 2027 (al 4 ene)")
        self.assertEqual(data["periodo_comparativo"], "ene 2026 (al 4 ene)")

    def test_filas_que_no_cuadran_con_el_total_del_portal_es_error(self):
        P = leer(SEMANAL)
        P["compras"]["YTD"]["filas"][0][1] += 500
        with self.assertRaises(SystemExit) as ctx:
            build.armar_portal(P, "2026-12-07", "2026-12-07")
        self.assertIn("no cuadra", str(ctx.exception))


class Cierre(unittest.TestCase):
    def test_el_cierre_de_noviembre_da_el_corte_ya_publicado(self):
        data, label, _ = build.armar_portal(leer(CIERRE), "2026-11", "2026-12-01")
        pub = leer(PUBLICADO)
        self.assertEqual(data["dist"], pub["dist"])
        self.assertEqual((data["periodo"], data["periodo_comparativo"]), (pub["periodo"], pub["periodo_comparativo"]))
        self.assertEqual(label, "Ene - Nov 2026 (vs Ene-Nov 2025)")


class ElegirCortes(unittest.TestCase):
    HOY = "2026-12-14"

    def elegir(self, cortes, publicados=()):
        return [c["id"] for c in build.elegir_cortes(cortes, set(publicados), self.HOY)]

    def test_el_semanal_de_hoy_se_publica(self):
        self.assertEqual(self.elegir([{"fecha": "2026-12-14", "tipo": "semanal", "id": "2026-12-14"}]), ["2026-12-14"])

    def test_lo_ya_publicado_no_se_repite(self):
        self.assertEqual(self.elegir([{"fecha": "2026-12-14", "tipo": "semanal", "id": "2026-12-14"}], ["2026-12-14"]), [])

    def test_el_semanal_de_la_semana_pasada_ya_no_se_publica(self):
        self.assertEqual(self.elegir([{"fecha": "2026-12-07", "tipo": "semanal", "id": "2026-12-07"}]), [])

    def test_un_semanal_de_esta_semana_aunque_no_sea_de_hoy_si(self):
        self.assertEqual(self.elegir([{"fecha": "2026-12-08", "tipo": "semanal", "id": "2026-12-08"}]), ["2026-12-08"])

    def test_de_varios_semanales_solo_el_mas_reciente(self):
        cortes = [{"fecha": "2026-12-14", "tipo": "semanal", "id": "2026-12-14"},
                  {"fecha": "2026-12-09", "tipo": "semanal", "id": "2026-12-09"}]
        self.assertEqual(self.elegir(cortes), ["2026-12-14"])

    def test_el_cierre_del_ultimo_mes_que_falte_sale_antes_que_el_semanal(self):
        cortes = [{"fecha": "2026-12-14", "tipo": "semanal", "id": "2026-12-14"},
                  {"fecha": "2026-12-01", "tipo": "cierre", "id": "2026-11"}]
        self.assertEqual(self.elegir(cortes), ["2026-11", "2026-12-14"])
        self.assertEqual(self.elegir(cortes, ["2026-11"]), ["2026-12-14"])

    def test_un_cierre_de_hace_mas_de_un_mes_no_se_publica(self):
        self.assertEqual(self.elegir([{"fecha": "2026-11-03", "tipo": "cierre", "id": "2026-10"}]), [])

    def test_un_corte_con_fecha_futura_se_ignora(self):
        self.assertEqual(self.elegir([{"fecha": "2026-12-21", "tipo": "semanal", "id": "2026-12-21"}]), [])


class CortePortal(unittest.TestCase):
    """build.corte_portal(base, hoy, raiz): lo que corre la tarea del lunes."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.portal = os.path.join(self.tmp, "portal")
        self.raiz = repo_falso(os.path.join(self.tmp, "repo"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_publica_el_semanal_de_hoy_y_queda_primero_en_el_indice(self):
        portal_falso(self.portal, [SEMANAL, CIERRE])
        r = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertTrue(r["ok"])
        self.assertEqual([n["id"] for n in r["nuevos"]], ["2026-12-07"])
        self.assertEqual(ids_del_indice(self.raiz), ["2026-12-07", "2026-11"])
        n = r["nuevos"][0]
        self.assertEqual(n["archivo"], "data/compras/2026-12-07.json")
        self.assertEqual((n["fecha_corte"], n["tipo_corte"]), ("2026-12-07", "semanal"))
        self.assertEqual(n["periodo"], "ene-dic 2026 (al 7 dic)")
        escrito = leer(os.path.join(self.raiz, "data", "compras", "2026-12-07.json"))
        self.assertAlmostEqual(sum(d["a"] for d in escrito["dist"]), n["total_actual"], places=1)
        self.assertEqual(leer(os.path.join(self.raiz, "data", "compras", "index.json"))["periodos"][0],
                         {"id": "2026-12-07", "label": "Ene - Dic 2026 (vs Ene-Dic 2025) · al 7 dic",
                          "archivo": "data/compras/2026-12-07.json", "generado": "2026-12-07", "tipo": "compras"})

    def test_segunda_corrida_el_mismo_dia_no_publica_nada(self):
        portal_falso(self.portal, [SEMANAL, CIERRE])
        build.corte_portal(self.portal, "2026-12-07", self.raiz)
        antes = open(os.path.join(self.raiz, "data", "compras", "index.json")).read()
        r = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual(r["nuevos"], [])
        self.assertIn("ya está publicado", r["motivo"])
        self.assertEqual(open(os.path.join(self.raiz, "data", "compras", "index.json")).read(), antes)

    def test_si_el_semanal_ya_estaba_publicado_lo_devuelve_para_completar_su_tarjeta(self):
        """Corrida que publicó y falló antes de la tarjeta: la siguiente debe poder terminarla sin republicar."""
        portal_falso(self.portal, [SEMANAL, CIERRE])
        primera = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual(primera["ya_publicados"], [])
        segunda = build.corte_portal(self.portal, "2026-12-08", self.raiz)
        self.assertEqual(segunda["nuevos"], [])
        self.assertEqual(segunda["ya_publicados"], primera["nuevos"])

    def test_un_cierre_ya_publicado_no_se_devuelve_para_tarjeta(self):
        portal_falso(self.portal, [CIERRE])
        r = build.corte_portal(self.portal, "2026-12-01", self.raiz)      # 2026-11 ya está en el índice
        self.assertEqual((r["nuevos"], r["ya_publicados"]), ([], []))

    def test_lunes_sin_corte_nuevo_no_publica_y_dice_cual_fue_el_ultimo(self):
        portal_falso(self.portal, [SEMANAL, CIERRE])
        r = build.corte_portal(self.portal, "2026-12-14", self.raiz)
        self.assertTrue(r["ok"])
        self.assertEqual(r["nuevos"], [])
        self.assertEqual(r["ultimo_portal"], {"fecha": "2026-12-07", "tipo": "semanal"})
        self.assertIn("2026-12-07", r["motivo"])
        self.assertEqual(ids_del_indice(self.raiz), ["2026-11"])
        self.assertFalse(os.path.exists(os.path.join(self.raiz, "data", "compras", "2026-12-07.json")))

    def test_cierre_que_falta_y_semanal_salen_los_dos_con_el_semanal_primero(self):
        repo_falso(self.raiz, publicados=("2026-S1",))
        portal_falso(self.portal, [SEMANAL, CIERRE])
        r = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual([n["id"] for n in r["nuevos"]], ["2026-11", "2026-12-07"])
        self.assertEqual(ids_del_indice(self.raiz), ["2026-12-07", "2026-11", "2026-S1"])
        self.assertEqual(leer(os.path.join(self.raiz, "data", "compras", "2026-11.json"))["dist"], leer(PUBLICADO)["dist"])

    def test_lunes_dia_1_solo_hay_cierre_y_se_publica_como_mes(self):
        repo_falso(self.raiz, publicados=("2026-S1",))
        portal_falso(self.portal, [CIERRE])
        r = build.corte_portal(self.portal, "2026-12-01", self.raiz)
        self.assertEqual([(n["id"], n["tipo_corte"]) for n in r["nuevos"]], [("2026-11", "cierre")])

    def test_latest_mas_nuevo_que_el_historial_tambien_cuenta(self):
        portal_falso(self.portal, [CIERRE], latest=SEMANAL)
        r = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual([n["id"] for n in r["nuevos"]], ["2026-12-07"])

    def test_sin_indice_de_historial_usa_el_corte_mas_reciente(self):
        portal_falso(self.portal, [SEMANAL], con_indice=False)
        r = build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual([n["id"] for n in r["nuevos"]], ["2026-12-07"])

    def test_portal_que_no_responde_es_error_y_no_toca_nada(self):
        antes = open(os.path.join(self.raiz, "data", "compras", "index.json")).read()
        with self.assertRaises(SystemExit) as ctx:
            build.corte_portal(os.path.join(self.tmp, "no-existe"), "2026-12-07", self.raiz)
        self.assertIn("ERROR", str(ctx.exception))
        self.assertEqual(open(os.path.join(self.raiz, "data", "compras", "index.json")).read(), antes)

    def test_si_un_corte_no_cuadra_no_se_escribe_ninguno(self):
        repo_falso(self.raiz, publicados=("2026-S1",))
        portal_falso(self.portal, [SEMANAL, CIERRE])
        ruta = os.path.join(self.portal, "historial", "2026-12-07.json")
        P = leer(ruta)
        P["compras"]["YTD"]["filas"][0][1] += 500
        json.dump(P, open(ruta, "w"))
        shutil.copy(ruta, os.path.join(self.portal, "latest.json"))
        with self.assertRaises(SystemExit):
            build.corte_portal(self.portal, "2026-12-07", self.raiz)
        self.assertEqual(ids_del_indice(self.raiz), ["2026-S1"])
        self.assertFalse(os.path.exists(os.path.join(self.raiz, "data", "compras", "2026-11.json")))

    def test_la_linea_de_comandos_imprime_un_json(self):
        portal_falso(self.portal, [SEMANAL, CIERRE])
        salida = io.StringIO()
        argv, raiz = sys.argv, build.ROOT
        sys.argv = ["build.py", "--corte-portal", self.portal, "--hoy", "2026-12-07"]
        build.ROOT = self.raiz
        try:
            with contextlib.redirect_stdout(salida):
                build.main()
        finally:
            sys.argv, build.ROOT = argv, raiz
        j = json.loads(salida.getvalue())
        self.assertEqual([n["id"] for n in j["nuevos"]], ["2026-12-07"])
        self.assertEqual(ids_del_indice(self.raiz), ["2026-12-07", "2026-11"])


class HoyEnMexico(unittest.TestCase):
    def test_la_fecha_es_la_de_cdmx_aunque_la_maquina_este_en_utc(self):
        import datetime
        utc = datetime.datetime(2026, 12, 15, 1, 30)          # martes 01:30 UTC = lunes 19:30 CDMX
        self.assertEqual(build.hoy_cdmx(utc), "2026-12-14")


if __name__ == "__main__":
    unittest.main()
