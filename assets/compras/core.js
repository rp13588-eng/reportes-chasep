/* Lógica del dashboard de Compras CHASEP (sin DOM): redes, filtros combinables, sumas y grupos.
   La usa index.html (window.ComprasCore) y la prueban tools/compras/tests/ con `node --test`.
   Regla: aquí solo se filtra y se suma lo que trae la fuente oficial; ningún monto se ajusta. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ComprasCore = api;
})(typeof self !== 'undefined' ? self : this, function () {
  const SIN_SUC = 'SIN SUCURSAL';
  const SIN_NIV = 'SIN NIVEL';
  // Redes (Alejandro, 7-dic-2026): CHASEP Global = todo; CHASEP = todo menos la red MEJAB (incluye Healthy,
  // HLC, Avantra, Impact, Venture); MEJAB = MEJAB + Cyclico + Jonphilip. Es el campo `pr` (premier) del corte.
  const REDES = [['', 'CHASEP Global'], ['CHASEP', 'CHASEP'], ['MEJAB', 'MEJAB']];
  const RANGO = ['PNL', 'ROYAL', 'BLUE', 'N1', 'N2', 'N3', 'N4', 'DJ'];
  // Dimensiones de selección múltiple: valor de la fila para cada una
  const DIMS = {
    subs: d => d.st,
    cias: d => d.co,
    ids: d => d.id,
    sucs: d => d.suc || SIN_SUC,
    nivs: d => d.niv || SIN_NIV,
  };
  // Si hay 2 o más elegidos en varias dimensiones, el grupo es el de la más específica
  const ORDEN_GRUPO = ['ids', 'cias', 'subs', 'sucs', 'nivs'];

  const conMov = d => Math.abs(d.a) >= 0.005;   // tuvo movimiento (incluye notas de crédito negativas)
  const esNuevo = d => !!d.nv && !d.bj;         // una baja nunca es "nuevo"

  // Agrega sucursal, nivel y sponsor a cada fila del corte: primero la hoja oficial (data/compras/estructura.json),
  // luego la estructura del portal (bajas que ya no están en la hoja). No toca montos ni `nv` (nuevo).
  function enriquecer(dist, hoja, portal) {
    const H = (hoja && hoja.distribuidores) || {};
    const P = (portal && portal.distribuidores) || {};
    return dist.map(d => {
      const x = H[d.id] || P[d.id] || {};
      return { ...d, suc: x.suc || '', niv: x.nv || '', sp: x.sp || x.p || '' };
    });
  }

  function pasaEstado(d, estado) {
    if (estado === 'baja') return !!d.bj;
    if (estado === 'vigentes') return !d.bj;
    if (estado === 'con_actividad') return conMov(d);
    if (estado === 'sin_actividad') return !conMov(d) && !d.bj;
    if (estado === 'nuevo') return esNuevo(d);
    return true;
  }

  // f = { red, subs[], cias[], ids[], sucs[], nivs[], estado, buscar }. Lista vacía = todos.
  function filtrar(filas, f) {
    f = f || {};
    const buscar = (f.buscar || '').trim().toLowerCase();
    const sets = Object.keys(DIMS)
      .filter(k => f[k] && f[k].length)
      .map(k => [DIMS[k], new Set(f[k])]);
    return filas.filter(d => {
      if (f.red && d.pr !== f.red) return false;
      for (const [valor, set] of sets) if (!set.has(valor(d))) return false;
      if (buscar && !(String(d.nm).toLowerCase().includes(buscar) || String(d.id).includes(buscar))) return false;
      return pasaEstado(d, f.estado);
    });
  }

  function totales(filas) {
    let a = 0, b = 0, mov = 0, bajas = 0;
    for (const d of filas) { a += d.a; b += d.b; if (conMov(d)) mov++; if (d.bj) bajas++; }
    return { a, b, n: filas.length, conMov: mov, bajas, varPct: Math.abs(b) > 0.005 ? (a - b) / b * 100 : null };
  }

  const alFinal = v => (v === SIN_SUC || v === SIN_NIV || v === 'SIN CLASIFICAR' ? 1 : 0);
  function ordenar(dim, x, y) {
    if (alFinal(x.v) !== alFinal(y.v)) return alFinal(x.v) - alFinal(y.v);
    if (dim === 'nivs') {
      const i = RANGO.indexOf(x.v), j = RANGO.indexOf(y.v);
      if (i !== j) return (i < 0 ? 99 : i) - (j < 0 ? 99 : j);
    }
    return String(x.t).localeCompare(String(y.t), 'es');
  }

  // Orden de dependencia de los filtros: cada uno ofrece lo que existe con los de arriba ya puestos
  // (la red acota todo; estado y buscar no achican las listas).
  const CASCADA = ['subs', 'cias', 'sucs', 'nivs', 'ids'];
  function arribaDe(f, dim) {
    const g = { red: f && f.red };
    for (const k of CASCADA) { if (k === dim) break; g[k] = (f && f[k]) || []; }
    return g;
  }

  // Valores disponibles de una dimensión: [{ v: valor, t: texto, n: distribuidores, a: compras actuales }]
  function opciones(filas, f, dim) {
    const valor = DIMS[dim];
    const m = new Map();
    for (const d of filtrar(filas, arribaDe(f, dim))) {
      const v = valor(d);
      const o = m.get(v) || { v, t: dim === 'ids' ? d.nm : v, n: 0, a: 0 };
      o.n++; o.a += d.a;
      m.set(v, o);
    }
    return [...m.values()].sort((x, y) => ordenar(dim, x, y));
  }

  // Quita de cada selección lo que ya no existe con los filtros de arriba (ej. cambiar de red)
  function podar(filas, f) {
    const g = { ...f };
    for (const dim of CASCADA) {
      const hay = new Set(opciones(filas, g, dim).map(o => o.v));
      g[dim] = (g[dim] || []).filter(v => hay.has(v));
    }
    return g;
  }

  const valorDe = dim => (dim === 'red' ? d => d.pr : DIMS[dim]);

  function agrupar(filas, dim) {
    const valor = valorDe(dim);
    const m = new Map();
    for (const d of filas) {
      const k = valor(d);
      const g = m.get(k) || { k, a: 0, b: 0, n: 0 };
      g.a += d.a; g.b += d.b; g.n++;
      m.set(k, g);
    }
    return [...m.values()].sort((x, y) => y.a - x.a);
  }

  function etiquetaGrupo(nombres) {
    if (nombres.length <= 3) return nombres.join(' + ');
    return nombres.slice(0, 3).join(' + ') + ' + ' + (nombres.length - 3) + ' más';
  }

  function grupoActivo(f) {
    for (const dim of ORDEN_GRUPO) if (f && f[dim] && f[dim].length >= 2) return { dim, valores: f[dim] };
    return null;
  }

  // La selección (2 o más de una dimensión) como una sola barra, junto a los demás de esa dimensión
  // que pasan el resto de los filtros.
  function agruparConGrupo(filas, f, dim) {
    const sel = (f && f[dim]) || [];
    if (!DIMS[dim] || sel.length < 2) return agrupar(filtrar(filas, f), dim);
    const universo = filtrar(filas, { ...f, [dim]: [] });
    const set = new Set(sel);
    const valor = DIMS[dim];
    const dentro = universo.filter(d => set.has(valor(d)));
    const nombres = dim === 'ids'
      ? sel.map(id => (universo.find(d => d.id === id) || {}).nm || id)
      : sel;
    const g = dentro.reduce((x, d) => { x.a += d.a; x.b += d.b; x.n++; return x; },
      { k: etiquetaGrupo(nombres), a: 0, b: 0, n: 0, grupo: true });
    const resto = agrupar(universo.filter(d => !set.has(valor(d))), dim);
    if (dim === 'ids') resto.forEach(x => { x.k = (universo.find(d => d.id === x.k) || {}).nm || x.k; });
    return [g, ...resto].sort((x, y) => y.a - x.a);
  }

  return { SIN_SUC, SIN_NIV, REDES, RANGO, DIMS, conMov, esNuevo, enriquecer, filtrar, totales, opciones, podar,
           agrupar, agruparConGrupo, etiquetaGrupo, grupoActivo };
});
