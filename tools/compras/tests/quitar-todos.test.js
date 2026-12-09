// "Quitar todos": el botón que va dentro de cada filtro de selección múltiple, igual en todos los dashboards
// (Compras, CHASEP interno, Reporte HyCite y los que vengan). Vive en la base común: nombre, HTML y lo que hace.
// Correr: node --test tools/compras/tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../../assets/compras/core.js');

test('el botón se llama igual en todos lados', () => {
  assert.equal(Core.QUITAR_TODOS, 'Quitar todos');
});

test('con algo elegido, el botón está prendido y dice de qué filtro es', () => {
  const html = Core.botonQuitarTodos('Subterritorio', 3);
  assert.match(html, /^<button type="button" class="ms-quitar" data-act="none"/);
  assert.match(html, /aria-label="Quitar todos: Subterritorio"/);
  assert.match(html, />Quitar todos<\/button>$/);
  assert.doesNotMatch(html, /disabled/);
});

test('sin nada elegido, el botón va apagado', () => {
  assert.match(Core.botonQuitarTodos('Compañía', 0), / disabled>Quitar todos<\/button>$/);
  assert.match(Core.botonQuitarTodos('Compañía'), / disabled>/);
});

test('el nombre del filtro no puede romper el HTML', () => {
  const html = Core.botonQuitarTodos('A"><b>&', 1);
  assert.match(html, /aria-label="Quitar todos: A&quot;&gt;&lt;b&gt;&amp;"/);
});

test('quitarTodos vacía ese filtro y no toca los demás ni el original', () => {
  const f = { red: 'CHASEP', subs: ['FORZA', 'DAMARO'], cias: ['X'], buscar: 'ana' };
  const r = Core.quitarTodos(f, 'subs');
  assert.deepEqual(r, { red: 'CHASEP', subs: [], cias: ['X'], buscar: 'ana' });
  assert.deepEqual(f.subs, ['FORZA', 'DAMARO']);
  assert.notEqual(r, f);
});

test('quitarTodos sobre un filtro que no era lista lo deja como lista vacía', () => {
  assert.deepEqual(Core.quitarTodos({ red: '' }, 'sucs'), { red: '', sucs: [] });
});

test('hayElegidos dice si hay algo que quitar', () => {
  assert.equal(Core.hayElegidos({ subs: ['FORZA'] }, 'subs'), true);
  assert.equal(Core.hayElegidos({ subs: [] }, 'subs'), false);
  assert.equal(Core.hayElegidos({}, 'subs'), false);
  assert.equal(Core.hayElegidos({ subs: new Set(['13588']) }, 'subs'), true);
  assert.equal(Core.hayElegidos({ subs: new Set() }, 'subs'), false);
});

test('después de quitar todos, el filtro deja pasar todo', () => {
  const filas = [{ id: '1', st: 'FORZA', co: 'A', pr: 'CHASEP', a: 1, b: 1 }, { id: '2', st: 'MEJAB', co: 'B', pr: 'MEJAB', a: 1, b: 1 }];
  const f = { red: '', subs: ['FORZA'], cias: [], ids: [], sucs: [], nivs: [], estado: '', buscar: '' };
  assert.equal(Core.filtrar(filas, f).length, 1);
  assert.equal(Core.filtrar(filas, Core.quitarTodos(f, 'subs')).length, 2);
});

// ---- Las páginas: cada una pinta el botón con la base común y ya no trae nombres viejos
const fs = require('node:fs');
const path = require('node:path');
const RAIZ = path.join(__dirname, '..', '..', '..');
const PAGINAS = { Compras: 'index.html', 'Reporte HyCite': 'tools/hycite/template.html' };

for (const [nombre, archivo] of Object.entries(PAGINAS)) {
  test(`${nombre}: el botón sale de la base común y no queda el rótulo viejo`, () => {
    const html = fs.readFileSync(path.join(RAIZ, archivo), 'utf8');
    assert.match(html, /Core\.botonQuitarTodos\(/);
    assert.doesNotMatch(html, /Quitar selección|>Limpiar</);
    assert.match(html, /\.ms-quitar\s*\{/);
  });
}

test('Compras: los cinco filtros de lista y el semáforo llevan el botón', () => {
  const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8');
  assert.equal((html.match(/class="field ms[ "]/g) || []).length, 5);
  assert.match(html, /Core\.botonQuitarTodos\(el\.dataset\.label, 0\)/);
  assert.match(html, /Core\.botonQuitarTodos\('Semáforo', FILTRO\.sem\.length\)/);
});

test('Reporte HyCite: el botón va en los atajos de Territorios', () => {
  const html = fs.readFileSync(path.join(RAIZ, 'tools/hycite/template.html'), 'utf8');
  assert.match(html, /id="presets">[\s\S]*?<span id="quitarT"><\/span>/);
  assert.match(html, /Core\.botonQuitarTodos\('Territorios',/);
});

test('el botón no sale en impresión ni en el PDF de la tarea de Compras', () => {
  const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8');
  assert.match(html, /html\.pdf-vista \.ms-quitar/);
  assert.match(html, /@media print \{[\s\S]*?\.ms-quitar \{ display: none !important; \}|@media print \{[\s\S]*?, \.ms-quitar \{ display: none !important; \}/);
});
