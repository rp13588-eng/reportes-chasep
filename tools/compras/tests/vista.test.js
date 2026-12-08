// Etapa 4: la vista (periodo + filtros + rankings) viaja en el link, después del #.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

const vista = cambios => ({ ...Core.textoAVista(''), ...cambios });

test('vista de fábrica: el link queda limpio (texto vacío)', () => {
  assert.equal(Core.vistaATexto(Core.textoAVista('')), '');
  assert.equal(Core.vistaATexto(Core.VISTA_BASE), '');
});

test('vista de fábrica: valores iniciales conocidos', () => {
  const v = Core.textoAVista('');
  assert.deepEqual(v, {
    per: '', sem: '', mes: '', meses: [], desde: '', hasta: '', contra: 'anio',
    red: '', subs: [], cias: [], sucs: [], nivs: [], ids: [], estado: '', buscar: '', color: [],
    concepto: 'MP', ver: 'subs', grupo: false, nivel: 'ids', n: 5, por: 'usd', orden: 'a', dir: 'desc',
    azul: 0, rojo: -10,
  });
});

test('ida y vuelta: una vista completa se recupera igual', () => {
  const v = vista({
    per: 'portal:meses', meses: ['202610', '202611'], contra: 'anterior', red: 'CHASEP',
    subs: ['HEALTHY', 'HLC'], cias: ['AVANTRA, S.A. & HIJOS'], sucs: ['SANTA FE'], nivs: ['BLUE', 'N1'],
    ids: ['13588', '40112'], estado: 'con_actividad', buscar: 'josé pérez', color: ['rojo', 'sinbase'],
    concepto: 'M', ver: 'cias', grupo: true, nivel: 'cias', n: 10, por: 'pct', orden: 'var_pct', dir: 'asc',
    azul: 5, rojo: -15,
  });
  assert.deepEqual(Core.textoAVista(Core.vistaATexto(v)), v);
});

test('ida y vuelta: nombres con coma, &, =, #, espacios y acentos no se parten ni se mezclan', () => {
  const raros = ['A, B', 'C&D=E', 'F#G', 'ÑANDÚ ÁÉÍ', '100% REAL', 'x+y'];
  const v = vista({ cias: raros });
  const txt = Core.vistaATexto(v);
  assert.ok(!/[\s#]/.test(txt), 'el texto del link no lleva espacios ni #: ' + txt);
  assert.deepEqual(Core.textoAVista(txt).cias, raros);
});

test('solo viaja lo que cambió, en orden fijo', () => {
  assert.equal(Core.vistaATexto(vista({ red: 'MEJAB', n: 20 })), 'red=MEJAB&n=20');
  assert.equal(Core.vistaATexto(vista({ subs: ['HLC', 'HEALTHY'], per: 'portal:ytd' })), 'per=portal%3Aytd&subs=HLC,HEALTHY');
});

test('acepta el texto con # o ? al inicio', () => {
  assert.equal(Core.textoAVista('#red=CHASEP').red, 'CHASEP');
  assert.equal(Core.textoAVista('?red=CHASEP').red, 'CHASEP');
});

test('periodo: solo un corte publicado (data/compras/<id>.json) o un periodo del portal; lo demás se ignora', () => {
  assert.equal(Core.textoAVista('per=data%2Fcompras%2F2026-11.json').per, 'data/compras/2026-11.json');
  assert.equal(Core.textoAVista('per=portal%3Asemana').per, 'portal:semana');
  for (const malo of ['https://otro.sitio/x.json', '../secreto.json', 'data/compras/../../x.json', 'data/otra/2026.json',
                      'portal:otro', 'javascript:alert(1)', 'data/compras/a b.json']) {
    assert.equal(Core.textoAVista('per=' + encodeURIComponent(malo)).per, '', malo);
  }
});

test('valores fuera de catálogo vuelven al de fábrica; claves desconocidas se ignoran', () => {
  const v = Core.textoAVista('estado=zzz&contra=nunca&concepto=X&ver=todo&nivel=pais&n=7&por=kg&orden=clave&dir=arriba&color=verde,rojo&otra=1&red=OTRA');
  assert.equal(v.estado, '');
  assert.equal(v.contra, 'anio');
  assert.equal(v.concepto, 'MP');
  assert.equal(v.ver, 'subs');
  assert.equal(v.nivel, 'ids');
  assert.equal(v.n, 5);
  assert.equal(v.por, 'usd');
  assert.equal(v.orden, 'a');
  assert.equal(v.dir, 'desc');
  assert.deepEqual(v.color, ['rojo']);
  assert.equal(v.red, '');
  assert.ok(!('otra' in v));
});

test('meses, mes, desde, hasta y semana: solo con su forma (AAAAMM y fecha|fecha)', () => {
  const v = Core.textoAVista('mes=202611&meses=202610,2026-11,abc,202611&desde=202601&hasta=20261&sem=2026-12-07%7C2026-12-01');
  assert.equal(v.mes, '202611');
  assert.deepEqual(v.meses, ['202610', '202611']);
  assert.equal(v.desde, '202601');
  assert.equal(v.hasta, '');
  assert.equal(v.sem, '2026-12-07|2026-12-01');
  assert.equal(Core.textoAVista('sem=ayer').sem, '');
});

test('listas: sin repetidos, sin vacíos y con tope', () => {
  assert.deepEqual(Core.textoAVista('subs=A,,B,A').subs, ['A', 'B']);
  const muchos = Array.from({ length: 900 }, (_, i) => 'D' + i).join(',');
  assert.equal(Core.textoAVista('ids=' + muchos).ids.length, 500);
});

test('buscar: recortado y con tope de 80 caracteres', () => {
  assert.equal(Core.textoAVista('buscar=%20%20ana%20%20').buscar, 'ana');
  assert.equal(Core.textoAVista('buscar=' + 'x'.repeat(200)).buscar.length, 80);
});

test('semáforo en el link: se normaliza igual que en pantalla (rojo nunca arriba de azul)', () => {
  const v = Core.textoAVista('azul=5&rojo=20');
  assert.equal(v.azul, 5);
  assert.equal(v.rojo, 5);
  assert.equal(Core.textoAVista('azul=hola').azul, 0);
  assert.equal(Core.vistaATexto(vista({ azul: 0, rojo: -10 })), '');
  assert.equal(Core.vistaATexto(vista({ rojo: -20 })), 'rojo=-20');
});

test('texto roto o malicioso no truena: devuelve la vista de fábrica', () => {
  for (const malo of ['%E0%A4%A', '&&&===', 'subs=%', null, undefined, 42, '<script>']) {
    assert.deepEqual(Core.textoAVista(malo), Core.textoAVista(''), String(malo));
  }
});

test('base propia: lo que coincide con la base no viaja (el corte inicial deja el link limpio)', () => {
  const v = vista({ per: 'data/compras/2026-11.json', red: 'CHASEP' });
  assert.equal(Core.vistaATexto(v, { per: 'data/compras/2026-11.json' }), 'red=CHASEP');
  assert.equal(Core.vistaATexto(v), 'per=data%2Fcompras%2F2026-11.json&red=CHASEP');
});

test('grupo: viaja como 1 y cualquier otra cosa es falso', () => {
  assert.equal(Core.vistaATexto(vista({ grupo: true })), 'grupo=1');
  assert.equal(Core.textoAVista('grupo=1').grupo, true);
  assert.equal(Core.textoAVista('grupo=si').grupo, false);
});
