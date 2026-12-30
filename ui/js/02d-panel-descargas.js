// Vespera - panel persistente de descargas: tareas reales, historial y reintento.
const DL = {
  tareas: [],
  historial: [],
  secuencia: 0,
  abierto: false,
  retorno: null,
};

const CLAVE_DESCARGAS = "vespera.descargas.historial";
const MAX_HISTORIAL_DESCARGAS = 16;
const MAX_TAREAS_DESCARGAS = 24;

const TIPOS_DESCARGAS = {
  mod: "Mod",
  pack: "Modpack",
  recurso: "Recurso",
  shader: "Shader",
  java: "Java",
  cargador: "Cargador",
  actualizador: "Actualizador",
  otro: "Descarga",
};

const ESTADOS_DESCARGAS = {
  activa: "en curso",
  ok: "lista",
  error: "error",
  cancelada: "cancelada",
};

function dlRecortar(texto, max) {
  const limpio = String(texto ?? "").replace(/\s+/g, " ").trim();
  if (limpio.length <= max) return limpio;
  return `${limpio.slice(0, Math.max(1, max - 1)).trimEnd()}…`;
}

function dlNormalizarTipo(tipo) {
  return Object.prototype.hasOwnProperty.call(TIPOS_DESCARGAS, tipo) ? tipo : "otro";
}

function dlNormalizarRegistro(x) {
  if (!x || typeof x !== "object") return null;
  if (typeof x.id !== "string" || !x.id) return null;
  const estado = ["ok", "error", "cancelada"].includes(x.estado) ? x.estado : "error";
  return {
    id: x.id.slice(0, 80),
    tipo: dlNormalizarTipo(x.tipo),
    titulo: dlRecortar(x.titulo || TIPOS_DESCARGAS[dlNormalizarTipo(x.tipo)], 160),
    detalle: dlRecortar(x.detalle || "", 200),
    estado,
    cuando: Number(x.cuando) || 0,
  };
}

function dlLeerHistorial() {
  try {
    if (typeof localStorage === "undefined") return [];
    const crudo = localStorage.getItem(CLAVE_DESCARGAS);
    if (!crudo) return [];
    const lista = JSON.parse(crudo);
    if (!Array.isArray(lista)) return [];
    return lista.slice(0, MAX_HISTORIAL_DESCARGAS).map(dlNormalizarRegistro).filter(Boolean);
  } catch { return []; }
}

function dlGuardarHistorial() {
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.setItem(CLAVE_DESCARGAS, JSON.stringify(DL.historial.slice(0, MAX_HISTORIAL_DESCARGAS)));
  } catch { /* almacenamiento bloqueado o lleno: el historial sigue en memoria */ }
}

function dlCargarHistorial() {
  DL.historial = dlLeerHistorial();
  pintarDescargas();
}

function dlHora(cuando) {
  const t = Number(cuando) || 0;
  if (!t) return "";
  try {
    return new Date(t).toLocaleString("es", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  } catch { return ""; }
}

function dlCrear(tipo, titulo, opciones = {}) {
  const claveTipo = dlNormalizarTipo(tipo);
  const tarea = {
    id: `dl-${Date.now().toString(36)}-${(DL.secuencia += 1)}`,
    tipo: claveTipo,
    titulo: dlRecortar(titulo || TIPOS_DESCARGAS[claveTipo], 160),
    detalle: dlRecortar(opciones.detalle || "", 200),
    estado: "activa",
    cuando: Date.now(),
    reintentar: typeof opciones.reintentar === "function" ? opciones.reintentar : null,
  };
  DL.tareas.unshift(tarea);
  if (DL.tareas.length > MAX_TAREAS_DESCARGAS) DL.tareas.length = MAX_TAREAS_DESCARGAS;
  pintarDescargas();
  return tarea;
}

function dlActualizar(tarea, detalle) {
  if (!tarea || tarea.estado !== "activa" || !DL.tareas.includes(tarea)) return;
  const texto = dlRecortar(detalle || "", 200);
  if (texto === tarea.detalle) return;
  tarea.detalle = texto;
  pintarDescargas();
}

function dlCerrar(tarea, estado, detalle = "") {
  if (!tarea || tarea.estado !== "activa" || !DL.tareas.includes(tarea)) return;
  tarea.estado = estado === "ok" ? "ok" : (estado === "cancelada" ? "cancelada" : "error");
  if (detalle) tarea.detalle = dlRecortar(detalle, 200);
  tarea.cuando = Date.now();
  if (tarea.estado !== "cancelada") {
    DL.historial.unshift({
      id: tarea.id,
      tipo: tarea.tipo,
      titulo: tarea.titulo,
      detalle: tarea.detalle,
      estado: tarea.estado,
      cuando: tarea.cuando,
    });
    DL.historial = DL.historial.slice(0, MAX_HISTORIAL_DESCARGAS);
    dlGuardarHistorial();
  }
  pintarDescargas();
}

function dlActivas() {
  return DL.tareas.filter((t) => t.estado === "activa");
}

function dlReintentar(id) {
  const tarea = DL.tareas.find((t) => t.id === id && t.estado === "error");
  if (!tarea) return false;
  const intento = tarea.reintentar;
  if (typeof intento !== "function") {
    aviso("esta descarga no se puede reintentar desde el launcher", true);
    return false;
  }
  const activasAntes = new Set(DL.tareas.filter((t) => t.estado === "activa").map((t) => t.id));
  let r;
  try {
    r = intento();
  } catch (e) {
    aviso(String((e && e.message) || e), true);
    return false;
  }
  // Solo se borra el fallo si el reintento realmente arrancó una tarea nueva;
  // si el callback canceló o no pudo empezar, el error sigue visible.
  const nueva = DL.tareas.find((t) => t !== tarea && t.estado === "activa" && !activasAntes.has(t.id));
  const arranco = Boolean(nueva)
    || Boolean(r && typeof r === "object" && r.estado === "activa" && DL.tareas.includes(r));
  if (!arranco) {
    aviso("no se pudo iniciar el reintento", true);
    if (r && typeof r.catch === "function") {
      r.catch((e) => aviso(String((e && e.message) || e), true));
    }
    return false;
  }
  DL.tareas = DL.tareas.filter((t) => t !== tarea);
  DL.historial = DL.historial.filter((h) => h.id !== id);
  dlGuardarHistorial();
  pintarDescargas();
  if (r && typeof r.catch === "function") {
    r.catch((e) => aviso(String((e && e.message) || e), true));
  }
  return true;
}

function dlLimpiarHistorial() {
  DL.historial = [];
  dlGuardarHistorial();
  pintarDescargas();
}

function pintarDescargasTira() {
  const nodo = $("estado-descarga");
  if (!nodo) return;
  const activas = (typeof DL !== "undefined" ? DL.tareas : []).filter((t) => t.estado === "activa");
  const boton = $("abrir-descargas");
  if (activas.length) {
    const primera = activas[0];
    nodo.textContent = activas.length === 1
      ? dlRecortar(primera.detalle || primera.titulo, 48)
      : `${activas.length} descargas en curso · ${dlRecortar(primera.titulo, 28)}`;
  } else if (S.tiraFase) {
    nodo.textContent = dlRecortar(S.tiraFase.detalle || S.tiraFase.fase, 60);
  } else {
    nodo.textContent = "Sin descargas";
  }
  if (boton) {
    boton.classList.toggle("tira-descargas-activa", activas.length > 0);
    boton.title = activas.length
      ? `${activas.length} descarga${activas.length === 1 ? "" : "s"} en curso · ver panel`
      : "Ver historial de descargas";
  }
}

function dlNodoItem(tarea, esHistorial) {
  const estado = tarea.estado;
  const fila = document.createElement("div");
  fila.className = "dl-item";
  fila.dataset.estado = estado;
  const datos = document.createElement("div");
  datos.className = "dl-item-datos";
  const cabeza = document.createElement("div");
  cabeza.className = "dl-item-cabeza";
  const tipo = document.createElement("span");
  tipo.className = "dl-tipo";
  tipo.textContent = TIPOS_DESCARGAS[dlNormalizarTipo(tarea.tipo)];
  const est = document.createElement("span");
  est.className = "dl-estado";
  est.textContent = ESTADOS_DESCARGAS[estado] || estado;
  cabeza.append(tipo, est);
  const titulo = document.createElement("div");
  titulo.className = "dl-item-titulo";
  titulo.textContent = tarea.titulo;
  datos.append(cabeza, titulo);
  const pie = [];
  if (tarea.detalle) pie.push(tarea.detalle);
  if (esHistorial) {
    const hora = dlHora(tarea.cuando);
    if (hora) pie.push(hora);
  }
  if (pie.length) {
    const detalle = document.createElement("div");
    detalle.className = "dl-item-detalle";
    detalle.textContent = pie.join(" · ");
    datos.appendChild(detalle);
  }
  fila.appendChild(datos);
  if (estado === "error") {
    const original = esHistorial ? DL.tareas.find((t) => t.id === tarea.id) : tarea;
    const reintento = original && original.estado === "error" ? original.reintentar : null;
    // El historial cargado tras recargar no conserva el cierre de reintento:
    // sin accion real no se ofrece un boton muerto.
    if (typeof reintento === "function") {
      const acciones = document.createElement("div");
      acciones.className = "dl-item-acciones";
      const boton = document.createElement("button");
      boton.type = "button";
      boton.className = "mini";
      boton.dataset.reintentar = tarea.id;
      boton.textContent = "Reintentar";
      boton.setAttribute("aria-label", `Reintentar ${tarea.titulo}`);
      acciones.appendChild(boton);
      fila.appendChild(acciones);
    } else if (esHistorial) {
      const nota = document.createElement("span");
      nota.className = "dl-item-nota";
      nota.textContent = "sin reintento (sesión anterior)";
      fila.appendChild(nota);
    }
  }
  return fila;
}

function pintarDescargas() {
  pintarDescargasTira();
  const modal = $("modal-descargas");
  if (!modal || modal.hidden) return;
  const activasCaja = $("dl-activas");
  const historialCaja = $("dl-historial");
  if (!activasCaja || !historialCaja) return;
  const activoAntes = document.activeElement;
  const focoReintentar = activoAntes instanceof HTMLElement && activoAntes.dataset
    ? (activoAntes.dataset.reintentar || "") : "";
  const activas = dlActivas();
  activasCaja.textContent = "";
  if (!activas.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista dl-vacio";
    vacio.textContent = "No hay descargas en curso.";
    activasCaja.appendChild(vacio);
  } else {
    activas.forEach((t) => activasCaja.appendChild(dlNodoItem(t, false)));
  }
  historialCaja.textContent = "";
  if (!DL.historial.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista dl-vacio";
    vacio.textContent = "Todavía no hay descargas terminadas.";
    historialCaja.appendChild(vacio);
  } else {
    DL.historial.forEach((h) => historialCaja.appendChild(dlNodoItem(h, true)));
  }
  const resumen = $("dl-resumen");
  if (resumen) {
    resumen.textContent = activas.length
      ? `${activas.length} en curso · ${DL.historial.length} en el historial`
      : `Sin descargas en curso · ${DL.historial.length} en el historial`;
  }
  const limpiar = $("dl-limpiar");
  if (limpiar) limpiar.disabled = !DL.historial.length;
  if (focoReintentar) {
    const destino = Array.from(modal.querySelectorAll("[data-reintentar]"))
      .find((b) => b.dataset.reintentar === focoReintentar);
    if (destino) destino.focus({ preventScroll: true });
  }
}

function dlEnfocables() {
  const caja = document.querySelector("#modal-descargas .dl-caja");
  if (!caja) return [];
  return Array.from(caja.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
  )).filter((el) => !el.disabled && !el.hidden && el.getClientRects().length > 0);
}

function dlRetornoEnfocable(el) {
  return el instanceof HTMLElement && el !== document.body
    && document.contains(el) && el.getClientRects().length > 0;
}

function abrirDescargas() {
  const modal = $("modal-descargas");
  if (!modal || !modal.hidden) return;
  if (typeof cerrarPaleta === "function" && PA.abierto) cerrarPaleta(false);
  if (typeof cerrarAtajos === "function" && AT.abierto) cerrarAtajos(false);
  if (typeof cerrarMenuInstancia === "function") cerrarMenuInstancia(false);
  const activo = document.activeElement;
  DL.retorno = dlRetornoEnfocable(activo) ? activo : null;
  modal.hidden = false;
  DL.abierto = true;
  const boton = $("abrir-descargas");
  if (boton) boton.setAttribute("aria-expanded", "true");
  pintarDescargas();
  const destino = $("dl-activas").querySelector("button")
    || $("dl-historial").querySelector("button:not([disabled])")
    || $("dl-cerrar");
  if (destino) destino.focus({ preventScroll: true });
}

function cerrarDescargas(devolverFoco = false) {
  const modal = $("modal-descargas");
  if (!modal || modal.hidden) return;
  modal.hidden = true;
  DL.abierto = false;
  const boton = $("abrir-descargas");
  if (boton) boton.setAttribute("aria-expanded", "false");
  const retorno = DL.retorno;
  DL.retorno = null;
  if (!devolverFoco) return;
  const destino = dlRetornoEnfocable(retorno) ? retorno : boton;
  if (destino) destino.focus({ preventScroll: true });
}

function trampaFocoDescargas(evento) {
  const modal = $("modal-descargas");
  if (!modal || modal.hidden) return false;
  if (evento.key === "Escape") {
    evento.preventDefault();
    cerrarDescargas(true);
    return true;
  }
  if (evento.key !== "Tab") return false;
  const lista = dlEnfocables();
  if (!lista.length) {
    evento.preventDefault();
    return true;
  }
  const primero = lista[0];
  const ultimo = lista[lista.length - 1];
  const activo = document.activeElement;
  if (evento.shiftKey && (activo === primero || !lista.includes(activo))) {
    evento.preventDefault();
    ultimo.focus();
  } else if (!evento.shiftKey && (activo === ultimo || !lista.includes(activo))) {
    evento.preventDefault();
    primero.focus();
  }
  return true;
}

function conectarDescargas() {
  const abrir = $("abrir-descargas");
  const modal = $("modal-descargas");
  if (!abrir || !modal) return;
  abrir.addEventListener("click", abrirDescargas);
  $("dl-cerrar").addEventListener("click", () => cerrarDescargas(true));
  modal.addEventListener("pointerdown", (e) => {
    if (e.target === modal) cerrarDescargas(true);
  });
  $("dl-limpiar").addEventListener("click", dlLimpiarHistorial);
  modal.addEventListener("click", (e) => {
    const boton = e.target instanceof Element ? e.target.closest("[data-reintentar]") : null;
    if (!boton) return;
    dlReintentar(boton.dataset.reintentar);
    if (!(document.activeElement instanceof HTMLElement) || document.activeElement === document.body) {
      const cerrar = $("dl-cerrar");
      if (cerrar) cerrar.focus({ preventScroll: true });
    }
  });
  dlCargarHistorial();
}

// Para las capturas visuales: panel cerrado, sin tareas ni historial guardado.
function reiniciarDescargas() {
  cerrarDescargas(false);
  DL.tareas = [];
  DL.historial = [];
  DL.secuencia = 0;
  try {
    if (typeof localStorage !== "undefined") localStorage.removeItem(CLAVE_DESCARGAS);
  } catch { /* nada */ }
  pintarDescargasTira();
  pintarDescargas();
}
