// Etapa 2: periodos leídos del corte del portal (semana, mes, varios meses, rango, año a la fecha).
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Core = require('../../../assets/compras/core.js');

const leer = p => JSON.parse(fs.readFileSync(path.join(__dirname, p), 'utf8'));
const CIERRE = leer('fixtures/portal-cierre-2026-12-01.json');     // cierre de noviembre
const SEMANAL = leer('fixtures/portal-semanal-2026-12-07.json');   // corte semanal, diciembre en curso
const OFICIAL = leer('../../../data/compras/2026-11.json');        // corte ene-nov publicado por la tarea
const cerca = (x, y, tol, msg) => assert.ok(Math.abs(x - y) <= (tol || 0.005), (msg || '') + ` ${x} vs ${y}`);
const suma = (filas, pr) => filas.filter(d => !pr || d.pr === pr).reduce((s, d) => s + d.a, 0);
const sumaB = (filas, pr) => filas.filter(d => !pr || d.pr === pr).reduce((s, d) => s + d.b, 0);

// ---- portal sintético: 2 meses cerrados + mes en curso
const fila = (id, M, P, pM, pP) => [id, M, P, 0, pM, pP, 0];
function portalMini() {
  return {
    fecha_corte: '2026-03-09', tipo_corte: 'semanal',
    compras: {
      meses: {
        '202601': [fila('1', 100, 10, 80, 8), fila('2', 50, 5, 0, 0)],
        '202602': [fila('1', 200, 20, 90, 9), fila('3', 30, 3, 40, 4)],
      },
      MTD: { periodo: 'CURRENT', totales: { M: 7, P: 1, pM: 5, pP: 0 }, filas: [fila('1', 7, 1, 5, 0)] },
      YTD: {
        periodo: 'CURRENT', totales: { M: 387, P: 39, pM: 215, pP: 21 },
        filas: [fila('1', 307, 31, 175, 17), fila('2', 50, 5, 0, 0), fila('3', 30, 3, 40, 4), fila('9', 0, 0, 0, 0)],
      },
    },
    distribuidores: {
      '13588': { p: '', pn: 'RAIZ', n: 'RAIZ', s: 'FORZA', c: '13588', pr: 'CHASEP', est: 'activo' },
      '1': { p: '13588', pn: 'UNO PORTAL', n: 'UNO', s: 'FORZA', c: '1', pr: 'CHASEP', nv: 'N1', suc: 'BOULEVARES', est: 'activo' },
      '2': { p: '1', pn: 'DOS', n: 'DOS', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'activo' },
      '3': { p: '29365', pn: 'TRES', n: 'TRES', s: 'MEJAB', c: '3', pr: 'MEJAB', est: 'baja' },
      '4': { p: '1', pn: 'CUATRO', n: 'CUATRO', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'activo' },
      '9': { p: '1', pn: 'NUEVE', n: 'NUEVE', s: 'FORZA', c: '1', pr: 'CHASEP', est: 'baja' },
    },
    companias: { '1': { nombre: 'UNO', s: 'FORZA' }, '3': { nombre: 'TRES', s: 'MEJAB' }, '13588': { nombre: 'RAIZ', s: 'FORZA' } },
  };
}

// ---------------------------------------------------------------- clasificación
test('clasificar: la hoja oficial manda sobre la estructura del portal', () => {
  const hoja = { distribuidores: { '2': { n: 'DOS', s: 'DAMARO', pr: 'CHASEP', c: '2', est: 'activo' } }, companias: { '2': { nombre: 'DOS', s: 'DAMARO' } } };
  const c = Core.clasificar('2', hoja, portalMini());
  assert.equal(c.st, 'DAMARO');
  assert.equal(c.co, 'DOS');
  assert.equal(c.ld, true);
  assert.equal(c.bj, false);
});

test('clasificar: sin hoja usa el portal; el nombre es el del portal', () => {
  const c = Core.clasificar('1', null, portalMini());
  assert.deepEqual([c.nm, c.st, c.co, c.pr, c.ld, c.bj], ['UNO PORTAL', 'FORZA', 'UNO', 'CHASEP', true, false]);
});

test('clasificar: una baja no es líder y se marca como baja', () => {
  const c = Core.clasificar('3', null, portalMini());
  assert.equal(c.bj, true);
  assert.equal(c.ld, false);
  assert.equal(c.pr, 'MEJAB');
});

test('clasificar: quien no está en ninguna estructura queda SIN CLASIFICAR', () => {
  const c = Core.clasificar('777', null, portalMini());
  assert.deepEqual([c.st, c.co, c.pr, c.nm], ['SIN CLASIFICAR', 'SIN CLASIFICAR', 'SIN CLASIFICAR', '777']);
});

test('clasificar: sin premier en la estructura, sube por los patrocinadores hasta la raíz', () => {
  const p = portalMini();
  delete p.distribuidores['2'].pr;
  assert.equal(Core.clasificar('2', null, p).pr, 'CHASEP');
});

// ---------------------------------------------------------------- meses disponibles
test('mesesDisponibles: meses cerrados y el mes en curso marcado como parcial', () => {
  const m = Core.mesesDisponibles(portalMini());
  assert.deepEqual(m.map(x => x.k), ['202601', '202602', '202603']);
  assert.deepEqual(m.map(x => !!x.parcial), [false, false, true]);
});

test('mesesDisponibles: en un corte de cierre el mes del corte ya está cerrado', () => {
  const m = Core.mesesDisponibles(CIERRE);
  const ult = m[m.length - 1];
  assert.equal(ult.k, '202611');
  assert.equal(!!ult.parcial, false);
});

test('mesesDisponibles: corte semanal real = ene a nov cerrados + diciembre parcial', () => {
  const m = Core.mesesDisponibles(SEMANAL);
  assert.equal(m.length, 12);
  assert.deepEqual([m[10].k, !!m[10].parcial, m[11].k, !!m[11].parcial], ['202611', false, '202612', true]);
});

test('rangoMeses: de mes a mes, inclusive y en orden aunque se elijan al revés', () => {
  const m = Core.mesesDisponibles(portalMini());
  assert.deepEqual(Core.rangoMeses(m, '202603', '202601'), ['202601', '202602', '202603']);
  assert.deepEqual(Core.rangoMeses(m, '202602', '202602'), ['202602']);
});

test('etiquetaMeses: un mes, tramo seguido, meses salteados y mes parcial', () => {
  const m = Core.mesesDisponibles(SEMANAL);
  assert.equal(Core.etiquetaMeses(m, ['202611']), 'nov 2026');
  assert.equal(Core.etiquetaMeses(m, ['202601', '202602', '202603']), 'ene-mar 2026');
  assert.equal(Core.etiquetaMeses(m, ['202601', '202603']), 'ene + mar 2026');
  assert.equal(Core.etiquetaMeses(m, ['202611', '202612']), 'nov-dic 2026 (al 7 dic)');
  assert.equal(Core.etiquetaMeses(m, ['202611'], -1), 'nov 2025');
});

// ---------------------------------------------------------------- periodos
test('mes: un mes cerrado trae sus montos tal cual (mercancía + premiums y solo mercancía)', () => {
  const r = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202602'] }, null);
  const uno = r.dist.find(d => d.id === '1');
  assert.deepEqual([uno.a, uno.am, uno.b, uno.bm], [220, 200, 99, 90]);
  assert.equal(r.periodo, 'feb 2026');
  assert.equal(r.periodo_comparativo, 'feb 2025');
  assert.ok(r.conceptos);
});

test('varios meses: la suma de los meses elegidos es la suma de cada uno', () => {
  const r = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202601', '202602', '202603'] }, null);
  const uno = r.dist.find(d => d.id === '1');
  assert.deepEqual([uno.a, uno.b], [338, 192]);
  assert.equal(r.periodo, 'ene-mar 2026 (al 9 mar)');
});

test('vigentes sin compras en el periodo aparecen en cero; una baja en cero no aparece', () => {
  const r = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202601'] }, null);
  const cuatro = r.dist.find(d => d.id === '4');
  assert.deepEqual([cuatro.a, cuatro.b, cuatro.bj], [0, 0, false]);
  assert.equal(r.dist.find(d => d.id === '3'), undefined);   // baja, sin compras en enero
  assert.equal(r.dist.find(d => d.id === '9'), undefined);
});

test('nuevo: se decide con el año a la fecha, no con el periodo elegido', () => {
  const r = Core.periodoPortal(portalMini(), { tipo: 'meses', meses: ['202603'] }, null);
  assert.equal(r.dist.find(d => d.id === '1').nv, false);   // compró el año pasado
  assert.equal(r.dist.find(d => d.id === '2').nv, true);    // año pasado en cero
});

test('año a la fecha: usa las filas YTD del portal, no la suma de meses', () => {
  const p = portalMini();
  p.compras.YTD.filas[0] = fila('1', 300, 31, 175, 17);   // el portal reexpresó el acumulado
  const r = Core.periodoPortal(p, { tipo: 'ytd' }, null);
  assert.equal(r.dist.find(d => d.id === '1').a, 331);
  assert.equal(r.periodo, 'ene-mar 2026 (al 9 mar)');
  assert.equal(r.periodo_comparativo, 'ene-mar 2025 (al 9 mar)');
});

test('semana: corte menos corte anterior, distribuidor por distribuidor', () => {
  const ant = portalMini();
  ant.fecha_corte = '2026-03-02';
  ant.compras.YTD.filas = [fila('1', 300, 30, 170, 17), fila('3', 30, 3, 40, 4)];
  const r = Core.periodoPortal(portalMini(), { tipo: 'semana' }, null, ant);
  const uno = r.dist.find(d => d.id === '1'), dos = r.dist.find(d => d.id === '2');
  assert.deepEqual([uno.a, uno.am, uno.b, uno.bm], [8, 7, 5, 5]);
  assert.deepEqual([dos.a, dos.b], [55, 0]);                // no estaba en el corte anterior
  assert.equal(r.periodo, '2 mar → 9 mar 2026');
  assert.equal(r.periodo_comparativo, 'mismas fechas de 2025');
});

test('semana: sin corte anterior del mismo año no se inventa nada', () => {
  const ant = portalMini();
  ant.fecha_corte = '2025-12-22';
  const r = Core.periodoPortal(portalMini(), { tipo: 'semana' }, null, ant);
  assert.ok(r.error);
  assert.equal(r.dist, undefined);
});

test('semana: tras el cierre de diciembre, la primera semana es el acumulado del año nuevo', () => {
  const ant = portalMini();
  ant.fecha_corte = '2026-01-01'; ant.tipo_corte = 'cierre';
  ant.compras.YTD.periodo = '202512';
  const act = portalMini();
  act.fecha_corte = '2026-01-05';
  const r = Core.periodoPortal(act, { tipo: 'semana' }, null, ant);
  assert.equal(r.error, undefined);
  assert.equal(r.dist.find(d => d.id === '1').a, 338);
});

test('semanas: pares de cortes consecutivos, el más reciente primero, con sus días', () => {
  const s = Core.semanas([{ fecha: '2026-11-26' }, { fecha: '2026-12-07' }, { fecha: '2026-12-01' }]);
  assert.deepEqual(s.map(x => [x.anterior, x.actual, x.dias]), [['2026-12-01', '2026-12-07', 6], ['2026-11-26', '2026-12-01', 5]]);
  assert.equal(s[0].etq, '1 dic → 7 dic 2026 (6 días)');
});

// ---------------------------------------------------------------- validación contra los totales del portal
test('validarPortal: sin avisos cuando las filas cuadran con los totales', () => {
  assert.deepEqual(Core.validarPortal(portalMini()), []);
  assert.deepEqual(Core.validarPortal(SEMANAL), []);
  assert.deepEqual(Core.validarPortal(CIERRE), []);
});

test('validarPortal: avisa si la suma de distribuidores no cuadra con el total del portal', () => {
  const p = portalMini();
  p.compras.YTD.totales.M += 50;
  const av = Core.validarPortal(p);
  assert.equal(av.length, 1);
  assert.match(av[0], /año a la fecha/i);
});

test('validarPortal: avisa si meses cerrados + mes en curso no dan el año a la fecha', () => {
  const p = portalMini();
  p.compras.meses['202601'].push(fila('2', 500, 0, 0, 0));
  assert.ok(Core.validarPortal(p).some(a => /meses cerrados/i.test(a)));
});

// ---------------------------------------------------------------- cortes reales
test('real: el año a la fecha del cierre de noviembre es idéntico al corte oficial 2026-11', () => {
  const r = Core.periodoPortal(CIERRE, { tipo: 'ytd' }, null);
  assert.equal(r.dist.length, OFICIAL.dist.length);
  const mio = new Map(r.dist.map(d => [d.id, d]));
  for (const o of OFICIAL.dist) {
    const d = mio.get(o.id);
    assert.ok(d, 'falta ' + o.id);
    for (const k of ['nm', 'st', 'co', 'pr', 'ld', 'bj', 'nv']) assert.equal(d[k], o[k], `${o.id}.${k}`);
    for (const k of ['a', 'b', 'am', 'bm']) cerca(d[k], o[k], 0.006, `${o.id}.${k}`);
  }
  assert.equal(r.periodo, 'ene-nov 2026');
  assert.equal(r.periodo_comparativo, 'ene-nov 2025');
});

test('real: noviembre 2026 (mes cerrado) — CHASEP sin MEJAB cuadra con el portal y con HyCite', () => {
  for (const [corte, sel] of [[CIERRE, ['202611']], [SEMANAL, ['202611']]]) {
    const r = Core.periodoPortal(corte, { tipo: 'meses', meses: sel }, null);
    cerca(suma(r.dist, 'CHASEP'), 234495.69, 0.01, 'CHASEP nov 2026');   // HyCite 13588: 234,496
    cerca(sumaB(r.dist, 'CHASEP'), 239791.42, 0.01, 'CHASEP nov 2025');  // HyCite 13588: 239,791
    cerca(suma(r.dist, 'MEJAB'), 87594.61, 0.01, 'MEJAB nov 2026');      // HyCite 29365: 87,595
    cerca(suma(r.dist), 322090.30, 0.01, 'Global nov 2026');
    assert.equal(r.periodo, 'nov 2026');
  }
});

test('real: semana 1 → 7 dic = año a la fecha del 7 dic menos el del cierre', () => {
  const r = Core.periodoPortal(SEMANAL, { tipo: 'semana' }, null, CIERRE);
  const tA = SEMANAL.compras.YTD.totales, tB = CIERRE.compras.YTD.totales;
  cerca(suma(r.dist), (tA.M + tA.P) - (tB.M + tB.P), 1, 'semana actual');
  cerca(sumaB(r.dist), (tA.pM + tA.pP) - (tB.pM + tB.pP), 1, 'semana año anterior');
  assert.equal(r.periodo, '1 dic → 7 dic 2026');
});

test('real: ene a dic (rango completo) suma lo mismo que el año a la fecha del portal', () => {
  const m = Core.mesesDisponibles(SEMANAL);
  const r = Core.periodoPortal(SEMANAL, { tipo: 'meses', meses: Core.rangoMeses(m, '202601', '202612') }, null);
  const y = Core.periodoPortal(SEMANAL, { tipo: 'ytd' }, null);
  cerca(suma(r.dist), suma(y.dist), 5, 'rango vs YTD');
});

test('real: las filas del portal pasan por los filtros de red igual que un corte', () => {
  const r = Core.periodoPortal(SEMANAL, { tipo: 'ytd' }, null);
  const filas = Core.enriquecer(r.dist, null, SEMANAL);
  const g = Core.totales(filas), c = Core.totales(Core.filtrar(filas, { red: 'CHASEP' })), m = Core.totales(Core.filtrar(filas, { red: 'MEJAB' }));
  cerca(c.a + m.a, g.a, 0.01, 'CHASEP + MEJAB = Global');
});
