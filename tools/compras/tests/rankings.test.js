// Etapa 3: rankings (top/bottom N, quién subió o bajó), semáforos configurables y comparación contra el periodo anterior.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Core = require('../../../assets/compras/core.js');

const leer = p => JSON.parse(fs.readFileSync(path.join(__dirname, p), 'utf8'));
const SEMANAL = leer('fixtures/portal-semanal-2026-12-07.json');   // corte semanal, diciembre en curso
const cerca = (x, y, tol, msg) => assert.ok(Math.abs(x - y) <= (tol || 0.005), (msg || '') + ` ${x} vs ${y}`);
const it = (k, a, b) => ({ k, t: 'N' + k, a, b });

// ------------------------------------------------------------------ semáforo
test('semáforo: de fábrica azul desde 0 %, rojo por debajo de −10 %, plateado en medio', () => {
  assert.deepEqual(Core.SEMAFORO_BASE, { azul: 0, rojo: -10 });
  assert.equal(Core.semaforo(110, 100), 'azul');
  assert.equal(Core.semaforo(100, 100), 'azul');       // 0 % exacto ya es azul
  assert.equal(Core.semaforo(95, 100), 'plata');
  assert.equal(Core.semaforo(90, 100), 'plata');       // −10 % exacto todavía es plateado
  assert.equal(Core.semaforo(89.99, 100), 'rojo');
  assert.equal(Core.semaforo(0, 100), 'rojo');
});

test('semáforo: sin compras el año anterior no hay porcentaje → "sinbase" (nunca azul ni rojo inventado)', () => {
  assert.equal(Core.semaforo(500, 0), 'sinbase');
  assert.equal(Core.semaforo(0, 0), 'sinbase');
  assert.equal(Core.semaforo(500, 0.001), 'sinbase');
});

test('semáforo: los umbrales son configurables', () => {
  const cfg = { azul: 5, rojo: -20 };
  assert.equal(Core.semaforo(104, 100, cfg), 'plata');
  assert.equal(Core.semaforo(105, 100, cfg), 'azul');
  assert.equal(Core.semaforo(81, 100, cfg), 'plata');
  assert.equal(Core.semaforo(79, 100, cfg), 'rojo');
});

test('normalizarSemaforo: basura o vacío regresa a los de fábrica; texto numérico se acepta', () => {
  assert.deepEqual(Core.normalizarSemaforo(null), { azul: 0, rojo: -10 });
  assert.deepEqual(Core.normalizarSemaforo({ azul: 'x', rojo: undefined }), { azul: 0, rojo: -10 });
  assert.deepEqual(Core.normalizarSemaforo({ azul: '5', rojo: '-25.5' }), { azul: 5, rojo: -25.5 });
  assert.deepEqual(Core.normalizarSemaforo({ azul: '', rojo: '' }), { azul: 0, rojo: -10 });
});

test('normalizarSemaforo: el rojo nunca queda por encima del azul', () => {
  assert.deepEqual(Core.normalizarSemaforo({ azul: -5, rojo: 3 }), { azul: -5, rojo: -5 });
});

test('conteoSemaforo: cuenta cada color', () => {
  const filas = [it(1, 120, 100), it(2, 100, 100), it(3, 95, 100), it(4, 50, 100), it(5, 10, 0), it(6, 0, 0)];
  assert.deepEqual(Core.conteoSemaforo(filas), { azul: 2, plata: 1, rojo: 1, sinbase: 2 });
  assert.deepEqual(Core.conteoSemaforo(filas, { azul: 30, rojo: -60 }), { azul: 0, plata: 4, rojo: 0, sinbase: 2 });
});

test('filtrar: `sem` deja solo las filas de esos colores, con los umbrales dados', () => {
  const filas = [1, 2, 3, 4, 5].map((i, n) => ({ id: String(i), nm: 'D' + i, st: 'S', co: 'C', pr: 'CHASEP', a: [120, 95, 50, 10, 100][n], b: [100, 100, 100, 0, 100][n] }));
  assert.deepEqual(Core.filtrar(filas, { sem: ['rojo'] }).map(d => d.id), ['3']);
  assert.deepEqual(Core.filtrar(filas, { sem: ['rojo', 'sinbase'] }).map(d => d.id), ['3', '4']);
  assert.deepEqual(Core.filtrar(filas, { sem: ['azul'], semCfg: { azul: 10, rojo: -10 } }).map(d => d.id), ['1']);
  assert.equal(Core.filtrar(filas, { sem: [] }).length, 5);
  assert.deepEqual(Core.filtrar(filas, { red: 'CHASEP', sem: ['plata'] }).map(d => d.id), ['2']);
});

// ------------------------------------------------------------------ rankings
const LISTA = [it('A', 500, 400), it('B', 300, 600), it('C', 0, 200), it('D', 50, 10), it('E', 120, 0), it('F', 80, 80), it('G', -20, 0)];

test('ranking top: los N con más compras, de mayor a menor, con diferencia y porcentaje', () => {
  const r = Core.ranking(LISTA, { tipo: 'top', n: 3 });
  assert.deepEqual(r.map(x => x.k), ['A', 'B', 'E']);
  assert.equal(r[0].dif, 100);
  cerca(r[0].pct, 25);
  assert.equal(r[2].pct, null);            // sin base no hay porcentaje
});

test('ranking bottom: los N con menos compras ENTRE los que sí compraron (no lista los que están en cero)', () => {
  const r = Core.ranking(LISTA, { tipo: 'bottom', n: 3 });
  assert.deepEqual(r.map(x => x.k), ['D', 'F', 'E']);
});

test('ranking subieron en dólares: solo los que subieron, de mayor a menor diferencia', () => {
  const r = Core.ranking(LISTA, { tipo: 'subieron', n: 10, por: 'usd' });
  assert.deepEqual(r.map(x => x.k), ['E', 'A', 'D']);
  assert.deepEqual(r.map(x => x.dif), [120, 100, 40]);
});

test('ranking bajaron en dólares: solo los que bajaron, la caída más grande primero', () => {
  const r = Core.ranking(LISTA, { tipo: 'bajaron', n: 10, por: 'usd' });
  assert.deepEqual(r.map(x => x.k), ['B', 'C', 'G']);
  assert.deepEqual(r.map(x => x.dif), [-300, -200, -20]);
});

test('ranking en porcentaje: deja fuera a los que no tienen base (no se inventa un %)', () => {
  assert.deepEqual(Core.ranking(LISTA, { tipo: 'subieron', n: 10, por: 'pct' }).map(x => x.k), ['D', 'A']);
  assert.deepEqual(Core.ranking(LISTA, { tipo: 'bajaron', n: 10, por: 'pct' }).map(x => x.k), ['C', 'B']);
});

test('ranking: N acota la lista y no altera la lista original', () => {
  const copia = JSON.stringify(LISTA);
  assert.equal(Core.ranking(LISTA, { tipo: 'top', n: 2 }).length, 2);
  assert.equal(Core.ranking(LISTA, { tipo: 'top', n: 99 }).length, 7);
  assert.equal(JSON.stringify(LISTA), copia);
});

test('elementos: por distribuidor da una fila por distribuidor; por compañía suma sus distribuidores', () => {
  const filas = [
    { id: '1', nm: 'UNO', st: 'S1', co: 'C1', pr: 'CHASEP', suc: 'X', niv: 'N1', a: 100, b: 50 },
    { id: '2', nm: 'DOS', st: 'S1', co: 'C1', pr: 'CHASEP', suc: 'X', niv: 'N2', a: 40, b: 60 },
    { id: '3', nm: 'TRES', st: 'S2', co: 'C2', pr: 'MEJAB', suc: '', niv: '', a: 10, b: 0 },
  ];
  assert.deepEqual(Core.elementos(filas, 'ids').map(x => [x.k, x.t, x.a, x.b]), [['1', 'UNO', 100, 50], ['2', 'DOS', 40, 60], ['3', 'TRES', 10, 0]]);
  assert.deepEqual(Core.elementos(filas, 'cias').map(x => [x.k, x.t, x.a, x.b, x.n]), [['C1', 'C1', 140, 110, 2], ['C2', 'C2', 10, 0, 1]]);
  assert.deepEqual(Core.elementos(filas, 'sucs').map(x => x.k), ['X', Core.SIN_SUC]);
  assert.deepEqual(Core.elementos(filas, 'subs').map(x => [x.k, x.a]), [['S1', 140], ['S2', 10]]);
});

// ------------------------------------------------------------------ contra el periodo anterior
const LISTA_MESES = [
  { k: '202609', anio: 2026, mes: 9, parcial: false }, { k: '202610', anio: 2026, mes: 10, parcial: false },
  { k: '202611', anio: 2026, mes: 11, parcial: false }, { k: '202612', anio: 2026, mes: 12, parcial: true, al: '2026-12-07' },
];

test('periodoPrevio: de un mes, el mes anterior; de un rango seguido, el tramo anterior del mismo largo', () => {
  assert.deepEqual(Core.periodoPrevio(LISTA_MESES, ['202611']), ['202610']);
  const conAgosto = [{ k: '202608', anio: 2026, mes: 8, parcial: false }, ...LISTA_MESES];
  assert.deepEqual(Core.periodoPrevio(conAgosto, ['202611', '202610']), ['202608', '202609']);   // el orden de entrada no importa
  assert.equal(Core.periodoPrevio(LISTA_MESES, ['202611', '202610']), null);                     // falta agosto
});

test('periodoPrevio: null si no hay meses anteriores suficientes, si los meses no van seguidos o si incluye el mes en curso', () => {
  assert.equal(Core.periodoPrevio(LISTA_MESES, ['202609']), null);                 // no hay agosto en el corte
  assert.equal(Core.periodoPrevio(LISTA_MESES, ['202609', '202611']), null);       // no van seguidos
  assert.equal(Core.periodoPrevio(LISTA_MESES, ['202612']), null);                 // mes en curso: no es comparable
  assert.equal(Core.periodoPrevio(LISTA_MESES, []), null);
  const larga = [{ k: '202512', anio: 2025, mes: 12, parcial: false }, { k: '202601', anio: 2026, mes: 1, parcial: false },
                 { k: '202602', anio: 2026, mes: 2, parcial: false }, { k: '202603', anio: 2026, mes: 3, parcial: false }];
  assert.deepEqual(Core.periodoPrevio(larga, ['202602', '202603']), ['202512', '202601']);   // cruza el año
  assert.deepEqual(Core.periodoPrevio(larga, ['202601']), ['202512']);
});

test('contraAnterior: la base pasa a ser el periodo anterior, distribuidor por distribuidor', () => {
  const actual = { periodo: 'nov 2026', periodo_comparativo: 'nov 2025', fuente: 'F', generado: '2026-12-01', conceptos: { MP: 'x', M: 'y' }, dist: [
    { id: '1', nm: 'UNO', st: 'S', co: 'C', pr: 'CHASEP', ld: true, bj: false, nv: false, a: 100, b: 70, am: 90, bm: 60 },
    { id: '2', nm: 'DOS', st: 'S', co: 'C', pr: 'CHASEP', ld: false, bj: false, nv: true, a: 30, b: 0, am: 30, bm: 0 },
  ] };
  const previo = { periodo: 'oct 2026', periodo_comparativo: 'oct 2025', dist: [
    { id: '1', nm: 'UNO', st: 'S', co: 'C', pr: 'CHASEP', ld: true, bj: false, nv: false, a: 80, b: 75, am: 70, bm: 65 },
    { id: '3', nm: 'TRES', st: 'S', co: 'C', pr: 'CHASEP', ld: false, bj: true, nv: false, a: 55, b: 10, am: 50, bm: 10 },
  ] };
  const r = Core.contraAnterior(actual, previo);
  assert.equal(r.periodo, 'nov 2026');
  assert.equal(r.periodo_comparativo, 'oct 2026');
  assert.equal(r.contra, 'anterior');
  const por = Object.fromEntries(r.dist.map(d => [d.id, d]));
  assert.deepEqual([por['1'].a, por['1'].b, por['1'].am, por['1'].bm], [100, 80, 90, 70]);
  assert.deepEqual([por['2'].a, por['2'].b], [30, 0]);
  assert.deepEqual([por['3'].a, por['3'].b, por['3'].am, por['3'].bm, por['3'].bj], [0, 55, 0, 50, true]);   // compró antes y ahora no
  assert.equal(por['2'].nv, true);
  assert.deepEqual(r.dist.map(d => d.id), ['1', '2', '3']);    // sigue ordenado por compras actuales
  assert.equal(actual.dist[0].b, 70);                          // no toca el original
});

test('real: noviembre contra octubre (corte del 7-dic) — la base es exactamente el total de octubre', () => {
  const lista = Core.mesesDisponibles(SEMANAL);
  const prev = Core.periodoPrevio(lista, ['202611']);
  assert.deepEqual(prev, ['202610']);
  const nov = Core.periodoPortal(SEMANAL, { tipo: 'meses', meses: ['202611'] }, null);
  const oct = Core.periodoPortal(SEMANAL, { tipo: 'meses', meses: prev }, null);
  const r = Core.contraAnterior(nov, oct);
  const chasep = d => d.pr === 'CHASEP';
  cerca(r.dist.filter(chasep).reduce((s, d) => s + d.a, 0), 234495.69, 0.01);
  cerca(r.dist.filter(chasep).reduce((s, d) => s + d.b, 0), oct.dist.filter(chasep).reduce((s, d) => s + d.a, 0), 0.01);
  cerca(r.dist.reduce((s, d) => s + d.b, 0), oct.dist.reduce((s, d) => s + d.a, 0), 0.01);
  assert.equal(r.periodo_comparativo, 'oct 2026');
});
