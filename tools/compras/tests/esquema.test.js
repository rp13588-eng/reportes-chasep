// La vista en el link y las vistas guardadas, para cualquier dashboard: cada página describe su vista (qué claves
// trae y cómo se lee cada una) y la base común hace lo demás. Compras sigue igual: es un esquema más.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

const T0 = 1796700000000;
const L = Core.LEER;
// La vista del Reporte HyCite, como ejemplo de una página que no es Compras
const HYCITE = Core.esquemaVista({
  base: { anio: '', filas: ['13588', '29365'], todo: false, modo: 'ytd', mes: '', orden: 'g', n: 5 },
  leer: {
    anio: L.uno(v => (/^\d{4}$/.test(v) ? v : null)),
    filas: L.lista(v => /^[A-Z0-9]{1,8}$/.test(v)),
    todo: L.uno(v => v === '1'),
    modo: L.uno(L.de('ytd', 'mes', 'rango')),
    mes: L.uno(v => (/^(0[1-9]|1[0-2])$/.test(v) ? v : null)),
    orden: L.uno(L.de('g', 'b', 'a', 'n')),
    n: L.uno(v => (['5', '10'].includes(v) ? Number(v) : null)),
  },
});

test('esquema: la vista de fábrica deja el link limpio', () => {
  assert.equal(HYCITE.aTexto(HYCITE.deTexto('')), '');
  assert.deepEqual(HYCITE.deTexto(''), { anio: '', filas: ['13588', '29365'], todo: false, modo: 'ytd', mes: '', orden: 'g', n: 5 });
});

test('esquema: ida y vuelta de una vista completa', () => {
  const v = { anio: '2025', filas: ['13588'], todo: false, modo: 'mes', mes: '11', orden: 'b', n: 10 };
  assert.equal(HYCITE.aTexto(v), 'anio=2025&filas=13588&modo=mes&mes=11&orden=b&n=10');
  assert.deepEqual(HYCITE.deTexto(HYCITE.aTexto(v)), v);
});

test('esquema: una lista vacía también viaja (no se confunde con la de fábrica)', () => {
  const v = { ...HYCITE.deTexto(''), filas: [] };
  assert.equal(HYCITE.aTexto(v), 'filas=');
  assert.deepEqual(HYCITE.deTexto('filas=').filas, []);
});

test('esquema: lo que no tiene la forma esperada se descarta y queda el valor de fábrica', () => {
  const v = HYCITE.deTexto('#anio=20x5&modo=semana&filas=13588,<script>,29365&n=7&otra=1&mes=13');
  assert.deepEqual(v, { anio: '', filas: ['13588', '29365'], todo: false, modo: 'ytd', mes: '', orden: 'g', n: 5 });
});

test('esquema: acepta el texto con # o ? al principio y no se rompe con un % suelto', () => {
  assert.equal(HYCITE.deTexto('?anio=2024').anio, '2024');
  assert.equal(HYCITE.deTexto('anio=%E0%A4%A&modo=mes').modo, 'mes');
  assert.equal(HYCITE.deTexto(null).modo, 'ytd');
});

test('esquema: la base que pasa la página tampoco se escribe', () => {
  const v = { ...HYCITE.deTexto(''), anio: '2026' };
  assert.equal(HYCITE.aTexto(v, { anio: '2026' }), '');
  assert.equal(HYCITE.aTexto(v), 'anio=2026');
});

test('esquema: limpiar deja solo lo que es de esa vista', () => {
  assert.equal(HYCITE.limpiar('modo=mes&red=CHASEP&mes=03&basura'), 'modo=mes&mes=03');
});

test('esquema: "despues" ajusta la vista ya leída (así Compras normaliza su semáforo)', () => {
  const e = Core.esquemaVista({ base: { a: 0, b: 0 }, leer: { a: L.uno(Number), b: L.uno(Number) },
    despues: v => ({ ...v, b: Math.min(v.b, v.a) }) });
  assert.deepEqual(e.deTexto('a=3&b=9'), { a: 3, b: 3 });
});

test('Compras es un esquema más: mismas funciones de siempre', () => {
  const texto = 'per=portal%3Ames&mes=202611&red=CHASEP&n=10';
  assert.deepEqual(Core.ESQUEMA_COMPRAS.deTexto(texto), Core.textoAVista(texto));
  assert.equal(Core.ESQUEMA_COMPRAS.aTexto(Core.textoAVista(texto)), Core.vistaATexto(Core.textoAVista(texto)));
  assert.equal(Core.ESQUEMA_COMPRAS.aTexto(Core.textoAVista(texto)), texto);
});

// ------------------------------------------------------------------ vistas guardadas con el esquema de cada página
test('vistas guardadas de otra página: el texto se limpia con SU esquema, no con el de Compras', () => {
  const V = Core.vistasPara(HYCITE);
  const r = V.guardar([], 'Noviembre CHASEP', 'anio=2026&modo=mes&mes=11&filas=13588&red=MEJAB', T0);
  assert.equal(r.ok, true);
  assert.equal(r.vistas[0].texto, 'anio=2026&filas=13588&modo=mes&mes=11');
  // con las reglas de Compras ese mismo texto perdería todo lo de HyCite
  assert.equal(Core.guardarVista([], 'x', 'anio=2026&modo=mes&mes=11&filas=13588', T0).vistas[0].texto, '');
});

test('vistas guardadas de otra página: guardar, renombrar, borrar y fusionar funcionan igual', () => {
  const V = Core.vistasPara(HYCITE);
  let l = V.guardar([], 'Uno', 'anio=2025', T0).vistas;
  l = V.guardar(l, 'Dos', 'modo=mes&mes=02', T0 + 1).vistas;
  assert.deepEqual(V.visibles(l).map(v => v.nombre), ['Dos', 'Uno']);
  const r = V.renombrar(l, 'uno', 'Año pasado', T0 + 2);
  assert.equal(r.ok, true);
  assert.deepEqual(V.visibles(r.vistas).map(v => [v.nombre, v.texto]), [['Año pasado', 'anio=2025'], ['Dos', 'modo=mes&mes=02']]);
  const sinDos = V.borrar(r.vistas, 'dos', T0 + 3);
  assert.deepEqual(V.visibles(sinDos).map(v => v.nombre), ['Año pasado']);
  // el otro equipo todavía tiene "Dos": al juntar no revive
  assert.deepEqual(V.visibles(V.fusionar(sinDos, l)).map(v => v.nombre), ['Año pasado']);
});

test('vistas guardadas de otra página: sincronizar usa el mismo esquema al leer lo del servidor', async () => {
  const V = Core.vistasPara(HYCITE);
  const remotas = { vistas: [{ nombre: 'Del iPhone', texto: 'anio=2024&red=CHASEP', mod: T0, borrada: false }] };
  const pedir = async (url, op) => (op.method === 'GET'
    ? { ok: true, status: 200, json: async () => remotas }
    : { ok: true, status: 200, json: async () => ({}) });
  const r = await V.sincronizar({ url: 'https://ejemplo.test/v', codigo: Core.nuevoCodigo(new Uint8Array(40).fill(7)), vistas: [], pedir });
  assert.equal(r.ok, true);
  assert.deepEqual(V.visibles(r.vistas).map(v => [v.nombre, v.texto]), [['Del iPhone', 'anio=2024']]);
});
