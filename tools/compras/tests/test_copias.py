"""Las copias de Cloudflare contra github.io (tools/verificar/copias.py).
Correr:  python3 -I -m unittest discover -s tools/compras/tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "verificar"))
import copias  # noqa: E402

PERMISO = {"access-control-allow-origin": "*"}


def servidor(cambios=None, sin=(), sin_permiso=False):
    """Un leer() de mentira: todo responde igual en github.io y en la copia, salvo lo que se indique.
    cambios: {url de la copia: contenido distinto}; sin: urls que no responden."""
    cambios = cambios if cambios is not None else {}   # el mismo dict: una prueba lo vacía para simular que Cloudflare ya se actualizó
    vistas = []

    def leer(url):
        vistas.append(url)
        limpia = url.split("?")[0]
        if any(limpia == s for s in sin):
            return None
        if "workers.dev" in limpia:
            ruta = limpia.split("workers.dev/", 1)[1]
            cuerpo = cambios.get(limpia, ("contenido de " + ruta).encode())
            cab = PERMISO if (ruta.startswith("data/") and not sin_permiso) else {}
            return 200, cab, cuerpo
        ruta = limpia.split(".github.io/", 1)[1].split("/", 1)[1]
        return 200, {}, ("contenido de " + ruta).encode()

    leer.vistas = vistas
    return leer


COPIA_INTERNO = "https://hycite-reportes.chasep13588.workers.dev/"
COPIA_COMPRAS = "https://reportes-chasep.chasep13588.workers.dev/"


class Copias(unittest.TestCase):
    def correr(self, leer, espera=0):
        dormidas = []
        lineas, estado = copias.revisar(leer, espera=espera, dormir=dormidas.append)
        return lineas, estado, dormidas

    def test_todo_igual_y_con_permiso_da_verde(self):
        lineas, estado, _ = self.correr(servidor())
        self.assertEqual(estado, "VERDE", lineas)
        self.assertTrue(all(l.startswith("OK · ") for l in lineas), lineas)

    def test_revisa_los_archivos_que_leen_compras_y_la_tarea_del_lunes(self):
        leer = servidor()
        self.correr(leer)
        vistas = [u.split("?")[0] for u in leer.vistas]
        for ruta in ("data/latest.json", "data/historial/index.json"):
            self.assertIn(COPIA_INTERNO + ruta, vistas)
            self.assertIn("https://rp13588-eng.github.io/hycite-reportes/" + ruta, vistas)
        self.assertIn(COPIA_COMPRAS + "index.html", vistas)

    def test_github_se_lee_sin_cache_y_la_copia_tal_cual(self):
        leer = servidor()
        self.correr(leer)
        self.assertTrue(all("?" in u for u in leer.vistas if "github.io" in u))
        self.assertTrue(all("?" not in u for u in leer.vistas if "workers.dev" in u))

    def test_si_la_copia_de_los_cortes_que_lee_compras_difiere_es_rojo(self):
        leer = servidor({COPIA_INTERNO + "data/latest.json": b"corte viejo"})
        lineas, estado, _ = self.correr(leer)
        self.assertEqual(estado, "ROJO")
        self.assertTrue(any(l.startswith("FALLA · ") and "data/latest.json" in l for l in lineas), lineas)

    def test_si_difiere_un_archivo_que_nadie_lee_todavia_de_la_copia_solo_avisa(self):
        leer = servidor({COPIA_COMPRAS + "index.html": b"version vieja"})
        lineas, estado, _ = self.correr(leer)
        self.assertEqual(estado, "VERDE CON AVISOS")
        self.assertTrue(any(l.startswith("AVISO · ") and "index.html" in l for l in lineas), lineas)

    def test_sin_permiso_de_lectura_desde_otras_paginas_es_rojo(self):
        lineas, estado, _ = self.correr(servidor(sin_permiso=True))
        self.assertEqual(estado, "ROJO")
        self.assertTrue(any(l.startswith("FALLA · ") and "Access-Control-Allow-Origin" in l for l in lineas), lineas)

    def test_si_la_copia_de_los_cortes_no_responde_es_rojo(self):
        lineas, estado, _ = self.correr(servidor(sin=[COPIA_INTERNO + "data/latest.json"]))
        self.assertEqual(estado, "ROJO")
        self.assertTrue(any("no responde" in l for l in lineas), lineas)

    def test_si_github_io_no_responde_pero_la_copia_si_solo_avisa(self):
        # Cuando el repo sea privado github.io deja de servir: la copia sola ya basta.
        lineas, estado, _ = self.correr(servidor(sin=["https://rp13588-eng.github.io/hycite-reportes/data/latest.json"]))
        self.assertEqual(estado, "VERDE CON AVISOS", lineas)
        self.assertTrue(any(l.startswith("AVISO · ") and "github.io" in l for l in lineas), lineas)

    def test_espera_a_que_cloudflare_termine_de_actualizarse(self):
        cambios = {COPIA_INTERNO + "data/latest.json": b"corte viejo"}
        leer = servidor(cambios)
        intentos = []

        def dormir(seg):
            intentos.append(seg)
            cambios.clear()   # mientras se espera, la copia ya se actualizó

        lineas, estado = copias.revisar(leer, espera=120, dormir=dormir)
        self.assertEqual(estado, "VERDE", lineas)
        self.assertEqual(len(intentos), 1)

    def test_si_no_se_actualiza_a_tiempo_deja_de_esperar(self):
        leer = servidor({COPIA_INTERNO + "data/latest.json": b"corte viejo"})
        _, estado, dormidas = self.correr(leer, espera=60)
        self.assertEqual(estado, "ROJO")
        self.assertLessEqual(sum(dormidas), 60)
        self.assertGreater(len(dormidas), 0)


if __name__ == "__main__":
    unittest.main()
