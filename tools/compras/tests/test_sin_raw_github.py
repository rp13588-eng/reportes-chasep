"""Las herramientas de las tareas no deben bajar nada de raw.githubusercontent.com: deja de servir cuando el repo
se vuelve privado. Los mismos archivos los sirve la copia de Cloudflare (se actualiza sola desde GitHub).
Correr:  python3 -I -m unittest discover -s tools/compras/tests"""
import os, subprocess, sys, unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import build  # noqa: E402

COPIA_HYCITE = "https://hycite-reportes.chasep13588.workers.dev/"


class SinRawGithub(unittest.TestCase):
    def test_portal_de_compras_sale_de_la_copia_de_cloudflare(self):
        self.assertTrue(build.PORTAL_URL.startswith(COPIA_HYCITE), build.PORTAL_URL)
        self.assertTrue(build.PORTAL_URL.endswith("/data/latest.json"), build.PORTAL_URL)

    def test_cortes_del_portal_salen_de_la_copia_de_cloudflare(self):
        # La tarea del lunes (build.py) y la página de Compras (index.html) leen los cortes del portal de la misma copia.
        self.assertEqual(build.PORTAL_BASE.rstrip("/"), COPIA_HYCITE + "data")
        html = open(os.path.join(build.ROOT, "index.html"), encoding="utf-8").read()
        self.assertIn("const PORTAL_BASE = '" + COPIA_HYCITE + "data/';", html)
        self.assertNotIn("rp13588-eng.github.io/hycite-reportes/data", html)

    def test_la_verificacion_cuadra_contra_la_misma_copia_que_lee_compras(self):
        sh = open(os.path.join(build.ROOT, "tools", "verificar.sh"), encoding="utf-8").read()
        self.assertIn('PORTAL="${VERIFICAR_PORTAL:-' + COPIA_HYCITE + 'data/latest.json}"', sh)

    def test_la_verificacion_revisa_las_copias_de_cloudflare(self):
        sh = open(os.path.join(build.ROOT, "tools", "verificar.sh"), encoding="utf-8").read()
        self.assertIn("tools/verificar/copias.py", sh)

    def test_ninguna_herramienta_del_repo_baja_de_raw(self):
        r = subprocess.run(["git", "grep", "-lI", "raw.githubusercontent.com/rp13588-eng", "--", "tools", "p",
                            ":!tools/compras/tests/test_sin_raw_github.py"],
                           cwd=build.ROOT, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "", "siguen bajando de raw: " + r.stdout)


if __name__ == "__main__":
    unittest.main()
