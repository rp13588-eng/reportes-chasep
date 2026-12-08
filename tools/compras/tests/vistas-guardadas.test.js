// Etapa 5: vistas guardadas con nombre, y su sincronización entre equipos con un código.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

const T0 = 1796700000000;   // un instante cualquiera (ms)
const HLC = 'red=CHASEP&subs=HLC';
const ROJOS = 'color=rojo&orden=var_pct&dir=asc';
const con = (...pasos) => pasos.reduce((l, [nombre, texto, t]) => Core.guardarVista(l, nombre, texto, t).vistas, []);

// ------------------------------------------------------------------ guardar
test('guardar: una vista nueva queda con nombre, texto y fecha', () => {
  const r = Core.guardarVista([], '  HLC   con rojos ', HLC, T0);
  assert.equal(r.ok, true);
  assert.equal(r.nueva, true);
  assert.deepEqual(r.vistas, [{ k: 'hlc con rojos', nombre: 'HLC con rojos', texto: HLC, mod: T0, borrada: false }]);
  assert.equal(r.clave, 'hlc con rojos');
});

test('guardar: el mismo nombre (sin importar mayúsculas ni acentos) reemplaza la vista', () => {
  const l = con(['Región Norte', HLC, T0]);
  const r = Core.guardarVista(l, 'region NORTE', ROJOS, T0 + 5);
  assert.equal(r.nueva, false);
  assert.equal(r.vistas.length, 1);
  assert.deepEqual(r.vistas[0], { k: 'region norte', nombre: 'region NORTE', texto: ROJOS, mod: T0 + 5, borrada: false });
});

test('guardar: no cambia la lista que recibió', () => {
  const l = con(['A', HLC, T0]);
  const copia = JSON.parse(JSON.stringify(l));
  Core.guardarVista(l, 'B', ROJOS, T0 + 1);
  Core.guardarVista(l, 'A', ROJOS, T0 + 1);
  assert.deepEqual(l, copia);
});

test('guardar: sin nombre no guarda', () => {
  const r = Core.guardarVista([], '   ', HLC, T0);
  assert.equal(r.ok, false);
  assert.equal(r.error, 'nombre');
  assert.deepEqual(r.vistas, []);
});

test('guardar: el nombre se recorta a 40 caracteres', () => {
  const r = Core.guardarVista([], 'x'.repeat(90), HLC, T0);
  assert.equal(r.vistas[0].nombre.length, 40);
});

test('guardar: el texto se limpia con las reglas del link (lo que no es de la vista se va)', () => {
  const r = Core.guardarVista([], 'A', '#red=CHASEP&per=https://otro.sitio/x.json&basura=1&n=10', T0);
  assert.equal(r.vistas[0].texto, 'red=CHASEP&n=10');
});

test('guardar: la vista general (texto vacío) también se puede guardar', () => {
  const r = Core.guardarVista([], 'General', '', T0);
  assert.equal(r.ok, true);
  assert.equal(r.vistas[0].texto, '');
});

test('guardar: tope de 60 vistas; reemplazar una que ya existe sí se puede', () => {
  let l = [];
  for (let i = 0; i < 60; i++) l = Core.guardarVista(l, 'Vista ' + i, HLC, T0 + i).vistas;
  const r = Core.guardarVista(l, 'Una más', HLC, T0 + 100);
  assert.equal(r.ok, false);
  assert.equal(r.error, 'llena');
  assert.equal(r.vistas.length, 60);
  assert.equal(Core.guardarVista(l, 'vista 7', ROJOS, T0 + 100).ok, true);
});

// ------------------------------------------------------------------ listar
test('listar: en orden alfabético, sin las borradas', () => {
  let l = con(['zeta', HLC, T0], ['Ávila', HLC, T0], ['beta', HLC, T0]);
  l = Core.borrarVista(l, 'beta', T0 + 1);
  assert.deepEqual(Core.vistasVisibles(l).map(v => v.nombre), ['Ávila', 'zeta']);
});

// ------------------------------------------------------------------ borrar
test('borrar: la vista deja de verse pero queda la marca (para que no reviva al sincronizar)', () => {
  const l = Core.borrarVista(con(['A', HLC, T0]), 'a', T0 + 9);
  assert.deepEqual(Core.vistasVisibles(l), []);
  assert.deepEqual(l, [{ k: 'a', nombre: 'A', texto: '', mod: T0 + 9, borrada: true }]);
});

test('borrar: una clave que no existe no cambia nada', () => {
  const l = con(['A', HLC, T0]);
  assert.deepEqual(Core.borrarVista(l, 'no está', T0 + 9), l);
});

test('borrar y volver a guardar con el mismo nombre: la vista regresa', () => {
  let l = Core.borrarVista(con(['A', HLC, T0]), 'a', T0 + 1);
  const r = Core.guardarVista(l, 'A', ROJOS, T0 + 2);
  assert.equal(r.nueva, true);
  assert.deepEqual(Core.vistasVisibles(r.vistas).map(v => v.texto), [ROJOS]);
  assert.equal(r.vistas.length, 1);
});

// ------------------------------------------------------------------ renombrar
test('renombrar: conserva el texto; el nombre viejo queda como borrado', () => {
  const r = Core.renombrarVista(con(['A', HLC, T0]), 'a', 'Mis HLC', T0 + 3);
  assert.equal(r.ok, true);
  assert.equal(r.clave, 'mis hlc');
  assert.deepEqual(Core.vistasVisibles(r.vistas), [{ k: 'mis hlc', nombre: 'Mis HLC', texto: HLC, mod: T0 + 3, borrada: false }]);
  assert.equal(r.vistas.find(v => v.k === 'a').borrada, true);
});

test('renombrar: solo cambiar mayúsculas o acentos no borra nada', () => {
  const r = Core.renombrarVista(con(['region', HLC, T0]), 'region', 'Región', T0 + 3);
  assert.deepEqual(r.vistas, [{ k: 'region', nombre: 'Región', texto: HLC, mod: T0 + 3, borrada: false }]);
});

test('renombrar: no pisa otra vista que ya tiene ese nombre', () => {
  const l = con(['A', HLC, T0], ['B', ROJOS, T0]);
  const r = Core.renombrarVista(l, 'a', 'b', T0 + 3);
  assert.equal(r.ok, false);
  assert.equal(r.error, 'existe');
  assert.deepEqual(r.vistas, l);
});

test('renombrar: sin nombre o sin vista no hace nada', () => {
  const l = con(['A', HLC, T0]);
  assert.equal(Core.renombrarVista(l, 'a', '  ', T0).error, 'nombre');
  assert.equal(Core.renombrarVista(l, 'zzz', 'Otra', T0).error, 'no_esta');
});

// ------------------------------------------------------------------ lo guardado puede venir dañado
test('normalizar: lo que no es una lista de vistas se vuelve lista vacía', () => {
  for (const x of [null, undefined, 'hola', 7, {}, { vistas: 'x' }]) assert.deepEqual(Core.normalizarVistas(x), []);
});

test('normalizar: acepta {vistas:[…]} o la lista sola, y descarta lo que no tiene forma de vista', () => {
  const buena = { k: 'a', nombre: 'A', texto: HLC, mod: T0, borrada: false };
  const mezcla = [buena, null, 'x', { nombre: '', texto: HLC, mod: T0 }, { nombre: 'Sin fecha', texto: HLC }, { nombre: 'B', texto: 5, mod: T0 }];
  assert.deepEqual(Core.normalizarVistas(mezcla), [buena]);
  assert.deepEqual(Core.normalizarVistas({ vistas: mezcla }), [buena]);
});

test('normalizar: la clave se calcula del nombre (no se confía en la que venga) y el texto se limpia', () => {
  const l = Core.normalizarVistas([{ k: '__proto__', nombre: ' Mi  Vista ', texto: 'red=MEJAB&x=1', mod: T0 }]);
  assert.deepEqual(l, [{ k: 'mi vista', nombre: 'Mi Vista', texto: 'red=MEJAB', mod: T0, borrada: false }]);
});

test('normalizar: dos entradas con la misma clave dejan la más reciente', () => {
  const l = Core.normalizarVistas([
    { nombre: 'A', texto: HLC, mod: T0 }, { nombre: 'a', texto: ROJOS, mod: T0 + 1 },
  ]);
  assert.deepEqual(l.map(v => [v.nombre, v.texto]), [['a', ROJOS]]);
});

// ------------------------------------------------------------------ fusionar dos equipos
test('fusionar: junta las vistas de los dos equipos', () => {
  const mac = con(['A', HLC, T0]);
  const iphone = con(['B', ROJOS, T0 + 1]);
  assert.deepEqual(Core.vistasVisibles(Core.fusionarVistas(mac, iphone)).map(v => v.nombre), ['A', 'B']);
});

test('fusionar: de la misma vista gana el cambio más reciente, en cualquier orden', () => {
  const mac = con(['A', HLC, T0]);
  const iphone = con(['A', ROJOS, T0 + 60000]);
  assert.equal(Core.fusionarVistas(mac, iphone)[0].texto, ROJOS);
  assert.equal(Core.fusionarVistas(iphone, mac)[0].texto, ROJOS);
});

test('fusionar: lo borrado en un equipo no revive por estar en el otro', () => {
  const mac = con(['A', HLC, T0]);
  const iphone = Core.borrarVista(mac, 'a', T0 + 10);
  assert.deepEqual(Core.vistasVisibles(Core.fusionarVistas(mac, iphone)), []);
  assert.deepEqual(Core.vistasVisibles(Core.fusionarVistas(iphone, mac)), []);
});

test('fusionar: si la vista se volvió a guardar después de borrarla, se queda', () => {
  const mac = Core.borrarVista(con(['A', HLC, T0]), 'a', T0 + 10);
  const iphone = con(['A', ROJOS, T0 + 20]);
  assert.deepEqual(Core.vistasVisibles(Core.fusionarVistas(mac, iphone)).map(v => v.texto), [ROJOS]);
});

test('fusionar: mismo instante en los dos equipos da el mismo resultado en ambos', () => {
  const mac = con(['A', HLC, T0]);
  const iphone = con(['A', ROJOS, T0]);
  assert.deepEqual(Core.fusionarVistas(mac, iphone), Core.fusionarVistas(iphone, mac));
});

test('fusionar: lo que llega dañado del otro equipo no rompe lo de este', () => {
  const mac = con(['A', HLC, T0]);
  assert.deepEqual(Core.fusionarVistas(mac, 'basura'), mac);
  assert.deepEqual(Core.fusionarVistas(mac, [{ nombre: 'B' }, null]), mac);
});

test('fusionar: el resultado sale ordenado por clave (dos equipos con lo mismo escriben lo mismo)', () => {
  const a = con(['zeta', HLC, T0], ['alfa', HLC, T0]);
  const b = con(['alfa', HLC, T0], ['zeta', HLC, T0]);
  assert.equal(JSON.stringify(Core.fusionarVistas(a, [])), JSON.stringify(Core.fusionarVistas(b, [])));
  assert.deepEqual(Core.fusionarVistas(a, []).map(v => v.k), ['alfa', 'zeta']);
});

// ------------------------------------------------------------------ código de sincronización
test('código: 20 letras y números en 4 grupos, sin 0, 1, I, L ni O', () => {
  const c = Core.nuevoCodigo(Uint8Array.from({ length: 64 }, (_, i) => (i * 37 + 11) % 256));
  assert.match(c, /^[2-9A-HJKMNP-Z]{5}(-[2-9A-HJKMNP-Z]{5}){3}$/);
});

test('código: bytes distintos dan códigos distintos; sin bytes suficientes no hay código', () => {
  const a = Core.nuevoCodigo(Uint8Array.from({ length: 64 }, (_, i) => i));
  const b = Core.nuevoCodigo(Uint8Array.from({ length: 64 }, (_, i) => i + 1));
  assert.notEqual(a, b);
  assert.equal(Core.nuevoCodigo(new Uint8Array(5)), '');
  assert.equal(Core.nuevoCodigo(new Uint8Array(64).fill(255)), '');   // 255 se descarta (evita sesgo)
});

test('código: se acepta escrito con minúsculas, espacios o sin guiones; lo demás no es código', () => {
  const c = Core.nuevoCodigo(Uint8Array.from({ length: 64 }, (_, i) => i * 3));
  assert.equal(Core.normalizarCodigo(' ' + c.toLowerCase().replace(/-/g, ' ') + ' '), c);
  assert.equal(Core.normalizarCodigo(c.replace(/-/g, '')), c);
  for (const malo of ['', null, 'ABC', c + 'X', c.replace(/.$/, '0'), c.replace(/.$/, 'O')]) assert.equal(Core.normalizarCodigo(malo), '');
});

// ------------------------------------------------------------------ sincronizar contra el servidor
const CODIGO = 'ABCDE-FGHJK-MNPQR-STUVW';
const URL_SYNC = 'https://ejemplo.test/compras/vistas';
// Servidor de mentira: guarda una lista por código, como lo hará el Worker
function servidor(inicial) {
  const s = { datos: inicial === undefined ? null : inicial, llamadas: [] };
  s.pedir = async (url, op = {}) => {
    const metodo = op.method || 'GET';
    s.llamadas.push({ url, metodo, codigo: (op.headers || {}).Authorization, cuerpo: op.body });
    if (metodo === 'GET') return s.datos === null ? { ok: false, status: 404, json: async () => ({}) } : { ok: true, status: 200, json: async () => ({ vistas: s.datos }) };
    s.datos = JSON.parse(op.body).vistas;
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  };
  return s;
}

test('sincronizar: primera vez con código nuevo sube lo de este equipo', async () => {
  const s = servidor();
  const mias = con(['A', HLC, T0]);
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: mias, pedir: s.pedir });
  assert.equal(r.ok, true);
  assert.equal(r.subio, true);
  assert.deepEqual(r.vistas, mias);
  assert.deepEqual(s.datos, mias);
});

test('sincronizar: el código viaja en el encabezado Authorization, nunca en la dirección', async () => {
  const s = servidor();
  await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: con(['A', HLC, T0]), pedir: s.pedir });
  assert.equal(s.llamadas.length, 2);
  for (const ll of s.llamadas) {
    assert.equal(ll.url, URL_SYNC);
    assert.equal(ll.codigo, 'Bearer ' + CODIGO);
    assert.ok(!String(ll.cuerpo || '').includes(CODIGO));
  }
});

test('sincronizar: trae lo del otro equipo y sube lo que le faltaba', async () => {
  const delIphone = con(['B', ROJOS, T0 + 1]);
  const s = servidor(delIphone);
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: con(['A', HLC, T0]), pedir: s.pedir });
  assert.deepEqual(Core.vistasVisibles(r.vistas).map(v => v.nombre), ['A', 'B']);
  assert.deepEqual(s.datos, r.vistas);
  assert.equal(r.subio, true);
  assert.equal(r.cambio, true);
});

test('sincronizar: si ya están iguales no sube nada', async () => {
  const mias = con(['A', HLC, T0]);
  const s = servidor(Core.fusionarVistas(mias, []));
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: mias, pedir: s.pedir });
  assert.equal(r.ok, true);
  assert.equal(r.subio, false);
  assert.equal(r.cambio, false);
  assert.deepEqual(s.llamadas.map(l => l.metodo), ['GET']);
});

test('sincronizar: código de otro equipo que no existe avisa y no crea nada', async () => {
  const s = servidor();
  const mias = con(['A', HLC, T0]);
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: mias, pedir: s.pedir, debeExistir: true });
  assert.equal(r.ok, false);
  assert.equal(r.error, 'no_existe');
  assert.deepEqual(r.vistas, mias);
  assert.equal(s.datos, null);
});

test('sincronizar: sin conexión no pierde nada de este equipo', async () => {
  const mias = con(['A', HLC, T0]);
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: mias, pedir: async () => { throw new TypeError('Failed to fetch'); } });
  assert.equal(r.ok, false);
  assert.equal(r.error, 'red');
  assert.deepEqual(r.vistas, mias);
});

test('sincronizar: si el servidor falla al leer, no sube (no pisa lo del otro equipo)', async () => {
  const llamadas = [];
  const pedir = async (u, op = {}) => { llamadas.push(op.method || 'GET'); return { ok: false, status: 500, json: async () => ({}) }; };
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: con(['A', HLC, T0]), pedir });
  assert.equal(r.error, 'servidor');
  assert.deepEqual(llamadas, ['GET']);
});

test('sincronizar: si falla al subir, este equipo se queda con lo fusionado y avisa', async () => {
  const delIphone = con(['B', ROJOS, T0 + 1]);
  const pedir = async (u, op = {}) => ((op.method || 'GET') === 'GET'
    ? { ok: true, status: 200, json: async () => ({ vistas: delIphone }) }
    : { ok: false, status: 503, json: async () => ({}) });
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: con(['A', HLC, T0]), pedir });
  assert.equal(r.ok, false);
  assert.equal(r.error, 'servidor');
  assert.deepEqual(Core.vistasVisibles(r.vistas).map(v => v.nombre), ['A', 'B']);
});

test('sincronizar: respuesta que no es JSON cuenta como falla del servidor', async () => {
  const pedir = async () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError('no es JSON'); } });
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: [], pedir });
  assert.equal(r.error, 'servidor');
});

test('sincronizar: sin dirección o con un código mal escrito no llama a nadie', async () => {
  let n = 0;
  const pedir = async () => { n++; return { ok: true, status: 200, json: async () => ({ vistas: [] }) }; };
  assert.equal((await Core.sincronizarVistas({ url: '', codigo: CODIGO, vistas: [], pedir })).error, 'apagada');
  assert.equal((await Core.sincronizarVistas({ url: URL_SYNC, codigo: 'ABC', vistas: [], pedir })).error, 'codigo');
  assert.equal(n, 0);
});

test('sincronizar: el servidor rechaza el código (401/403)', async () => {
  const pedir = async () => ({ ok: false, status: 403, json: async () => ({}) });
  const r = await Core.sincronizarVistas({ url: URL_SYNC, codigo: CODIGO, vistas: [], pedir });
  assert.equal(r.error, 'codigo');
});
