// La semana de un corte (CHASEP interno): ese corte menos el corte anterior del historial, y cuándo NO se puede
// armar porque falta un corte de en medio. Una semana con hueco no se calcula: la página dice "Sin datos" y avisa.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

// El historial real al 8-dic-2026: faltan el cierre de octubre (1-nov) y el corte del 16-nov
const HISTORIAL = [
  { fecha: '2026-12-07', tipo: 'semanal' }, { fecha: '2026-12-01', tipo: 'cierre' }, { fecha: '2026-11-26', tipo: 'semanal' },
  { fecha: '2026-11-08', tipo: 'semanal' }, { fecha: '2026-11-03', tipo: 'semanal' }, { fecha: '2026-10-26', tipo: 'semanal' },
];
const S = fecha => Core.semanaDelCorte(HISTORIAL, fecha);

test('semanaDelCorte: corte semanal después de un cierre = corte menos cierre', () => {
  const s = S('2026-12-07');
  assert.deepEqual([s.actual, s.anterior, s.dias, s.falta, s.motivo], ['2026-12-07', '2026-12-01', 6, '', '']);
  assert.equal(s.etq, '1 dic → 7 dic 2026 (6 días)');
});

test('semanaDelCorte: el cierre de mes menos el último corte semanal de ese mes', () => {
  const s = S('2026-12-01');
  assert.deepEqual([s.anterior, s.dias, s.falta], ['2026-11-26', 5, '']);
});

test('semanaDelCorte: dos cortes en la misma semana de calendario también son una semana válida', () => {
  const s = S('2026-11-08');
  assert.deepEqual([s.anterior, s.dias, s.falta], ['2026-11-03', 5, '']);
});

test('semanaDelCorte: si entre los dos cortes falta un corte semanal, se marca el hueco (falta el del 16-nov)', () => {
  const s = S('2026-11-26');
  assert.equal(s.falta, 'hueco');
  assert.deepEqual([s.anterior, s.dias], ['2026-11-08', 18]);
  assert.match(s.motivo, /8 nov 2026/);
  assert.match(s.motivo, /18 días/);
});

test('semanaDelCorte: de un mes a otro sin el cierre de en medio, falta el cierre (octubre)', () => {
  const s = S('2026-11-03');
  assert.equal(s.falta, 'cierre');
  assert.equal(s.anterior, '2026-10-26');
  assert.match(s.motivo, /cierre de oct 2026/);
});

test('semanaDelCorte: el corte más viejo del historial no tiene anterior', () => {
  const s = S('2026-10-26');
  assert.equal(s.falta, 'sin_anterior');
  assert.equal(s.anterior, '');
  assert.match(s.motivo, /26 oct 2026/);
});

test('semanaDelCorte: un corte que no está en el historial no se inventa', () => {
  assert.equal(S('2026-12-08').falta, 'no_esta');
  assert.equal(Core.semanaDelCorte(null, '2026-12-07').falta, 'no_esta');
  assert.equal(Core.semanaDelCorte(HISTORIAL, 'ayer').falta, 'no_esta');
});

test('semanaDelCorte: hay hueco cuando una semana de lunes a domingo se quedó sin corte Y pasaron más de 10 días', () => {
  const de = (a, b) => { const s = Core.semanaDelCorte([{ fecha: a, tipo: 'semanal' }, { fecha: b, tipo: 'semanal' }], b); return [s.dias, s.falta]; };
  // lunes 2 → sábado 14 (el corte llegó tarde): 12 días, semanas seguidas
  assert.deepEqual(de('2026-03-02', '2026-03-14'), [12, '']);
  // jueves 5 → lunes 16: 11 días y la semana del 9 al 15 se quedó sin corte
  assert.deepEqual(de('2026-03-05', '2026-03-16'), [11, 'hueco']);
});

test('semanaDelCorte: el corte del domingo y el del lunes de la semana siguiente son cortes seguidos (no falta ninguno)', () => {
  // Pasó de verdad: el corte semanal salía el domingo en la noche (8-nov) y el siguiente salió el lunes 16-nov
  const real = [...HISTORIAL, { fecha: '2026-11-16', tipo: 'semanal' }];
  const s = Core.semanaDelCorte(real, '2026-11-16');
  assert.deepEqual([s.anterior, s.dias, s.falta], ['2026-11-08', 8, '']);
  assert.equal(s.etq, '8 nov → 16 nov 2026 (8 días)');
  // y con el del 16 ya en el historial, la semana del 26-nov también se arma
  assert.deepEqual([Core.semanaDelCorte(real, '2026-11-26').anterior, Core.semanaDelCorte(real, '2026-11-26').falta], ['2026-11-16', '']);
  // sábado 7 → lunes 16 (9 días): un corte que llegó dos días tarde, no un corte que falta
  const tarde = [{ fecha: '2026-03-07', tipo: 'semanal' }, { fecha: '2026-03-16', tipo: 'semanal' }];
  assert.deepEqual([Core.semanaDelCorte(tarde, '2026-03-16').dias, Core.semanaDelCorte(tarde, '2026-03-16').falta], [9, '']);
});

test('semanaDelCorte: el cambio de año pasa por el cierre de diciembre', () => {
  const con = [{ fecha: '2026-12-28', tipo: 'semanal' }, { fecha: '2027-01-01', tipo: 'cierre' }, { fecha: '2027-01-04', tipo: 'semanal' }];
  assert.deepEqual([Core.semanaDelCorte(con, '2027-01-01').anterior, Core.semanaDelCorte(con, '2027-01-01').falta], ['2026-12-28', '']);
  assert.deepEqual([Core.semanaDelCorte(con, '2027-01-04').anterior, Core.semanaDelCorte(con, '2027-01-04').falta], ['2027-01-01', '']);
  assert.equal(Core.semanaDelCorte(con, '2027-01-04').etq, '1 ene → 4 ene 2027 (3 días)');
  const sin = [con[0], con[2]];
  const s = Core.semanaDelCorte(sin, '2027-01-04');
  assert.equal(s.falta, 'cierre');
  assert.match(s.motivo, /cierre de dic 2026/);
  assert.equal(s.etq, '28 dic 2026 → 4 ene 2027 (7 días)');
});

test('semanaDelCorte: el orden del historial, las fechas repetidas y la basura no cambian el resultado', () => {
  const revuelto = [HISTORIAL[3], null, { fecha: 'x' }, HISTORIAL[0], HISTORIAL[1], { ...HISTORIAL[1] }, HISTORIAL[5], HISTORIAL[2], HISTORIAL[4], {}];
  for (const h of HISTORIAL) assert.deepEqual(Core.semanaDelCorte(revuelto, h.fecha), S(h.fecha));
});

test('semanaDelCorte: la semana anterior se arma igual, con el corte anterior como punto de partida', () => {
  // semana del 7-dic: 1-dic → 7-dic; su semana anterior es la del cierre: 26-nov → 1-dic
  const previa = S(S('2026-12-07').anterior);
  assert.deepEqual([previa.actual, previa.anterior, previa.falta], ['2026-12-01', '2026-11-26', '']);
  // la semana anterior a la del cierre tiene hueco: no sirve de base
  assert.equal(S(previa.anterior).falta, 'hueco');
});

test('semanaDelCorte no cambia a semanas(): Compras sigue viendo todos los pares del historial', () => {
  assert.equal(Core.semanas(HISTORIAL).length, 5);
  assert.equal(Core.semanas(HISTORIAL)[2].etq, '8 nov → 26 nov 2026 (18 días)');
});
