// Vespera - orden, favoritas y recientes de Mis instancias (localStorage).

const CLAVES_INSTANCIAS_UX = {
  favoritas: "vespera.instancias.favoritas",
  recientes: "vespera.instancias.recientes",
  orden: "vespera.instancias.orden",
};
const ORDENES_INSTANCIAS = ["recientes", "nombre", "version"];
const MAX_RECIENTES_INSTANCIAS = 40;

function claveInstanciaSegura(id) {
  if (typeof id === "string") return id;
  if (typeof id === "number" && Number.isFinite(id)) return String(id);
  return "";
}

function leerAlmacenInstancias(clave) {
  try {
    if (typeof localStorage === "undefined") return null;
    return localStorage.getItem(clave);
  } catch { return null; }
}

function escribirAlmacenInstancias(clave, valor) {
  try {
    if (typeof localStorage === "undefined") return false;
    localStorage.setItem(clave, valor);
    return true;
  } catch { return false; }
}

function borrarAlmacenInstancias(clave) {
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.removeItem(clave);
  } catch { /* sin almacenamiento disponible */ }
}

function sincronizarControlOrden() {
  const selector = $("instancias-orden");
  if (!selector) return;
  const orden = ORDENES_INSTANCIAS.includes(S.instanciasOrden) ? S.instanciasOrden : "recientes";
  selector.value = orden;
}

function cargarPreferenciasInstancias() {
  if (S.preferenciasInstanciasListas) return;
  S.preferenciasInstanciasListas = true;
  const favoritas = [];
  const crudoFavoritas = leerAlmacenInstancias(CLAVES_INSTANCIAS_UX.favoritas);
  if (crudoFavoritas) {
    try {
      const lista = JSON.parse(crudoFavoritas);
      if (Array.isArray(lista)) {
        lista.forEach((id) => {
          const clave = claveInstanciaSegura(id);
          if (clave && !favoritas.includes(clave)) favoritas.push(clave);
        });
      }
    } catch { /* JSON invalido: se ignora */ }
  }
  S.favoritas = favoritas;
  const recientes = {};
  const crudoRecientes = leerAlmacenInstancias(CLAVES_INSTANCIAS_UX.recientes);
  if (crudoRecientes) {
    try {
      const datos = JSON.parse(crudoRecientes);
      if (datos && typeof datos === "object" && !Array.isArray(datos)) {
        Object.keys(datos).forEach((id) => {
          const marca = Number(datos[id]);
          if (id && Number.isFinite(marca) && marca > 0) recientes[id] = marca;
        });
      }
    } catch { /* JSON invalido: se ignora */ }
  }
  S.recientes = recientes;
  const orden = leerAlmacenInstancias(CLAVES_INSTANCIAS_UX.orden);
  S.instanciasOrden = ORDENES_INSTANCIAS.includes(orden) ? orden : "recientes";
  sincronizarControlOrden();
}

// Las claves son siempre `i.id` (estable al renombrar). Si una instancia no
// trae id valido se omite: nunca se usa el nombre como sustituto.
function purgarPreferenciasInstancias() {
  if (!S.instanciasCargadas) return;
  const validas = new Set((S.instancias || []).map((i) => claveInstanciaSegura(i.id)).filter(Boolean));
  const favoritas = (Array.isArray(S.favoritas) ? S.favoritas : []).filter((id) => validas.has(id));
  if (favoritas.length !== (Array.isArray(S.favoritas) ? S.favoritas.length : 0)) {
    S.favoritas = favoritas;
    escribirAlmacenInstancias(CLAVES_INSTANCIAS_UX.favoritas, JSON.stringify(favoritas));
  }
  const previos = S.recientes && typeof S.recientes === "object" ? S.recientes : {};
  const recientes = {};
  let cambio = false;
  Object.keys(previos).forEach((id) => {
    if (validas.has(id)) recientes[id] = previos[id];
    else cambio = true;
  });
  if (cambio) {
    S.recientes = recientes;
    escribirAlmacenInstancias(CLAVES_INSTANCIAS_UX.recientes, JSON.stringify(recientes));
  }
}

function esFavoritaInstancia(id) {
  const clave = claveInstanciaSegura(id);
  return Boolean(clave && Array.isArray(S.favoritas) && S.favoritas.includes(clave));
}

function alternarFavoritaInstancia(id) {
  cargarPreferenciasInstancias();
  const clave = claveInstanciaSegura(id);
  if (!clave) return false;
  const favoritas = Array.isArray(S.favoritas) ? S.favoritas.slice() : [];
  const indice = favoritas.indexOf(clave);
  let ahora;
  if (indice >= 0) {
    favoritas.splice(indice, 1);
    ahora = false;
  } else {
    favoritas.push(clave);
    ahora = true;
  }
  S.favoritas = favoritas;
  escribirAlmacenInstancias(CLAVES_INSTANCIAS_UX.favoritas, JSON.stringify(favoritas));
  return ahora;
}

function marcarRecienteInstancia(id) {
  cargarPreferenciasInstancias();
  const clave = claveInstanciaSegura(id);
  if (!clave) return;
  if (!(S.instancias || []).some((i) => claveInstanciaSegura(i.id) === clave)) return;
  const previos = S.recientes && typeof S.recientes === "object" ? S.recientes : {};
  const marcas = Object.values(previos).map((v) => Number(v)).filter((v) => Number.isFinite(v));
  const ahora = Math.max(Date.now(), (marcas.length ? Math.max(...marcas) : 0) + 1);
  const entradas = Object.keys(previos)
    .filter((k) => k !== clave)
    .map((k) => [k, Number(previos[k]) || 0]);
  entradas.push([clave, ahora]);
  entradas.sort((a, b) => b[1] - a[1]);
  const recortadas = entradas.slice(0, MAX_RECIENTES_INSTANCIAS);
  const recientes = {};
  recortadas.forEach(([k, marca]) => { recientes[k] = marca; });
  S.recientes = recientes;
  escribirAlmacenInstancias(CLAVES_INSTANCIAS_UX.recientes, JSON.stringify(recientes));
}

function compararVersionesInstancia(a, b) {
  const pa = String(a || "").toLowerCase().match(/\d+|[a-z]+/g) || [];
  const pb = String(b || "").toLowerCase().match(/\d+|[a-z]+/g) || [];
  const total = Math.max(pa.length, pb.length);
  for (let k = 0; k < total; k += 1) {
    const xa = pa[k] === undefined ? "" : pa[k];
    const xb = pb[k] === undefined ? "" : pb[k];
    if (xa === xb) continue;
    const da = /^\d+$/.test(xa);
    const db = /^\d+$/.test(xb);
    if (da && db) {
      const d = Number(xa) - Number(xb);
      if (d) return d;
      continue;
    }
    if (da !== db) return da ? 1 : -1;
    if (!xa) return 1;
    if (!xb) return -1;
    return xa < xb ? -1 : 1;
  }
  return 0;
}

// Funcion pura: devuelve una lista nueva, nunca muta `lista` ni S.instancias.
function ordenarInstancias(lista, favoritas, recientes, modo) {
  const favs = new Set((Array.isArray(favoritas) ? favoritas : [])
    .map((id) => claveInstanciaSegura(id))
    .filter(Boolean));
  const rec = recientes && typeof recientes === "object" ? recientes : {};
  const criterio = ORDENES_INSTANCIAS.includes(modo) ? modo : "recientes";
  const porNombre = (a, b) => String(a.nombre || "").localeCompare(String(b.nombre || ""), "es", { sensitivity: "base" });
  return (Array.isArray(lista) ? lista : [])
    .map((instancia, indice) => ({ instancia, indice, clave: claveInstanciaSegura(instancia && instancia.id) }))
    .sort((a, b) => {
      const fa = favs.has(a.clave) ? 0 : 1;
      const fb = favs.has(b.clave) ? 0 : 1;
      if (fa !== fb) return fa - fb;
      let d = 0;
      if (criterio === "nombre") {
        d = porNombre(a.instancia, b.instancia);
      } else if (criterio === "version") {
        const va = a.instancia.mc || a.instancia.version;
        const vb = b.instancia.mc || b.instancia.version;
        d = compararVersionesInstancia(vb, va) || porNombre(a.instancia, b.instancia);
      } else {
        d = (Number(rec[b.clave]) || 0) - (Number(rec[a.clave]) || 0);
      }
      return d || a.indice - b.indice;
    })
    .map((x) => x.instancia);
}

function conectarPreferenciasInstancias() {
  const selector = $("instancias-orden");
  if (!selector) return;
  sincronizarControlOrden();
  selector.addEventListener("change", () => {
    S.instanciasOrden = ORDENES_INSTANCIAS.includes(selector.value) ? selector.value : "recientes";
    escribirAlmacenInstancias(CLAVES_INSTANCIAS_UX.orden, S.instanciasOrden);
    sincronizarControlOrden();
    pintarRail();
  });
}

// Para las capturas visuales: cada estado arranca sin favoritas ni recientes.
function reiniciarPreferenciasInstancias() {
  S.favoritas = [];
  S.recientes = {};
  S.instanciasOrden = "recientes";
  S.preferenciasInstanciasListas = true;
  borrarAlmacenInstancias(CLAVES_INSTANCIAS_UX.favoritas);
  borrarAlmacenInstancias(CLAVES_INSTANCIAS_UX.recientes);
  borrarAlmacenInstancias(CLAVES_INSTANCIAS_UX.orden);
  sincronizarControlOrden();
}
