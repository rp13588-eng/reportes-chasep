// Pruebas de la lógica del dashboard de Compras (assets/compras/core.js).
// Correr:  node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const C = require('../../../assets/compras/core.js');

const RAIZ = path.join(__dirname, '..', '..', '..');
const fila = (id, st, pr, a, b, extra = {}) => ({
  id, nm: 'DIST ' + id, st, co: 'CIA ' + st, pr, ld: false, bj: false, nv: false, a, b, suc: '', niv: '', ...extra,
});
const FILAS = [
  fila('1', 'FORZA', 'CHASEP', 100, 80, { suc: 'BOULEVARES', niv: 'PNL', co: 'CIA A' }),
  fila('2', 'DAMARO', 'CHASEP', 50, 100, { suc: 'SANTA FE', niv: 'DJ', co: 'CIA B' }),
  fila('3', 'HEALTHY', 'CHASEP', 30, 0, { suc: 'SANTA FE', niv: 'N3', co: 'CIA C', nv: true }),
  fila('4', 'MEJAB', 'MEJAB', 70, 70, { suc: 'GUSTAVO BAZ', niv: 'PNL', co: 'CIA D' }),
  fila('5', 'CYCLICO', 'MEJAB', 20, 40, { suc: 'SANTA FE', niv: 'BLUE', co: 'CIA E' }),
  fila('6', 'JONPHILIP', 'MEJAB', 0, 10, { co: 'CIA F', bj: true }),
  fila('7', 'SIN CLASIFICAR', 'SIN CLASIFICAR', 5, 0, { co: 'SIN CLASIFICAR' }),
];
const ids = rows => rows.map(d => d.id).join(',');

test('red CHASEP Global (sin filtro) deja todas las filas, también las sin clasificar', () => {
  assert.equal(ids(C.filtrar(FILAS, {})), '1,2,3,4,5,6,7');
});

test('red CHASEP incluye Healthy y deja fuera MEJAB, Cyclico y Jonphilip', () => {
  assert.equal(ids(C.filtrar(FILAS, { red: 'CHASEP' })), '1,2,3');
});

test('red MEJAB = MEJAB + Cyclico + Jonphilip', () => {
  assert.equal(ids(C.filtrar(FILAS, { red: 'MEJAB' })), '4,5,6');
});

test('varios subterritorios se suman (unión)', () => {
  assert.equal(ids(C.filtrar(FILAS, { subs: ['FORZA', 'DAMARO'] })), '1,2');
});

test('filtros de distinta dimensión se combinan (intersección)', () => {
  assert.equal(ids(C.filtrar(FILAS, { red: 'CHASEP', sucs: ['SANTA FE'], nivs: ['DJ', 'N3'] })), '2,3');
});

test('varias compañías y varios distribuidores elegidos a mano', () => {
  assert.equal(ids(C.filtrar(FILAS, { cias: ['CIA A', 'CIA D'] })), '1,4');
  assert.equal(ids(C.filtrar(FILAS, { ids: ['2', '5'] })), '2,5');
});

test('quien no tiene sucursal o nivel se filtra con "SIN SUCURSAL" / "SIN NIVEL"', () => {
  assert.equal(ids(C.filtrar(FILAS, { sucs: [C.SIN_SUC] })), '6,7');
  assert.equal(ids(C.filtrar(FILAS, { nivs: [C.SIN_NIV] })), '6,7');
});

test('estado conserva las reglas del dashboard actual', () => {
  assert.equal(ids(C.filtrar(FILAS, { estado: 'baja' })), '6');
  assert.equal(ids(C.filtrar(FILAS, { estado: 'vigentes' })), '1,2,3,4,5,7');
  assert.equal(ids(C.filtrar(FILAS, { estado: 'con_actividad' })), '1,2,3,4,5,7');
  assert.equal(ids(C.filtrar(FILAS, { estado: 'nuevo' })), '3');
  const sinMov = [...FILAS, fila('8', 'FORZA', 'CHASEP', 0, 5)];
  assert.equal(ids(C.filtrar(sinMov, { estado: 'sin_actividad' })), '8');
});

test('buscar por nombre o por número', () => {
  assert.equal(ids(C.filtrar(FILAS, { buscar: 'dist 4' })), '4');
  assert.equal(ids(C.filtrar(FILAS, { buscar: '5' })), '5');
});

test('totales suma actual y anterior y da la variación; sin base no hay porcentaje', () => {
  const t = C.totales(C.filtrar(FILAS, { subs: ['FORZA', 'DAMARO'] }));
  assert.deepEqual([t.a, t.b, t.n], [150, 180, 2]);
  assert.ok(Math.abs(t.varPct - (150 - 180) / 180 * 100) < 1e-9);
  assert.equal(C.totales(C.filtrar(FILAS, { ids: ['3'] })).varPct, null);
});

test('enriquecer toma sucursal y nivel de la hoja, luego del portal, y no toca montos', () => {
  const corte = [{ id: '1', a: 10, b: 5, nv: true }, { id: '2', a: 1, b: 2, nv: false }, { id: '3', a: 0, b: 0, nv: false }];
  const hoja = { distribuidores: { 1: { suc: 'BOULEVARES', nv: 'PNL', sp: '9' } } };
  const portal = { distribuidores: { 1: { suc: 'OTRA', nv: 'DJ' }, 2: { suc: 'SANTA FE', nv: '' } } };
  const r = C.enriquecer(corte, hoja, portal);
  assert.deepEqual(r.map(d => [d.suc, d.niv]), [['BOULEVARES', 'PNL'], ['SANTA FE', ''], ['', '']]);
  assert.deepEqual(r.map(d => [d.a, d.b, d.nv]), [[10, 5, true], [1, 2, false], [0, 0, false]]);
  assert.equal(corte[0].suc, undefined, 'no modifica el corte original');
});

test('opciones de una dimensión dependen solo de los filtros de arriba (red > sub > compañía > sucursal > nivel > distribuidor)', () => {
  const f = { red: 'CHASEP', subs: ['FORZA'], cias: ['CIA A'] };
  assert.deepEqual(C.opciones(FILAS, f, 'subs').map(o => o.v), ['DAMARO', 'FORZA', 'HEALTHY']);
  assert.deepEqual(C.opciones(FILAS, f, 'cias').map(o => o.v), ['CIA A']);
  assert.deepEqual(C.opciones(FILAS, { red: 'MEJAB' }, 'sucs').map(o => o.v), ['GUSTAVO BAZ', 'SANTA FE', C.SIN_SUC]);
});

test('opciones de sucursal no se achican por el nivel elegido, y las de distribuidor sí por todo lo demás', () => {
  const f = { red: 'CHASEP', nivs: ['DJ'] };
  assert.deepEqual(C.opciones(FILAS, f, 'sucs').map(o => o.v), ['BOULEVARES', 'SANTA FE']);
  assert.deepEqual(C.opciones(FILAS, f, 'ids').map(o => [o.v, o.t]), [['2', 'DIST 2']]);
});

test('podar quita de la selección lo que ya no existe con los filtros de arriba', () => {
  const f = C.podar(FILAS, { red: 'MEJAB', subs: ['FORZA', 'CYCLICO'], cias: ['CIA A', 'CIA E'], ids: ['1', '5'], sucs: [], nivs: [] });
  assert.deepEqual([f.subs, f.cias, f.ids], [['CYCLICO'], ['CIA E'], ['5']]);
});

test('opciones de nivel salen en orden de rango, no alfabético', () => {
  assert.deepEqual(C.opciones(FILAS, {}, 'nivs').map(o => o.v), ['PNL', 'BLUE', 'N3', 'DJ', C.SIN_NIV]);
});

test('agrupar suma por dimensión y ordena por compras actuales', () => {
  const g = C.agrupar(C.filtrar(FILAS, { red: 'CHASEP' }), 'sucs');
  assert.deepEqual(g.map(x => [x.k, x.a, x.b]), [['BOULEVARES', 100, 80], ['SANTA FE', 80, 100]]);
});

test('la selección de 2 o más se puede ver como un solo grupo junto a los demás', () => {
  const f = { red: 'CHASEP', subs: ['FORZA', 'DAMARO'] };
  const g = C.agruparConGrupo(FILAS, f, 'subs');
  assert.deepEqual(g.map(x => [x.k, x.a, x.b, !!x.grupo]), [['FORZA + DAMARO', 150, 180, true], ['HEALTHY', 30, 0, false]]);
});

test('etiqueta del grupo: nombres unidos, y "+ N más" cuando son muchos', () => {
  assert.equal(C.etiquetaGrupo(['FORZA', 'DAMARO']), 'FORZA + DAMARO');
  assert.equal(C.etiquetaGrupo(['A', 'B', 'C', 'D', 'E']), 'A + B + C + 2 más');
  assert.equal(C.etiquetaGrupo(['SOLO']), 'SOLO');
});

test('grupoActivo dice qué dimensión tiene 2 o más elegidos', () => {
  assert.deepEqual(C.grupoActivo({ subs: ['FORZA', 'DAMARO'] }), { dim: 'subs', valores: ['FORZA', 'DAMARO'] });
  assert.equal(C.grupoActivo({ subs: ['FORZA'] }), null);
  assert.deepEqual(C.grupoActivo({ subs: ['FORZA'], ids: ['1', '2', '4'] }), { dim: 'ids', valores: ['1', '2', '4'] });
});

test('corte real 2026-11: Global no pierde filas y CHASEP + MEJAB = Global', () => {
  const corte = JSON.parse(fs.readFileSync(path.join(RAIZ, 'data/compras/2026-11.json'), 'utf8'));
  const filas = C.enriquecer(corte.dist, null, null);
  const g = C.totales(C.filtrar(filas, {}));
  const ch = C.totales(C.filtrar(filas, { red: 'CHASEP' }));
  const mj = C.totales(C.filtrar(filas, { red: 'MEJAB' }));
  assert.equal(g.a.toFixed(2), '3597133.02');
  assert.equal(g.b.toFixed(2), '3752427.74');
  assert.equal((ch.a + mj.a).toFixed(2), g.a.toFixed(2));
  assert.equal(g.n, 206);
});
