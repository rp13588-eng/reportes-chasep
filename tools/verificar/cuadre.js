#!/usr/bin/env node
// Cuadre de compras por red contra tres fuentes, mes cerrado por mes cerrado (lo llama tools/verificar.sh):
//   Tablero = lo que calcula el dashboard de Compras (assets/compras/core.js + data/compras/estructura.json)
//   Portal  = filas crudas del corte del portal Hycite, con la red que trae el propio portal
//   HyCite  = tools/hycite/data.json (13588 = CHASEP sin MEJAB, 29365 = MEJAB), en dólares enteros
// Además compara cada corte publicado (data/compras/<id>.json) contra el acumulado de HyCite. Un corte semanal
// (id AAAA-MM-DD) va a medio mes y HyCite no lo trae: se compara contra el año a la fecha crudo del portal si el
// corte del portal es el de esa misma fecha; los semanales de fechas anteriores ya se compararon al publicarse.
//
// Regla: si una fuente no trae un mes, AVISA y no bloquea. Tablero y portal deben dar lo mismo (±$1).
// Contra HyCite: hasta $1 es redondeo; de $1 a $5 avisa con las cifras y no bloquea; más de $5 es rojo.
//
// Uso: node tools/verificar/cuadre.js [--portal corte.json] [--pantalla pantalla.json] [--json salida.json]
// Salida: tabla en Markdown por stdout. Código 0 = cuadra (con o sin avisos); 1 = descuadre.
'use strict';
const fs = require('fs');
const path = require('path');
const RAIZ = path.resolve(__dirname, '..', '..');
const Core = require(path.join(RAIZ, 'assets/compras/core.js'));

const arg = n => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : null; };
const leer = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { return null; } };
const usd = n => (n === null || n === undefined) ? '—' : '$' + Math.round(n).toLocaleString('en-US');
const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const TOL_PORTAL = 1;    // mismas filas, distinta clasificación: debe dar lo mismo
const TOL_HYCITE = 1;    // HyCite guarda dólares enteros: hasta $1 es redondeo
const MAX_LEVE = 5;      // del redondeo a $5: diferencia mínima entre fuentes → avisa con cifras y no bloquea; más → rojo
const REDES = [['CHASEP', '13588', 'CHASEP sin MEJAB'], ['MEJAB', '29365', 'MEJAB']];

const hoja = leer(path.join(RAIZ, 'data/compras/estructura.json'));
const hycite = leer(path.join(RAIZ, 'tools/hycite/data.json'));
const portal = arg('portal') ? leer(arg('portal')) : null;
const pantalla = arg('pantalla') ? leer(arg('pantalla')) : null;

const avisos = [], descuadres = [], out = [], datos = { meses: [], cortes: [] };
const aviso = t => { if (!avisos.includes(t)) avisos.push(t); };

function filaHycite(anio, id) {
  const y = hycite && hycite.years && hycite.years[String(anio)];
  return y ? (y.T || []).find(r => String(r.id) === id) || null : null;
}
// Compara los valores disponibles; devuelve [estado, diferencia máxima, hubo diferencia leve]
function comparar(pares) {   // pares: [[valorA, valorB, tolerancia, máximoLeve?], ...] (null = fuente sin dato)
  let peor = 0, mal = false, falta = false, leve = false;
  for (const [x, y, tol, max] of pares) {
    if (x === null || y === null) { falta = true; continue; }
    const d = Math.abs(x - y);
    if (d > peor) peor = d;
    if (d > (max || tol)) mal = true;
    else if (d > tol) leve = true;
  }
  return [mal ? 'DESCUADRE' : (falta || leve) ? 'AVISO' : 'OK', peor, leve && !mal];
}

// ---------------------------------------------------------------- 1. Meses cerrados del corte del portal
if (!portal || !portal.compras) {
  aviso('No pude leer el corte del portal Hycite: sin él no hay cuadre por mes (solo el de los cortes publicados).');
} else {
  if (!hoja) aviso('No pude leer data/compras/estructura.json: el tablero se calcula con la estructura del portal.');
  if (!hycite) aviso('No pude leer tools/hycite/data.json: no hay cifra de HyCite.');
  const P = portal.distribuidores || {};
  const lista = Core.mesesDisponibles(portal);
  out.push(`### Meses cerrados · corte del portal del ${Core.fechaCorta(portal.fecha_corte)} (${portal.tipo_corte || 'sin tipo'})`, '');
  for (const [red, idH, nombre] of REDES) {
    out.push(`**${nombre}** — año actual (año anterior entre paréntesis)`, '',
      '| Mes | Tablero | Portal | HyCite | Diferencia máx. | Resultado |', '|---|---:|---:|---:|---:|---|');
    for (const m of lista) {
      const etq = MES[m.mes - 1] + ' ' + m.anio;
      if (m.parcial) { out.push(`| ${etq} | — | — | — | — | mes en curso: no se compara |`); continue; }
      // Tablero: mismo cálculo que la página
      const r = Core.periodoPortal(portal, { tipo: 'meses', meses: [m.k] }, hoja);
      let ta = null, tb = null;
      if (r.error) aviso(`${etq}: el tablero no pudo armar el mes (${r.error}).`);
      else { const t = Core.totales(Core.filtrar(Core.enriquecer(r.dist, hoja, portal), { red })); ta = t.a; tb = t.b; }
      // Portal: filas crudas con la red del portal
      const C = portal.compras;
      const filas = (C.meses && C.meses[m.k]) || (C.MTD && C.MTD.periodo === m.k ? C.MTD.filas : null);
      let pa = null, pb = null;
      if (!filas) aviso(`${etq}: el portal no trae las filas del mes.`);
      else {
        pa = 0; pb = 0;
        for (const f of filas) {
          const d = P[String(f[0])];
          if (!d) { if (Math.abs(f[1] + f[2]) > 0.005) aviso(`${etq}: el distribuidor ${f[0]} tiene compras y no está en la estructura del portal.`); continue; }
          if (d.pr === red) { pa += f[1] + f[2]; pb += f[4] + f[5]; }
        }
      }
      // HyCite
      const h = filaHycite(m.anio, idH);
      let ha = h && h.b ? h.b[m.mes - 1] : null, hb = h && h.a ? h.a[m.mes - 1] : null;
      if (!h) aviso(`${etq}: HyCite no trae el año ${m.anio} o la fila ${idH}.`);
      if (ha === 0 || ha === undefined) { ha = null; if (h) aviso(`${etq} · ${nombre}: HyCite todavía no tiene el mes (viene en 0).`); }
      if (hb === 0 || hb === undefined) hb = null;
      const [estado, dif, leve] = comparar([[ta, pa, TOL_PORTAL], [tb, pb, TOL_PORTAL],
        [ta, ha, TOL_HYCITE, MAX_LEVE], [tb, hb, TOL_HYCITE, MAX_LEVE], [pa, ha, TOL_HYCITE, MAX_LEVE]]);
      if (leve) aviso(`${etq} · ${nombre}: HyCite y el portal difieren por ${usd(dif)} (${m.anio}: ${usd(ta)} vs ${usd(ha)} · ${m.anio - 1}: ${usd(tb)} vs ${usd(hb)}). Menos de ${usd(MAX_LEVE)}: no bloquea.`);
      if (estado === 'DESCUADRE') descuadres.push(`${etq} · ${nombre}: tablero ${usd(ta)} / portal ${usd(pa)} / HyCite ${usd(ha)} (año anterior ${usd(tb)} / ${usd(pb)} / ${usd(hb)})`);
      out.push(`| ${etq} | ${usd(ta)} (${usd(tb)}) | ${usd(pa)} (${usd(pb)}) | ${usd(ha)} (${usd(hb)}) | $${dif.toFixed(2)} | ${estado} |`);
      datos.meses.push({ red, mes: m.k, tablero: [ta, tb], portal: [pa, pb], hycite: [ha, hb], estado, dif });
    }
    out.push('');
  }
  // CHASEP Global del año a la fecha contra el total que da el portal
  const y = Core.periodoPortal(portal, { tipo: 'ytd' }, hoja);
  const T = portal.compras.YTD && portal.compras.YTD.totales;
  if (!y.error && T) {
    const g = Core.totales(y.dist), tp = T.M + T.P;
    const [estado, dif] = comparar([[g.a, tp, TOL_PORTAL], [g.b, T.pM + T.pP, TOL_PORTAL]]);
    if (estado === 'DESCUADRE') descuadres.push(`CHASEP Global ${y.periodo}: tablero ${usd(g.a)} / total del portal ${usd(tp)}`);
    out.push(`**CHASEP Global · ${y.periodo}:** tablero ${usd(g.a)} (${usd(g.b)}) · total del portal ${usd(tp)} (${usd(T.pM + T.pP)}) · diferencia $${dif.toFixed(2)} · ${estado}`, '');
  }
  Core.validarPortal(portal).forEach(a => aviso('Portal: ' + a));
  // Lo que se vio en pantalla (lo deja tools/verificar/pdf_tarea.py)
  if (pantalla && pantalla.mes) {
    const fila = datos.meses.find(x => x.red === 'CHASEP' && x.mes === pantalla.mes);
    if (!fila) aviso(`En pantalla se leyó ${pantalla.mes}, que no está entre los meses cerrados del corte.`);
    else {
      const [estado, dif] = comparar([[pantalla.a, fila.tablero[0], 1], [pantalla.b, fila.tablero[1], 1]]);
      if (estado === 'DESCUADRE') descuadres.push(`En pantalla ${pantalla.mes} Red CHASEP: ${usd(pantalla.a)} y el cálculo da ${usd(fila.tablero[0])}`);
      out.push(`**En pantalla** (${pantalla.url || 'página'}, periodo "Mes" ${pantalla.mes}, Red CHASEP): ${usd(pantalla.a)} (${usd(pantalla.b)}) · contra el cálculo: diferencia $${dif.toFixed(2)} · ${estado}`, '');
    }
  }
}

// ---------------------------------------------------------------- 2. Cortes publicados contra HyCite
const indice = leer(path.join(RAIZ, 'data/compras/index.json'));
if (indice && indice.periodos) {
  out.push('### Cortes publicados (data/compras) contra el acumulado de HyCite', '',
    '| Corte | Red | Tablero | HyCite (o portal, en los semanales) | Diferencia máx. | Resultado |', '|---|---|---:|---:|---:|---|');
  for (const p of indice.periodos) {
    const m = /^(\d{4})-(?:(\d{2})|S([12]))$/.exec(p.id);
    const semanal = /^\d{4}-\d{2}-\d{2}$/.test(p.id);
    const corte = leer(path.join(RAIZ, p.archivo));
    if (!corte || !corte.dist) { aviso(`No pude leer el corte ${p.id}.`); continue; }
    const n = m ? (m[2] ? Number(m[2]) : Number(m[3]) * 6) : 0;   // meses acumulados desde enero
    for (const [red, idH, nombre] of REDES) {
      const t = Core.totales(Core.filtrar(Core.enriquecer(corte.dist, hoja, portal), { red }));
      if (semanal) {
        const Y = portal && portal.fecha_corte === p.id && portal.compras && portal.compras.YTD;
        if (!Y || !Y.filas) {
          out.push(`| ${p.id} (${corte.periodo}) | ${nombre} | ${usd(t.a)} (${usd(t.b)}) | — | — | semanal de otra fecha: no se compara |`);
          continue;
        }
        let pa = 0, pb = 0;
        for (const f of Y.filas) {
          const d = (portal.distribuidores || {})[String(f[0])];
          if (d && d.pr === red) { pa += f[1] + f[2]; pb += f[4] + f[5]; }
        }
        const [estado, dif] = comparar([[t.a, pa, TOL_PORTAL], [t.b, pb, TOL_PORTAL]]);
        if (estado === 'DESCUADRE') descuadres.push(`Corte ${p.id} · ${nombre}: tablero ${usd(t.a)} / portal ${usd(pa)} (año anterior ${usd(t.b)} / ${usd(pb)})`);
        out.push(`| ${p.id} (${corte.periodo}) | ${nombre} | ${usd(t.a)} (${usd(t.b)}) | portal ${usd(pa)} (${usd(pb)}) | $${dif.toFixed(2)} | ${estado} |`);
        datos.cortes.push({ id: p.id, red, tablero: [t.a, t.b], portal: [pa, pb], estado, dif });
        continue;
      }
      const h = m ? filaHycite(m[1], idH) : null;
      let ha = null, hb = null;
      if (!m) aviso(`Corte ${p.id}: no sé qué meses abarca, no lo comparo con HyCite.`);
      else if (!h) aviso(`Corte ${p.id}: HyCite no trae el año ${m[1]} o la fila ${idH}.`);
      else if (h.b.slice(0, n).some(v => !v)) aviso(`Corte ${p.id} · ${nombre}: a HyCite le falta algún mes de ene-${MES[n - 1]}.`);
      else { ha = h.b.slice(0, n).reduce((s, v) => s + v, 0); hb = h.a.slice(0, n).reduce((s, v) => s + v, 0); }
      const tol = n * 0.5 + 1;   // cada mes de HyCite va redondeado al dólar
      const [estado, dif, leve] = comparar([[t.a, ha, tol, tol + MAX_LEVE], [t.b, hb, tol, tol + MAX_LEVE]]);
      if (leve) aviso(`Corte ${p.id} · ${nombre}: HyCite y el tablero difieren por ${usd(dif)} en el acumulado. No bloquea.`);
      if (estado === 'DESCUADRE') descuadres.push(`Corte ${p.id} · ${nombre}: tablero ${usd(t.a)} / HyCite ${usd(ha)} (año anterior ${usd(t.b)} / ${usd(hb)})`);
      out.push(`| ${p.id} (${corte.periodo}) | ${nombre} | ${usd(t.a)} (${usd(t.b)}) | ${usd(ha)} (${usd(hb)}) | $${dif.toFixed(2)} | ${estado} |`);
      datos.cortes.push({ id: p.id, red, tablero: [t.a, t.b], hycite: [ha, hb], estado, dif });
    }
  }
  out.push('');
} else aviso('No pude leer data/compras/index.json.');

if (avisos.length) out.push('**Avisos (no bloquean):**', '', ...avisos.map(a => '- ' + a), '');
if (descuadres.length) out.push('**DESCUADRES (bloquean la publicación):**', '', ...descuadres.map(a => '- ' + a), '');
out.push(descuadres.length ? 'CUADRE: ROJO' : avisos.length ? 'CUADRE: VERDE CON AVISOS' : 'CUADRE: VERDE');
console.log(out.join('\n'));
if (arg('json')) fs.writeFileSync(arg('json'), JSON.stringify({ ...datos, avisos, descuadres }, null, 1));
process.exit(descuadres.length ? 1 : 0);
