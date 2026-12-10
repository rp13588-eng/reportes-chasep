// Crecimiento de distribuidores (CHASEP interno): cuántos somos por mes y por año, por red y por subterritorio.
// Regla aprobada por Alejandro el 10-dic-2026: cifra principal = activos (con compra en los últimos 3 meses);
// al lado, los que compraron en el mes. "Con compra" = compra neta del mes mayor que cero (mercancía + premiums +
// otros del portal); una devolución no cuenta. Vive en la base común para que la usen todos los dashboards.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

// Clasificación de prueba: red y subterritorio por distribuidor
const RED = {
  a: { pr: 'CHASEP', st: 'FORZA' }, b: { pr: 'CHASEP', st: 'HLC' }, c: { pr: 'MEJAB', st: 'MEJAB' },
  d: { pr: 'MEJAB', st: 'CYCLICO' }, x: { pr: 'SIN CLASIFICAR', st: 'SIN CLASIFICAR' },
};
const clasif = id => RED[id] || { pr: 'SIN CLASIFICAR', st: 'SIN CLASIFICAR' };

test('con compra: compra neta del mes mayor que cero; devoluciones y ceros no cuentan', () => {
  const s = Core.conCompra([['a', 10, 0, 0], ['b', 0, 5, 0], ['c', 0, 0, 0], ['d', 20, 0, -25], ['x', 0.001, 0, 0], [13588, 1, 0, 0]]);
  assert.deepEqual([...s].sort(), ['13588', 'a', 'b']);
});

test('meses hacia atrás cruzan el año', () => {
  assert.equal(Core.mesMenos('202603', 1), '202602');
  assert.equal(Core.mesMenos('202601', 1), '202512');
  assert.equal(Core.mesMenos('202602', 3), '202511');
  assert.equal(Core.mesMenos('202611', 12), '202511');
});

test('conteo por red: CHASEP + MEJAB + sin clasificar = CHASEP Global', () => {
  const c = Core.conteoRedes(new Set(['a', 'b', 'c', 'x']), clasif);
  assert.deepEqual(c, { global: 4, CHASEP: 2, MEJAB: 1, sin: 1 });
  assert.equal(c.CHASEP + c.MEJAB + c.sin, c.global);
});

test('conteo por red con filtro de subterritorio', () => {
  const ids = new Set(['a', 'b', 'c', 'd']);
  assert.deepEqual(Core.conteoRedes(ids, clasif, ['FORZA', 'CYCLICO']), { global: 2, CHASEP: 1, MEJAB: 1, sin: 0 });
  assert.deepEqual(Core.conteoRedes(ids, clasif, []), { global: 4, CHASEP: 2, MEJAB: 2, sin: 0 });
});

const MESES = {
  '202509': [['a', 5, 0, 0]],
  '202510': [['b', 5, 0, 0], ['c', 1, 0, 0]],
  '202511': [['a', 5, 0, 0], ['d', 3, 0, 0]],
  '202512': [['c', 2, 0, 0]],
  '202602': [['a', 1, 0, 0]],
};

test('serie: con compra en el mes y activos de 3 meses (el mes y los dos anteriores)', () => {
  const s = Core.serieDistribuidores(MESES, clasif);
  assert.deepEqual(s.map(x => x.k), ['202509', '202510', '202511', '202512', '202602']);
  const nov = s.find(x => x.k === '202511');
  assert.deepEqual(nov.mes, { global: 2, CHASEP: 1, MEJAB: 1, sin: 0 });
  assert.deepEqual(nov.activos, { global: 4, CHASEP: 2, MEJAB: 2, sin: 0 });   // a, b, c, d (sep-nov)
  const dic = s.find(x => x.k === '202512');
  assert.deepEqual(dic.activos, { global: 4, CHASEP: 2, MEJAB: 2, sin: 0 });   // b, c, a, d (oct-dic)
});

test('serie: sin los 3 meses completos no hay cifra de activos (no se inventa)', () => {
  const s = Core.serieDistribuidores(MESES, clasif);
  assert.equal(s.find(x => x.k === '202509').activos, null);   // faltan jul y ago
  assert.equal(s.find(x => x.k === '202510').activos, null);
  assert.equal(s.find(x => x.k === '202602').activos, null);   // falta ene 2026
});

test('serie: la ventana se puede cambiar y respeta el filtro de subterritorio', () => {
  const s = Core.serieDistribuidores(MESES, clasif, { ventana: 2, subs: ['MEJAB'] });
  assert.deepEqual(s.find(x => x.k === '202511').activos, { global: 1, CHASEP: 0, MEJAB: 1, sin: 0 });   // c en oct
  assert.deepEqual(s.find(x => x.k === '202511').mes, { global: 0, CHASEP: 0, MEJAB: 0, sin: 0 });
});

test('cambio entre dos conteos: diferencia y porcentaje; sin base no hay porcentaje', () => {
  assert.deepEqual(Core.cambioConteo(111, 105), { a: 111, b: 105, dif: 6, pct: 6 / 105 * 100 });
  assert.deepEqual(Core.cambioConteo(5, 0), { a: 5, b: 0, dif: 5, pct: null });
  assert.deepEqual(Core.cambioConteo(5, null), { a: 5, b: null, dif: null, pct: null });
  assert.deepEqual(Core.cambioConteo(null, 4), { a: null, b: 4, dif: null, pct: null });
});

test('comparativos de un mes: contra el mes anterior y contra el mismo mes del año pasado', () => {
  const s = Core.serieDistribuidores({ ...MESES, '202411': [['a', 1, 0, 0], ['b', 1, 0, 0], ['c', 1, 0, 0]] }, clasif);
  const c = Core.comparativosMes(s, '202511', 'mes', 'global');
  assert.deepEqual(c.anterior, { a: 2, b: 2, dif: 0, pct: 0 });
  assert.deepEqual(c.anio, { a: 2, b: 3, dif: -1, pct: -1 / 3 * 100 });
  const m = Core.comparativosMes(s, '202511', 'mes', 'MEJAB');
  assert.deepEqual(m.anio, { a: 1, b: 1, dif: 0, pct: 0 });
  const sinBase = Core.comparativosMes(s, '202509', 'activos', 'global');
  assert.deepEqual(sinBase.anterior, { a: null, b: null, dif: null, pct: null });
});

test('por año: distribuidores distintos con compra en el año y en el mismo tramo del año', () => {
  const meses = {
    '202501': [['a', 1, 0, 0]], '202502': [['b', 1, 0, 0]], '202512': [['c', 1, 0, 0]],
    '202601': [['a', 1, 0, 0], ['d', 1, 0, 0]], '202602': [['a', 2, 0, 0], ['x', 1, 0, 0]],
  };
  const y = Core.distribuidoresPorAnio(meses, clasif);
  assert.deepEqual(y.map(r => r.anio), [2025, 2026]);
  const y25 = y[0], y26 = y[1];
  assert.equal(y25.meses, 3); assert.equal(y25.completo, false);   // le faltan meses: se dice, no se rellena
  assert.deepEqual(y25.total, { global: 3, CHASEP: 2, MEJAB: 1, sin: 0 });
  assert.deepEqual(y25.tramo, { global: 2, CHASEP: 2, MEJAB: 0, sin: 0 });   // ene-feb 2025: a, b
  assert.deepEqual(y26.total, { global: 3, CHASEP: 1, MEJAB: 1, sin: 1 });
  assert.equal(y26.hasta, 2);
  assert.deepEqual(y26.tramo, y26.total);
  assert.equal(y25.tramoCompleto, true);    // ene y feb 2025 están: el tramo se puede comparar
  const hueco = Core.distribuidoresPorAnio({ '202502': [['b', 1, 0, 0]], '202601': [['a', 1, 0, 0]], '202602': [['a', 1, 0, 0]] }, clasif);
  assert.equal(hueco[0].tramoCompleto, false);   // falta ene 2025: comparar el tramo no sería parejo
});

test('por año con filtro de subterritorio', () => {
  const y = Core.distribuidoresPorAnio({ '202501': [['a', 1, 0, 0], ['b', 1, 0, 0]] }, clasif, { subs: ['HLC'] });
  assert.deepEqual(y[0].total, { global: 1, CHASEP: 1, MEJAB: 0, sin: 0 });
});

test('activos de un mes: los que compraron en ese mes o en los dos anteriores; si falta un mes, null', () => {
  assert.deepEqual([...Core.activosEn(MESES, '202511')].sort(), ['a', 'b', 'c', 'd']);
  assert.deepEqual([...Core.activosEn(MESES, '202511', 1)].sort(), ['a', 'd']);
  assert.equal(Core.activosEn(MESES, '202510'), null);
});

test('conteo por subterritorio (o por red) de un grupo de distribuidores', () => {
  assert.deepEqual(Core.conteoPorGrupo(new Set(['a', 'b', 'c', 'd', 'x']), clasif),
    { FORZA: 1, HLC: 1, MEJAB: 1, CYCLICO: 1, 'SIN CLASIFICAR': 1 });
  assert.deepEqual(Core.conteoPorGrupo(new Set(['a', 'b', 'c']), clasif, 'pr'), { CHASEP: 2, MEJAB: 1 });
});

test('mes en curso: con compra en el tramo y en el mismo tramo del año pasado (columnas del portal)', () => {
  const filas = [['a', 5, 0, 0, 0, 0, 0], ['b', 0, 0, 0, 3, 1, 0], ['c', 2, 0, 0, 1, 0, 0], ['d', -4, 0, 0, 0, 0, -1]];
  assert.deepEqual([...Core.conCompra(filas)].sort(), ['a', 'c']);
  assert.deepEqual([...Core.conCompra(filas, 'anterior')].sort(), ['b', 'c']);
});

test('histórico: quien ya no está en la hoja hereda subterritorio y red del primer patrocinador que sí está', () => {
  const portal = { distribuidores: {
    13588: { s: 'FORZA', pr: 'CHASEP', c: '13588', est: 'activo', n: 'ALEJANDRO' },
    v1: { pn: 'VIEJO', p: '13588' }, v2: { pn: 'MAS VIEJO', p: 'v1' }, h: { pn: 'HUERFANO', p: '' },
    sinS: { n: 'ACTIVO SIN SUB', est: 'activo', p: '13588' },
  } };
  const v2 = Core.clasificarHistorico('v2', null, portal);
  assert.equal(v2.st, 'FORZA'); assert.equal(v2.pr, 'CHASEP'); assert.equal(v2.bj, true); assert.equal(v2.nm, 'MAS VIEJO');
  assert.equal(Core.clasificarHistorico('h', null, portal).st, 'SIN CLASIFICAR');
  const s = Core.clasificarHistorico('sinS', null, portal);
  assert.equal(s.st, 'FORZA'); assert.equal(s.bj, false);   // sigue activo: solo toma el subterritorio
  assert.deepEqual(Core.clasificarHistorico('13588', null, portal), Core.clasificar('13588', null, portal));
});
