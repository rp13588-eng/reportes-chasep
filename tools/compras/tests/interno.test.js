// Base común para CHASEP interno y Reporte HyCite: ventas del portal, solo mercancía, activos, formato de
// números y el mapa de filas de HyCite (13588 / 29365).  Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Core = require('../../../assets/compras/core.js');

const leer = p => JSON.parse(fs.readFileSync(path.join(__dirname, p), 'utf8'));
const CIERRE = leer('fixtures/portal-cierre-2026-12-01.json');     // cierre de noviembre
const SEMANAL = leer('fixtures/portal-semanal-2026-12-07.json');   // corte semanal, diciembre en curso
const cerca = (x, y, tol, msg) => assert.ok(Math.abs(x - y) <= (tol || 0.005), (msg || '') + ` ${x} vs ${y}`);
const suma = (filas, pr) => filas.filter(d => !pr || d.pr === pr).reduce((s, d) => s + d.a, 0);
const sumaB = (filas, pr) => filas.filter(d => !pr || d.pr === pr).reduce((s, d) => s + d.b, 0);
const VENTAS = { reporte: 'ventas' };

function portalMini() {
  const c = (id, M, P, pM, pP) => [id, M, P, 0, pM, pP, 0];
  return {
    fecha_corte: '2026-03-09', tipo_corte: 'semanal',
    compras: {
      meses: { '202601': [c('1', 100, 10, 80, 8)], '202602': [c('1', 200, 20, 90, 9)] },
      MTD: { periodo: 'CURRENT', filas: [c('1', 7, 1, 5, 0)] },
      YTD: { periodo: 'CURRENT', filas: [c('1', 307, 31, 175, 17)] },
    },
    ventas: {
      meses: { '202601': [['1', 1000, 800], ['2', 500, 0]], '202602': [['1', 2000, 900], ['3', 300, 400]] },
      MTD: { periodo: 'CURRENT', totales: { V: 70, pV: 50 }, filas: [['1', 70, 50]] },
      YTD: { periodo: 'CURRENT', totales: { V: 3870, pV: 2150 }, filas: [['1', 3070, 1750], ['2', 500, 0], ['3', 300, 400]] },
    },
    distribuidores: {
      '13588': { p: '', pn: 'RAIZ', n: 'RAIZ', s: 'FORZA', c: '13588', pr: 'CHASEP', est: 'activo' },
      '1': { p: '13588', pn: 'UNO', n: 'UNO', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'activo' },
      '2': { p: '1', pn: 'DOS', n: 'DOS', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'activo' },
      '3': { p: '29365', pn: 'TRES', n: 'TRES', s: 'MEJAB', c: '3', pr: 'MEJAB', est: 'baja' },
      '4': { p: '1', pn: 'CUATRO', n: 'CUATRO', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'activo' },
    },
    companias: { '1': { nombre: 'UNO', s: 'FORZA' }, '3': { nombre: 'TRES', s: 'MEJAB' }, '13588': { nombre: 'RAIZ', s: 'FORZA' } },
  };
}

// ---------------------------------------------------------------- ventas del portal
test('ventas, año a la fecha: la suma es el total de ventas del portal y cada red da lo que enseña CHASEP interno', () => {
  const p = Core.periodoPortal(SEMANAL, { tipo: 'ytd' }, null, null, VENTAS);
  assert.equal(p.error, undefined);
  cerca(suma(p.dist), SEMANAL.ventas.YTD.totales.V, 0.05, 'actual');
  cerca(sumaB(p.dist), SEMANAL.ventas.YTD.totales.pV, 0.05, 'año anterior');
  assert.equal(Math.round(suma(p.dist, 'CHASEP')), 7771314);
  assert.equal(Math.round(suma(p.dist, 'MEJAB')), 3197435);
});

test('ventas: las filas no traen "solo mercancía" y el concepto es Ventas', () => {
  const p = Core.periodoPortal(portalMini(), { tipo: 'ytd' }, null, null, VENTAS);
  assert.deepEqual(p.conceptos, { V: 'Ventas' });
  const uno = p.dist.find(d => d.id === '1');
  assert.deepEqual([uno.a, uno.b, uno.am, uno.bm], [3070, 1750, undefined, undefined]);
});

test('ventas: un mes cerrado sale de ventas.meses y el mes del corte de ventas.MTD', () => {
  const P = portalMini();
  const feb = Core.periodoPortal(P, { tipo: 'meses', meses: ['202602'] }, null, null, VENTAS);
  assert.equal(suma(feb.dist), 2300);
  assert.equal(feb.periodo, 'feb 2026');
  const mar = Core.periodoPortal(P, { tipo: 'meses', meses: ['202603'] }, null, null, VENTAS);
  assert.equal(suma(mar.dist), 70);
  assert.equal(mar.periodo, 'mar 2026 (al 9 mar)');
});

test('ventas: varios meses se suman distribuidor por distribuidor', () => {
  const p = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202601', '202602'] }, null, null, VENTAS);
  const uno = p.dist.find(d => d.id === '1');
  assert.deepEqual([uno.a, uno.b], [3000, 1700]);
  assert.equal(p.periodo, 'ene-feb 2026');
});

test('ventas: la semana es el acumulado del corte menos el del corte anterior', () => {
  const p = Core.periodoPortal(SEMANAL, { tipo: 'semana' }, null, CIERRE, VENTAS);
  assert.equal(p.error, undefined);
  cerca(suma(p.dist), SEMANAL.ventas.YTD.totales.V - CIERRE.ventas.YTD.totales.V, 0.05);
  assert.equal(p.periodo, '1 dic → 7 dic 2026');
});

test('ventas: una baja sin ventas en el periodo no aparece; un vigente sin ventas sí, en cero', () => {
  const p = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202601'] }, null, null, VENTAS);
  assert.equal(p.dist.some(d => d.id === '3'), false);
  assert.deepEqual([p.dist.find(d => d.id === '4').a, p.dist.find(d => d.id === '4').bj], [0, false]);
});

test('ventas: un corte sin ventas devuelve el error, no cifras', () => {
  const P = portalMini();
  delete P.ventas;
  assert.match(Core.periodoPortal(P, { tipo: 'ytd' }, null, null, VENTAS).error, /no trae ventas/);
});

test('mesesDisponibles acepta el reporte; sin él siguen siendo los de compras', () => {
  const P = portalMini();
  P.ventas.meses = { '202601': P.ventas.meses['202601'] };
  assert.deepEqual(Core.mesesDisponibles(P, 'ventas').map(x => x.k), ['202601', '202603']);
  assert.deepEqual(Core.mesesDisponibles(P).map(x => x.k), ['202601', '202602', '202603']);
});

test('compras no cambia: sin opciones da lo mismo que con reporte "compras"', () => {
  const a = Core.periodoPortal(SEMANAL, { tipo: 'ytd' });
  const b = Core.periodoPortal(SEMANAL, { tipo: 'ytd' }, null, null, { reporte: 'compras' });
  assert.deepEqual(a, b);
  assert.equal(Math.round(suma(a.dist)), 3647519);
});

// ---------------------------------------------------------------- solo mercancía
test('conConcepto M: el actual y la base pasan a ser los de solo mercancía', () => {
  const filas = [{ id: '1', a: 110, b: 88, am: 100, bm: 80 }];
  assert.deepEqual(Core.conConcepto(filas, 'M'), [{ id: '1', a: 100, b: 80, am: 100, bm: 80 }]);
  assert.deepEqual(filas[0], { id: '1', a: 110, b: 88, am: 100, bm: 80 });
});

test('conConcepto MP, o filas sin mercancía aparte, quedan igual', () => {
  const filas = [{ id: '1', a: 110, b: 88, am: 100, bm: 80 }];
  assert.deepEqual(Core.conConcepto(filas, 'MP'), filas);
  assert.deepEqual(Core.conConcepto([{ id: '2', a: 5, b: 4 }], 'M'), [{ id: '2', a: 5, b: 4 }]);
});

test('solo mercancía del corte real: la suma es la mercancía del portal', () => {
  const p = Core.periodoPortal(SEMANAL, { tipo: 'ytd' });
  cerca(suma(Core.conConcepto(p.dist, 'M')), SEMANAL.compras.YTD.totales.M, 0.05);
});

// ---------------------------------------------------------------- activos
const F = (id, a, bj, st) => ({ id, a, b: 0, bj: !!bj, st: st || 'FORZA', pr: 'CHASEP' });

test('actividad: activos son los vigentes que compraron; una baja no cuenta ni como vigente', () => {
  const r = Core.actividad([F('1', 100), F('2', 0), F('3', 50, true), F('4', 25)]);
  assert.deepEqual(r, { vigentes: 3, activos: 2, promedio: 87.5 });
});

test('actividad: una nota de crédito (negativo) no es actividad', () => {
  assert.deepEqual(Core.actividad([F('1', -20), F('2', 10)]), { vigentes: 2, activos: 1, promedio: -10 });
});

test('actividad: sin activos el promedio es 0', () => {
  assert.deepEqual(Core.actividad([F('1', 0)]), { vigentes: 1, activos: 0, promedio: 0 });
});

test('agrupar trae vigentes y activos de cada grupo', () => {
  const g = Core.agrupar([F('1', 100), F('2', 0), F('3', 50, true), F('4', 10, false, 'HLC')], 'subs');
  assert.deepEqual(g.map(x => [x.k, x.a, x.n, x.vig, x.act]), [['FORZA', 150, 3, 2, 1], ['HLC', 10, 1, 1, 1]]);
});

test('corte real: 121 vigentes en CHASEP Global, 84 en CHASEP y 37 en MEJAB', () => {
  const p = Core.periodoPortal(SEMANAL, { tipo: 'ytd' });
  assert.equal(Core.actividad(p.dist).vigentes, 121);
  assert.equal(Core.actividad(Core.filtrar(p.dist, { red: 'CHASEP' })).vigentes, 84);
  assert.equal(Core.actividad(Core.filtrar(p.dist, { red: 'MEJAB' })).vigentes, 37);
});

// ---------------------------------------------------------------- formato de números
test('usd: miles con coma, sin centavos; el signo va antes del $', () => {
  assert.equal(Core.usd(3647519.4), '$3,647,519');
  assert.equal(Core.usd(-4843.2), '-$4,843');
  assert.equal(Core.usd(0), '$0');
  assert.equal(Core.usd(1234.5, 2), '$1,234.50');
});

test('usd: lo que no es número sale como $0', () => {
  assert.equal(Core.usd(undefined), '$0');
  assert.equal(Core.usd(NaN), '$0');
});

test('pctTexto: un decimal y signo + solo cuando sube; sin base no hay porcentaje', () => {
  assert.equal(Core.pctTexto(12.34), '+12.3%');
  assert.equal(Core.pctTexto(-8.76), '-8.8%');
  assert.equal(Core.pctTexto(0), '0.0%');
  assert.equal(Core.pctTexto(null), '—');
  assert.equal(Core.pctTexto(null, 'Nuevo'), 'Nuevo');
});

test('variacion: porcentaje contra la base, o null si no hay base', () => {
  assert.equal(Core.variacion(110, 100), 10);
  assert.equal(Core.variacion(50, 0), null);
});

test('usdCorto: millones con dos decimales y miles con k', () => {
  assert.equal(Core.usdCorto(3647519), '$3.65M');
  assert.equal(Core.usdCorto(457442), '$457k');
  assert.equal(Core.usdCorto(950), '$950');
  assert.equal(Core.usdCorto(-12500), '-$13k');
});

// ---------------------------------------------------------------- filas de HyCite
test('HYCITE: CHASEP es la fila 13588 y MEJAB la 29365', () => {
  assert.deepEqual(Core.HYCITE, { CHASEP: '13588', MEJAB: '29365' });
  assert.deepEqual(Core.filasHycite(''), ['13588', '29365']);
  assert.deepEqual(Core.filasHycite('CHASEP'), ['13588']);
  assert.deepEqual(Core.filasHycite('MEJAB'), ['29365']);
});

test('redHycite: con MEJAB aparte, cada fila es su red y las dos juntas son CHASEP Global', () => {
  const anio = ['13588', '29365', '14405'];
  assert.deepEqual(Core.redHycite(['13588', '29365'], anio), { red: '', nombre: 'CHASEP Global', nota: '' });
  assert.deepEqual(Core.redHycite(['13588'], anio), { red: 'CHASEP', nombre: 'CHASEP', nota: '' });
  assert.deepEqual(Core.redHycite(['29365'], anio), { red: 'MEJAB', nombre: 'MEJAB', nota: '' });
});

test('redHycite: en un año sin la fila 29365, la 13588 es CHASEP Global (MEJAB va dentro)', () => {
  const r = Core.redHycite(['13588'], ['13588', '14405']);
  assert.deepEqual([r.red, r.nombre], ['', 'CHASEP Global']);
  assert.match(r.nota, /MEJAB/);
  assert.deepEqual(Core.redHycite(['13588', '29365'], ['13588', '14405']).nombre, 'CHASEP Global');
});

test('redHycite: MEJAB sola en un año sin su fila no existe; otra selección no es una red', () => {
  assert.equal(Core.redHycite(['29365'], ['13588', '14405']), null);
  assert.equal(Core.redHycite(['13588', '14405'], ['13588', '29365', '14405']), null);
  assert.equal(Core.redHycite([], ['13588']), null);
});

// ---------------------------------------------------------------- base negativa
// Si el año pasado quedó en negativo (más devoluciones que compras), un porcentaje contra eso no significa nada.
test('con la base en negativo no hay porcentaje ni color de semáforo', () => {
  assert.equal(Core.variacion(100, -50), null);
  assert.equal(Core.semaforo(100, -50), 'sinbase');
  assert.equal(Core.totales([{ a: 100, b: -50 }]).varPct, null);
  assert.equal(Core.ranking([{ k: '1', t: 'UNO', a: 100, b: -50, n: 1 }], { tipo: 'top', n: 5 })[0].pct, null);
});

// ---------------------------------------------------------------- semáforo a partir de un porcentaje
// Reporte HyCite ya trae su crecimiento calculado (con el mes en curso proyectado): solo le falta el color.
test('semaforoPct: color de un porcentaje ya calculado, con umbrales configurables', () => {
  assert.equal(Core.semaforoPct(3), 'azul');
  assert.equal(Core.semaforoPct(-4), 'plata');
  assert.equal(Core.semaforoPct(-12), 'rojo');
  assert.equal(Core.semaforoPct(null), 'sinbase');
  assert.equal(Core.semaforoPct(0.3, { azul: 0.5, rojo: -0.5 }), 'plata');
  assert.equal(Core.semaforoPct(-0.6, { azul: 0.5, rojo: -0.5 }), 'rojo');
});

test('semaforo(a, b) da el mismo color que semaforoPct de su variación', () => {
  for (const [a, b] of [[110, 100], [95, 100], [80, 100], [5, 0], [5, -3]]) {
    assert.equal(Core.semaforo(a, b), Core.semaforoPct(Core.variacion(a, b)));
  }
});
