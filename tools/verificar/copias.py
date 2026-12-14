#!/usr/bin/env python3
"""Las copias de Cloudflare contra github.io: que sirvan lo mismo y que dejen leer los cortes desde otras páginas.

Las copias se actualizan solas desde GitHub (main) y son las que siguen sirviendo cuando los repos se vuelvan
privados. Compras ya lee los cortes del portal de la copia de CHASEP interno, así que esa parte es crítica:
    FALLA (rojo)  la copia de los cortes que lee Compras (data/latest.json, data/historial/index.json) no responde,
                  sirve otra cosa que github.io, o no trae Access-Control-Allow-Origin: *.
    AVISO         lo mismo en un archivo que todavía nadie lee de la copia, o github.io no responde (cuando el repo
                  sea privado github.io deja de servir: entonces basta con que la copia responda).
Cloudflare tarda un poco en actualizarse después de cada push: si algo difiere, vuelve a revisar cada 20 s
hasta `--espera` segundos (180 por omisión) antes de dar el resultado.

Se baja con curl, no con urllib: Cloudflare rechaza el agente de Python (error 1010) y curl prueba IPv4 si IPv6
no responde.

Uso:  copias.py [--espera SEG]      Código de salida: 0 = verde (con o sin avisos) · 1 = rojo.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import time

COPIAS = [
    {'nombre': 'Compras', 'github': 'https://rp13588-eng.github.io/reportes-chasep/',
     'copia': 'https://reportes-chasep.chasep13588.workers.dev/',
     'archivos': ['index.html', 'assets/compras/core.js', 'data/compras/index.json', 'data/compras/estructura.json',
                  'p/crecimiento-hycite/index.html', 'tools/hycite/data.json'],
     'criticos': []},
    {'nombre': 'CHASEP interno', 'github': 'https://rp13588-eng.github.io/hycite-reportes/',
     'copia': 'https://hycite-reportes.chasep13588.workers.dev/',
     'archivos': ['index.html', 'assets/core.js', 'data/latest.json', 'data/historial/index.json'],
     'criticos': ['data/latest.json', 'data/historial/index.json']},   # los lee Compras (página y tarea del lunes)
]
PAUSA = 20


def leer_curl(url):
    """(código, encabezados en minúsculas, contenido) o None si no responde."""
    with tempfile.TemporaryDirectory() as d:
        cab, cuerpo = os.path.join(d, 'cab'), os.path.join(d, 'cuerpo')
        r = subprocess.run(['curl', '-sL', '--connect-timeout', '10', '--max-time', '40', '-D', cab, '-o', cuerpo,
                            '-w', '%{http_code}', url], capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(cuerpo):
            return None
        encabezados = {}
        with open(cab, encoding='latin-1') as f:
            for linea in f:   # con redirecciones hay varios bloques: se queda el último
                if linea.upper().startswith('HTTP/'):
                    encabezados = {}
                elif ':' in linea:
                    k, v = linea.split(':', 1)
                    encabezados[k.strip().lower()] = v.strip()
        with open(cuerpo, 'rb') as f:
            return int(r.stdout or 0), encabezados, f.read()


def _sha(b):
    return hashlib.sha256(b).hexdigest()[:12]


def _ok(resp):
    return resp is not None and resp[0] == 200


def _por_que(resp):
    return 'no responde' if resp is None else f'no responde (código {resp[0]})'


def revisar_archivo(sitio, ruta, leer, marca):
    """Una línea OK / AVISO / FALLA para un archivo."""
    grave = 'FALLA' if ruta in sitio['criticos'] else 'AVISO'
    nombre = f"{sitio['nombre']} · {ruta}"
    copia = leer(sitio['copia'] + ruta)
    if not _ok(copia):
        return f"{grave} · {nombre}: la copia de Cloudflare {_por_que(copia)} ({sitio['copia'] + ruta})"
    original = leer(f"{sitio['github']}{ruta}?v={marca}")   # sin caché de github.io
    if not _ok(original):
        return f"AVISO · {nombre}: github.io {_por_que(original)}; la copia sí responde (sha256 {_sha(copia[2])})"
    if copia[2] != original[2]:
        return (f"{grave} · {nombre}: la copia de Cloudflare DIFIERE de github.io "
                f"(copia {_sha(copia[2])}, github.io {_sha(original[2])})")
    return f"OK · {nombre}: igual en la copia y en github.io (sha256 {_sha(copia[2])})"


def revisar_permiso(sitio, leer):
    ruta = sitio['criticos'][0]
    resp = leer(sitio['copia'] + ruta)
    if not _ok(resp):
        return f"FALLA · {sitio['nombre']} · {ruta}: la copia de Cloudflare {_por_que(resp)}"
    if resp[1].get('access-control-allow-origin') != '*':
        return (f"FALLA · {sitio['nombre']} · {ruta}: la copia no trae Access-Control-Allow-Origin: * "
                f"(Compras no podría leer los cortes desde su página)")
    return f"OK · {sitio['nombre']} · {ruta}: la copia deja leer los cortes desde otras páginas (Access-Control-Allow-Origin: *)"


def revisar(leer=leer_curl, espera=180, dormir=time.sleep):
    """(líneas, estado) con estado VERDE / VERDE CON AVISOS / ROJO."""
    tareas = [(s, r) for s in COPIAS for r in s['archivos']] + [(s, None) for s in COPIAS if s['criticos']]
    resultado = {}
    pendientes = tareas
    restante = espera
    while True:
        marca = int(time.time())
        for s, r in pendientes:
            resultado[(s['nombre'], r)] = revisar_permiso(s, leer) if r is None else revisar_archivo(s, r, leer, marca)
        # Solo se vuelve a intentar lo que puede ser que Cloudflare aún no termine de actualizar.
        pendientes = [(s, r) for s, r in tareas
                      if not resultado[(s['nombre'], r)].startswith('OK') and 'github.io no responde' not in resultado[(s['nombre'], r)]]
        if not pendientes or restante <= 0:
            break
        pausa = min(PAUSA, restante)
        dormir(pausa)
        restante -= pausa
    lineas = [resultado[(s['nombre'], r)] for s, r in tareas]
    if any(l.startswith('FALLA') for l in lineas):
        estado = 'ROJO'
    elif any(l.startswith('AVISO') for l in lineas):
        estado = 'VERDE CON AVISOS'
    else:
        estado = 'VERDE'
    return lineas, estado


def main(argv):
    espera = 180
    if '--espera' in argv:
        espera = int(argv[argv.index('--espera') + 1])
    lineas, estado = revisar(espera=espera)
    print('\n'.join(lineas))
    print(f'COPIAS: {estado}')
    return 1 if estado == 'ROJO' else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
