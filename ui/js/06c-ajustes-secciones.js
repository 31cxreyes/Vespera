// Vespera - secciones de Ajustes y autoguardado de preferencias globales.

const AUTO_AJUSTES = { esperas: {}, tokens: {}, limpiezas: {}, confirmado: {} };

function pistaAjusteGlobal(id, texto, malo = false, limpiarMs = 0) {
  const pista = $(id);
  if (!pista) return;
  clearTimeout(AUTO_AJUSTES.limpiezas[id]);
  delete AUTO_AJUSTES.limpiezas[id];
  pista.textContent = texto || "";
  pista.classList.toggle("pista-error", Boolean(malo));
  if (texto && limpiarMs > 0) {
    AUTO_AJUSTES.limpiezas[id] = setTimeout(() => {
      const actual = $(id);
      if (actual && actual.textContent === texto) actual.textContent = "";
    }, limpiarMs);
  }
}

function ajustesTabsVisibles() {
  return Array.from(document.querySelectorAll("#ajustes-tabs [role='tab']"))
    .filter((b) => !b.classList.contains("oculto"));
}

function mostrarSeccionAjustes(id, enfocar = false) {
  const tabs = ajustesTabsVisibles();
  if (!tabs.length) return;
  let activo = tabs.find((b) => b.dataset.ajustesSeccion === id);
  if (!activo) activo = tabs.find((b) => b.dataset.ajustesSeccion === S.ajustesSeccion);
  if (!activo) activo = tabs[0];
  const anterior = S.ajustesSeccion;
  S.ajustesSeccion = activo.dataset.ajustesSeccion;
  if (anterior && anterior !== S.ajustesSeccion && typeof ocultarEnlaceTelefono === "function") {
    ocultarEnlaceTelefono();
  }
  if (S.ajustesSeccion === "telefono" && anterior !== "telefono"
      && typeof cargarTelefonos === "function") {
    cargarTelefonos();
  }
  tabs.forEach((b) => {
    const esActivo = b === activo;
    b.classList.toggle("activa", esActivo);
    b.setAttribute("aria-selected", esActivo ? "true" : "false");
    b.tabIndex = esActivo ? 0 : -1;
  });
  document.querySelectorAll("#vista-ajustes [role='tabpanel']").forEach((panel) => {
    panel.classList.toggle("activa", panel.id === activo.getAttribute("aria-controls"));
  });
  if (enfocar) activo.focus();
}

function actualizarSeccionesAjustes() {
  const experto = S.modo === "experto";
  document.querySelectorAll("#ajustes-tabs [role='tab']").forEach((b) => {
    const visible = b.dataset.soloExperto !== "1" || experto;
    b.classList.toggle("oculto", !visible);
    if (!visible) {
      b.classList.remove("activa");
      b.setAttribute("aria-selected", "false");
      b.tabIndex = -1;
    }
  });
  mostrarSeccionAjustes(S.ajustesSeccion);
}

function conectarAjustesSecciones() {
  const barra = $("ajustes-tabs");
  if (!barra) return;
  barra.addEventListener("click", (e) => {
    const boton = e.target instanceof Element ? e.target.closest("[role='tab']") : null;
    if (!boton || !barra.contains(boton)) return;
    mostrarSeccionAjustes(boton.dataset.ajustesSeccion);
  });
  barra.addEventListener("keydown", (e) => {
    const boton = e.target instanceof Element ? e.target.closest("[role='tab']") : null;
    if (!boton || !barra.contains(boton)) return;
    const tabs = ajustesTabsVisibles();
    const i = tabs.indexOf(boton);
    if (i < 0) return;
    let destino = null;
    if (e.key === "ArrowRight") destino = tabs[(i + 1) % tabs.length];
    else if (e.key === "ArrowLeft") destino = tabs[(i - 1 + tabs.length) % tabs.length];
    else if (e.key === "Home") destino = tabs[0];
    else if (e.key === "End") destino = tabs[tabs.length - 1];
    if (!destino) return;
    e.preventDefault();
    mostrarSeccionAjustes(destino.dataset.ajustesSeccion, true);
  });
}

async function guardarModoInterfaz() {
  const selector = $("ajuste-modo-interfaz");
  if (!selector) return;
  const elegido = selector.value === "experto" ? "experto" : "guiado";
  if (AUTO_AJUSTES.confirmado.modo === undefined) {
    AUTO_AJUSTES.confirmado.modo = S.ajustes.modo === "experto" ? "experto" : "guiado";
  }
  const token = (AUTO_AJUSTES.tokens.modo || 0) + 1;
  AUTO_AJUSTES.tokens.modo = token;
  S.ajustes = { ...S.ajustes, modo: elegido };
  aplicarModoInterfaz();
  pistaAjusteGlobal("ajuste-modo-estado", "Guardando…");
  try {
    const d = await enviar("/api/ajustes", { modo: elegido });
    if (AUTO_AJUSTES.tokens.modo !== token) return;
    const respuesta = d && d.ajustes && typeof d.ajustes === "object" ? d.ajustes : {};
    const confirmado = respuesta.modo === "experto" || respuesta.modo === "guiado" ? respuesta.modo : elegido;
    AUTO_AJUSTES.confirmado.modo = confirmado;
    S.ajustes = { ...S.ajustes, ...respuesta, modo: confirmado };
    selector.value = confirmado;
    aplicarModoInterfaz();
    pistaAjusteGlobal("ajuste-modo-estado", "Guardado", false, 2600);
  } catch (e) {
    if (AUTO_AJUSTES.tokens.modo !== token) return;
    const anterior = AUTO_AJUSTES.confirmado.modo === "experto" ? "experto" : "guiado";
    S.ajustes = { ...S.ajustes, modo: anterior };
    selector.value = anterior;
    aplicarModoInterfaz();
    pistaAjusteGlobal("ajuste-modo-estado", "No se pudo guardar", true);
    aviso(String(e.message), true);
  }
}

function programarGuardadoCristal() {
  const caja = $("ajuste-cristal");
  if (!caja) return;
  const valor = Boolean(caja.checked);
  if (AUTO_AJUSTES.confirmado.cristal === undefined) {
    AUTO_AJUSTES.confirmado.cristal = S.ajustes.cristal !== false;
  }
  S.ajustes = { ...S.ajustes, cristal: valor };
  aplicarCristal(valor);
  pistaAjusteGlobal("ajuste-cristal-estado", "Guardando…");
  clearTimeout(AUTO_AJUSTES.esperas.cristal);
  AUTO_AJUSTES.esperas.cristal = setTimeout(() => guardarCristal(valor), 180);
}

async function guardarCristal(valor) {
  clearTimeout(AUTO_AJUSTES.esperas.cristal);
  const token = (AUTO_AJUSTES.tokens.cristal || 0) + 1;
  AUTO_AJUSTES.tokens.cristal = token;
  try {
    const d = await enviar("/api/ajustes", { cristal: Boolean(valor) });
    if (AUTO_AJUSTES.tokens.cristal !== token) return;
    const respuesta = d && d.ajustes && typeof d.ajustes === "object" ? d.ajustes : {};
    const confirmado = typeof respuesta.cristal === "boolean" ? respuesta.cristal : Boolean(valor);
    AUTO_AJUSTES.confirmado.cristal = confirmado;
    S.ajustes = { ...S.ajustes, ...respuesta, cristal: confirmado };
    if ($("ajuste-cristal")) $("ajuste-cristal").checked = confirmado;
    aplicarCristal(confirmado);
    pistaAjusteGlobal("ajuste-cristal-estado", "Guardado", false, 2600);
  } catch (e) {
    if (AUTO_AJUSTES.tokens.cristal !== token) return;
    const anterior = AUTO_AJUSTES.confirmado.cristal !== false;
    S.ajustes = { ...S.ajustes, cristal: anterior };
    if ($("ajuste-cristal")) $("ajuste-cristal").checked = anterior;
    aplicarCristal(anterior);
    pistaAjusteGlobal("ajuste-cristal-estado", "No se pudo guardar", true);
    aviso(String(e.message), true);
  }
}
