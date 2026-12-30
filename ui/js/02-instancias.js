// Vespera - rail de instancias, hero y seleccion.
// ------------------------------------------------------------------ instancias
function pintarInicio() {
  pintarRail();
  pintarEstadoTira();
  pintarMundosInicio();
}

function pintarMundosInicio() {
  const caja = $("lista-mundos-inicio");
  const bloque = $("inicio-seguir");
  if (!caja || !bloque) return;
  caja.innerHTML = "";
  const mundos = (S.mundos || []).slice(0, 4);
  bloque.classList.toggle("oculto", !S.activa || !mundos.length);
  if (!S.activa || !mundos.length) return;
  mundos.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta tarjeta-mundo";
    const inicial = String(m.nombre || "M").trim().charAt(0).toUpperCase() || "M";
    const meta = [m.modo || m.version || "", m.jugado || ""].filter(Boolean).join(" · ");
    t.innerHTML = `
      <div class="mundo-izq">
        <span class="mundo-mono" aria-hidden="true">${esc(inicial)}</span>
        <div class="mundo-datos">
          <div class="tarjeta-nombre">${esc(m.nombre || "Mundo")}</div>
          <div class="tarjeta-meta">${esc(meta)}</div>
        </div>
      </div>
      <div class="tarjeta-acciones"><button data-a="jugar">Jugar</button></div>`;
    t.querySelector("button").addEventListener("click", () => entrarMundo(m));
    caja.appendChild(t);
  });
}

function pintarEstadoTira(fase) {
  const i = S.activa;
  const javaNodo = $("estado-java");
  const ramNodo = $("estado-ram");
  if (!javaNodo) return;
  if (fase && ["preparando", "descargando", "arrancando", "instalando"].includes(fase.fase)) {
    S.tiraFase = { fase: fase.fase, detalle: fase.detalle || fase.fase };
  } else {
    S.tiraFase = null;
  }
  if (!i) {
    javaNodo.textContent = "Java · —";
    ramNodo.textContent = "RAM · —";
  } else {
    const mayor = i.java ?? javaDe(i.mc || i.version);
    const exacto = (S.java || []).find((j) => j.mayor === mayor);
    javaNodo.textContent = exacto ? `Java ${mayor} listo` : `Java ${mayor} falta`;
    ramNodo.textContent = `RAM · ${(i.ram / 1024).toFixed(1)} GB`;
  }
  if (typeof pintarDescargasTira === "function") pintarDescargasTira();
}

function tarjetaInstancia(i, alElegir) {
  const clave = claveInstanciaSegura(i.id);
  const tarjeta = document.createElement("div");
  tarjeta.className = `item-instancia${S.activa && i.id === S.activa.id ? " activo" : ""}`;
  tarjeta.dataset.id = clave;
  const principal = document.createElement("button");
  principal.type = "button";
  principal.className = "item-instancia-principal";
  const texto = document.createElement("span");
  texto.className = "item-texto";
  const nombre = document.createElement("span");
  nombre.className = "item-nombre";
  nombre.textContent = i.nombre;
  const meta = document.createElement("span");
  meta.className = "item-meta";
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  meta.textContent = `${i.mc || i.version} · ${NOMBRE_CARGADOR[cargador] || cargador} · ${(i.ram / 1024).toFixed(1)} GB`;
  texto.append(nombre, meta);
  const etiqueta = document.createElement("span");
  etiqueta.className = "item-etiqueta";
  etiqueta.textContent = NOMBRE_CARGADOR[cargador] || "Vanilla";
  principal.append(texto, etiqueta);
  const favorita = esFavoritaInstancia(clave);
  const estrella = document.createElement("button");
  estrella.type = "button";
  estrella.className = "item-fav";
  estrella.dataset.favId = clave;
  estrella.setAttribute("aria-label", "Favorita");
  estrella.setAttribute("aria-pressed", favorita ? "true" : "false");
  estrella.title = favorita ? "Quitar de favoritas" : "Marcar como favorita";
  const icono = document.createElement("span");
  icono.className = "item-fav-icono";
  icono.setAttribute("aria-hidden", "true");
  icono.textContent = favorita ? "★" : "☆";
  estrella.appendChild(icono);
  estrella.addEventListener("click", (e) => {
    e.preventDefault();
    e.stopPropagation();
    const caja = tarjeta.parentElement;
    alternarFavoritaInstancia(clave);
    pintarRail();
    if (!caja) return;
    const botones = caja.querySelectorAll(".item-fav");
    const deNuevo = Array.from(botones).find((b) => b.dataset.favId === clave);
    if (deNuevo) deNuevo.focus({ preventScroll: true });
  });
  tarjeta.addEventListener("click", (e) => {
    if (e.target instanceof Element && e.target.closest(".item-fav")) return;
    alElegir();
  });
  tarjeta.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    abrirMenuInstancia(i.id, e.clientX, e.clientY, principal);
  });
  tarjeta.addEventListener("keydown", (e) => {
    if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) {
      e.preventDefault();
      const r = (e.target instanceof Element ? e.target : tarjeta).getBoundingClientRect();
      abrirMenuInstancia(i.id, r.left + 12, r.top + 16, principal);
    }
  });
  tarjeta.append(principal, estrella);
  return tarjeta;
}

function mostrarTabInstancias(tab, enfocar = false) {
  const clave = tab === "catalogo" ? "catalogo" : "mis";
  S.instanciasTab = clave;
  document.querySelectorAll("#instancias-tabs [data-itab]").forEach((b) => {
    const activo = b.dataset.itab === clave;
    b.classList.toggle("activa", activo);
    b.setAttribute("aria-selected", activo ? "true" : "false");
    b.tabIndex = activo ? 0 : -1;
    if (activo && enfocar) b.focus({ preventScroll: true });
  });
  const mis = $("panel-instancias-mis");
  const catalogo = $("panel-instancias-catalogo");
  if (mis) {
    mis.classList.toggle("oculto", clave !== "mis");
    mis.hidden = clave !== "mis";
  }
  if (catalogo) {
    catalogo.classList.toggle("oculto", clave !== "catalogo");
    catalogo.hidden = clave !== "catalogo";
  }
  const orden = $("instancias-orden");
  if (orden) {
    orden.classList.toggle("oculto", clave !== "mis");
    orden.hidden = clave !== "mis";
  }
}

function pintarRail() {
  cargarPreferenciasInstancias();
  purgarPreferenciasInstancias();
  sincronizarControlOrden();
  const caja = $("lista-instancias");
  const cajaInicio = $("lista-instancias-inicio");
  const todas = S.instancias || [];
  const aguja = String(S.filtro || "").toLowerCase();
  if (caja) caja.innerHTML = "";
  if (cajaInicio) cajaInicio.innerHTML = "";
  $("instancias-cuenta").textContent = `${todas.length} instancia${todas.length === 1 ? "" : "s"}`;

  const filtradas = todas.filter((i) =>
    !aguja || String(i.nombre || "").toLowerCase().includes(aguja)
    || String(i.version || "").toLowerCase().includes(aguja)
    || String(i.mc || "").toLowerCase().includes(aguja));
  const visibles = ordenarInstancias(filtradas, S.favoritas, S.recientes, S.instanciasOrden);

  if (!visibles.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista";
    vacio.textContent = todas.length ? "sin coincidencias" : "todavía no hay instancias · creá una con el asistente";
    if (caja) caja.appendChild(vacio.cloneNode(true));
    if (cajaInicio) cajaInicio.appendChild(vacio);
    return;
  }

  visibles.forEach((i) => {
    const elegir = async () => {
      await seleccionar(i.id);
      mostrarDrawer("inicio");
    };
    if (caja) caja.appendChild(tarjetaInstancia(i, elegir));
    if (cajaInicio) cajaInicio.appendChild(tarjetaInstancia(i, elegir));
  });
}

// ------------------------------------------------------------------ hero
function pintarHero() {
  const i = S.activa;
  if (!i) {
    $("hero-etiqueta").textContent = "Sin instancia";
    $("hero-titulo").textContent = "Tu Minecraft, listo para jugar";
    $("hero-meta").textContent = "creá tu primera instancia y entrá al juego en un par de clics.";
    if ($("hero-cargador")) $("hero-cargador").textContent = "";
    if ($("jugar-caja")) $("jugar-caja").classList.add("oculto");
    if ($("hero-vacio")) $("hero-vacio").classList.remove("oculto");
    const acciones = document.querySelector(".hero-acciones");
    if (acciones) acciones.classList.add("oculto");
    $("jugar-texto").textContent = "Jugar";
    $("jugar").classList.remove("corriendo");
    $("jugar").disabled = true;
    pintarAjustesInstancia();
    pintarMundosInicio();
    if (typeof pintarBadgesMods === "function") pintarBadgesMods();
    document.title = "Vespera";
    return;
  }
  if ($("jugar-caja")) $("jugar-caja").classList.remove("oculto");
  if ($("hero-vacio")) $("hero-vacio").classList.add("oculto");
  const accionesHero = document.querySelector(".hero-acciones");
  if (accionesHero) accionesHero.classList.remove("oculto");
  $("hero-etiqueta").textContent = i.nota || "Instancia";
  $("hero-titulo").textContent = i.nombre;
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  $("hero-meta").textContent = `${i.mc || i.version}  ·  ${(i.ram / 1024).toFixed(1)} GB`;
  if ($("hero-cargador")) {
    $("hero-cargador").textContent = `${NOMBRE_CARGADOR[cargador] || cargador}${i.cargador_version ? " " + i.cargador_version : ""}`;
  }
  pintarAjustesInstancia();
  pintarEstadoTira();
  if (typeof pintarBadgesMods === "function") pintarBadgesMods();
  document.title = `${i.nombre} · Vespera`;
}

function pintarJava() {
  const i = S.activa;
  const nodo = $("ajuste-java");
  const guiado = $("ajuste-java-guiado");
  if (!i) { if (nodo) nodo.textContent = ""; if (guiado) guiado.textContent = ""; return; }
  const mayor = i.java ?? javaDe(i.mc || i.version);
  const exacto = (S.java || []).find((j) => j.mayor === mayor);
  const texto = exacto
    ? `Java ${mayor} disponible · ${exacto.origen === "datos" ? "propio" : "sistema"}`
    : `Java ${mayor} no encontrado · se puede bajar aquí o al jugar`;
  if (nodo) nodo.textContent = texto;
  if (guiado) guiado.textContent = texto;
}

// respaldo por si el motor no manda el campo; el motor manda.
function javaDe(version) {
  const n = String(version || "").match(/\d+(?:\.\d+)*/);
  if (!n) return 21;
  const partes = n[0].split(".").map(Number);
  if (partes[0] >= 26) return 25;
  if (partes[0] === 1) {
    const menor = partes[1] || 0;
    const parche = partes[2] || 0;
    if (menor >= 21) return 21;
    if (menor === 20 && parche >= 5) return 21;
    if (menor >= 18) return 17;
    if (menor === 17) return 16;
    return 8;
  }
  return 21;
}

// ------------------------------------------------------------------ seleccion
async function seleccionar(id) {
  const i = S.instancias.find((x) => x.id === id);
  if (!i) return;
  S.activa = i;
  marcarRecienteInstancia(i.id);
  S.jugando = false;
  S.faltaJava = null;
  S.mundos = [];
  pintarMundosInicio();
  pararSondeo();
  cerrarMenuJugar();
  pintarRail();
  pintarHero();
  pintarAjustesInstancia();
  pintarBoton("jugar", null);
  $("jugar").disabled = false;
  aviso("");
  S.logLineas = [];
  if ($("caja-log")) pintarLog();
  await Promise.all([cargarMundos(), cargarServidores(), cargarMods(), cargarRecursos()]);
  if (S.vista === "registro") cargarLog();
  if (S.vista === "ajustes") {
    pintarAjustesGlobales();
    cargarGpu();
  }
  consultarEstado();
}

async function cargarMundos() {
  if (!S.activa) return;
  try {
    const d = await pedir(`/api/mundos?instancia=${encodeURIComponent(S.activa.id)}`);
    S.mundos = d.mundos || [];
  } catch { S.mundos = []; }
  pintarMundos();
  pintarMundosInicio();
  refrescarMenuJugar();
}

async function cargarServidores() {
  if (!S.activa) return;
  try {
    const d = await pedir(`/api/servidores?instancia=${encodeURIComponent(S.activa.id)}`);
    S.servidores = d.servidores || [];
  } catch { S.servidores = []; }
  pintarServidores();
  refrescarMenuJugar();
}
