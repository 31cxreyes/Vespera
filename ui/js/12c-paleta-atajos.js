// Vespera - paleta rapida (Ctrl+K / Cmd+K) y hoja de atajos (?).
const PA = {
  abierto: false,
  retorno: null,
  comandos: [],
  visibles: [],
  activo: 0,
};

const AT = {
  abierto: false,
  retorno: null,
};

const VISTAS_PALETA = [
  "inicio", "instancias", "mundos", "servidores", "local", "mods", "registro", "musica", "ajustes",
];

const ICONOS_VISTA_PALETA = {
  inicio: "inicio", instancias: "instancias", mundos: "mundos", servidores: "servidores",
  local: "local", mods: "mods", registro: "registro", musica: "musica", ajustes: "ajustes",
};

function normalizarBusquedaPaleta(texto) {
  const crudo = String(texto ?? "");
  const sinAcentos = typeof crudo.normalize === "function"
    ? crudo.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    : crudo;
  return sinAcentos.toLowerCase().replace(/\s+/g, " ").trim();
}

function etiquetaCargadorPaleta(cargador) {
  return NOMBRE_CARGADOR[cargador] || cargador || "";
}

function paletaComandos() {
  const comandos = [];
  const agregar = (grupo, titulo, pista, ejecutar, extra = {}) => {
    comandos.push({
      id: extra.id || "",
      grupo,
      titulo: String(titulo || ""),
      pista: String(pista || ""),
      icono: extra.icono || "",
      ejecutar,
    });
  };

  VISTAS_PALETA.filter((v) => vistaPermitida(v)).forEach((v) => {
    agregar("Ir", `Ir a ${TITULOS_VISTA[v]}`, "Cambiar de sección", () => mostrarDrawer(v), {
      id: `vista-${v}`, icono: ICONOS_VISTA_PALETA[v] || "",
    });
  });

  agregar("Acciones", "Ver descargas", "Panel de descargas e historial", () => abrirDescargas(), { id: "ver-descargas" });
  if ((typeof DL !== "undefined" ? DL.historial : []).length) {
    agregar("Acciones", "Limpiar historial de descargas", `${DL.historial.length} registro${DL.historial.length === 1 ? "" : "s"}`, () => {
      dlLimpiarHistorial();
      aviso("historial de descargas limpio");
    }, { id: "limpiar-descargas" });
  }
  agregar("Acciones", "Nueva instancia", "Abrir el asistente", () => abrirWizard("nueva"), { id: "nueva-instancia" });
  agregar("Acciones", "Importar modpack", "Desde .mrpack o .zip", () => {
    mostrarDrawer("instancias");
    mostrarTabInstancias("mis");
    const input = $("archivo-pack");
    if (input) input.click();
  }, { id: "importar-pack" });
  agregar("Acciones", "Buscar actualizaciones de mods", "Consultar Modrinth", () => {
    mostrarDrawer("mods");
    cargarActualizacionesMods();
  }, { id: "buscar-mods" });
  agregar("Acciones", "Comprobar actualización de Vespera", "Consultar GitHub", () => {
    mostrarDrawer("ajustes");
    mostrarSeccionAjustes("cuenta", true);
    if (typeof AZ !== "undefined" && (AZ.cargando || AZ.descargando)) {
      aviso("ya hay una comprobación o descarga de Vespera en curso");
      return;
    }
    comprobarActualizacion(true);
  }, { id: "comprobar-vespera" });
  if (S.activa) {
    agregar("Acciones", "Abrir carpeta de la instancia", S.activa.nombre || "", async () => {
      try {
        await enviar("/api/abrir", { instancia: S.activa.id, que: "juego" });
      } catch (e) { aviso(String(e.message), true); }
    }, { id: "abrir-carpeta" });
  }
  agregar("Acciones", "Ver atajos de teclado", "Hoja de atajos (?)", () => abrirAtajos(), { id: "ver-atajos" });

  if (vistaPermitida("ajustes")) {
    const secciones = [["cuenta", "Cuenta"], ["apariencia", "Apariencia"], ["instancia", "Instancia"], ["telefono", "Teléfono"]];
    if (S.ajustes.modo === "experto") secciones.push(["avanzado", "Avanzado"]);
    secciones.forEach(([id, nombre]) => {
      agregar("Ajustes", `Ajustes · ${nombre}`, "Abrir sección de Ajustes", () => {
        mostrarDrawer("ajustes");
        mostrarSeccionAjustes(id, true);
      }, { id: `ajustes-${id}` });
    });
  }

  const instancias = ordenarInstancias(S.instancias || [], S.favoritas, S.recientes, S.instanciasOrden);
  instancias.forEach((i) => {
    const clave = claveInstanciaSegura(i.id);
    if (!clave) return;
    const version = i.version || i.mc || "";
    const cargador = etiquetaCargadorPaleta(i.cargador);
    const pista = [version, cargador].filter(Boolean).join(" · ");
    agregar("Instancias", `Abrir ${i.nombre}`, pista, async () => {
      await seleccionar(i.id);
      mostrarDrawer("inicio");
    }, { id: `instancia-${clave}` });
    const jugandoAqui = Boolean(S.jugando && S.activa && S.activa.id === i.id);
    agregar("Instancias", `${jugandoAqui ? "Cerrar juego" : "Jugar"} en ${i.nombre}`, pista ? `${pista} · ${jugandoAqui ? "cerrar el juego" : "abrir menú del juego"}` : (jugandoAqui ? "cerrar el juego" : "abrir menú del juego"), async () => {
      if (!S.activa || S.activa.id !== i.id) await seleccionar(i.id);
      if (S.activa && S.activa.id === i.id) await jugarMenu();
    }, { id: `jugar-${clave}`, icono: "jugar" });
    agregar("Instancias", `Ajustes de ${i.nombre}`, "Versión, RAM, Java y cargador", async () => {
      if (!S.activa || S.activa.id !== i.id) await seleccionar(i.id);
      mostrarDrawer("ajustes");
      mostrarSeccionAjustes("instancia", true);
    }, { id: `ajustes-instancia-${clave}` });
    const favorita = esFavoritaInstancia(clave);
    agregar("Instancias", `${favorita ? "Quitar de favoritas" : "Marcar como favorita"} · ${i.nombre}`, "Favoritas de Mis instancias", () => {
      alternarFavoritaInstancia(clave);
      pintarRail();
    }, { id: `favorita-${clave}` });
  });

  if (S.activa) {
    (S.mundos || []).forEach((m) => {
      agregar("Mundos", `Entrar a ${m.nombre}`, [m.version || "", m.jugado || ""].filter(Boolean).join(" · "), () => {
        entrarMundo(m);
      }, { id: `mundo-${m.carpeta || m.nombre}`, icono: "mundos" });
    });
    (S.servidores || []).forEach((s) => {
      agregar("Servidores", `Conectar a ${s.nombre}`, s.ip || "", () => {
        conectarServidor(s);
      }, { id: `servidor-${s.nombre}`, icono: "servidores" });
    });
  }

  return comandos;
}

const MAX_PALETA_VISIBLES = 80;

function paletaFiltrar() {
  const consulta = normalizarBusquedaPaleta(PA.filtro);
  const palabras = consulta ? consulta.split(" ") : [];
  const filtrados = PA.comandos.filter((c) => {
    if (!palabras.length) return true;
    const texto = normalizarBusquedaPaleta(`${c.grupo} ${c.titulo} ${c.pista}`);
    return palabras.every((p) => texto.includes(p));
  });
  PA.total = filtrados.length;
  PA.truncado = filtrados.length > MAX_PALETA_VISIBLES;
  PA.visibles = filtrados.slice(0, MAX_PALETA_VISIBLES);
  if (PA.activo >= PA.visibles.length) PA.activo = 0;
  if (PA.activo < 0) PA.activo = 0;
}

function pintarPaleta() {
  paletaFiltrar();
  const lista = $("paleta-lista");
  const input = $("paleta-q");
  const pista = $("paleta-pista");
  if (!lista || !input) return;
  lista.textContent = "";
  const hay = PA.visibles.length > 0;
  lista.hidden = !hay;
  input.setAttribute("aria-expanded", hay ? "true" : "false");
  if (!hay) {
    input.removeAttribute("aria-activedescendant");
  } else {
    PA.visibles.forEach((cmd, indice) => {
      const op = document.createElement("div");
      op.className = `paleta-item${indice === PA.activo ? " activo" : ""}`;
      op.id = `paleta-op-${indice}`;
      op.setAttribute("role", "option");
      op.setAttribute("aria-selected", indice === PA.activo ? "true" : "false");
      op.dataset.indice = String(indice);
      op.dataset.comando = cmd.id;
      const grupo = document.createElement("span");
      grupo.className = "paleta-item-grupo";
      grupo.textContent = cmd.grupo;
      const titulo = document.createElement("span");
      titulo.className = "paleta-item-titulo";
      titulo.textContent = cmd.titulo;
      const extra = document.createElement("span");
      extra.className = "paleta-item-pista";
      extra.textContent = cmd.pista;
      op.append(grupo, titulo, extra);
      op.addEventListener("pointermove", () => {
        if (PA.activo === indice) return;
        PA.activo = indice;
        pintarPaletaActivo();
      });
      op.addEventListener("click", () => ejecutarComandoPaleta(PA.visibles[indice]));
      lista.appendChild(op);
    });
    input.setAttribute("aria-activedescendant", `paleta-op-${PA.activo}`);
  }
  if (pista) {
    const tope = PA.truncado ? ` de ${PA.total} · refiná la búsqueda para ver el resto` : "";
    pista.textContent = hay
      ? `${PA.visibles.length} comando${PA.visibles.length === 1 ? "" : "s"}${tope} · ↑ ↓ para elegir · Enter para ejecutar · Esc para cerrar`
      : "Sin comandos para esa búsqueda.";
  }
}

function pintarPaletaActivo() {
  const lista = $("paleta-lista");
  const input = $("paleta-q");
  if (!lista) return;
  Array.from(lista.children).forEach((op, indice) => {
    const activo = indice === PA.activo;
    op.classList.toggle("activo", activo);
    op.setAttribute("aria-selected", activo ? "true" : "false");
    if (activo && input) {
      input.setAttribute("aria-activedescendant", op.id);
      if (typeof op.scrollIntoView === "function") op.scrollIntoView({ block: "nearest" });
    }
  });
}

function moverPaletaActivo(paso) {
  if (!PA.visibles.length) return;
  const total = PA.visibles.length;
  PA.activo = (PA.activo + paso + total) % total;
  pintarPaletaActivo();
}

function paletaEnfocables() {
  const caja = document.querySelector("#modal-paleta .paleta-caja");
  if (!caja) return [];
  return Array.from(caja.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
  )).filter((el) => !el.disabled && !el.hidden && el.getClientRects().length > 0);
}

function retornoEnfocable(el) {
  return el instanceof HTMLElement && el !== document.body
    && document.contains(el) && el.getClientRects().length > 0;
}

function ejecutarComandoPaleta(cmd) {
  if (!cmd) return;
  const retorno = PA.retorno;
  cerrarPaleta(false);
  PA.retorno = null;
  // Devolver el foco al disparador antes de ejecutar: si el comando abre un
  // panel (descargas, atajos), ese panel guarda un retorno valido.
  if (retornoEnfocable(retorno)) retorno.focus({ preventScroll: true });
  try {
    const r = cmd.ejecutar();
    if (r && typeof r.catch === "function") {
      r.catch((e) => aviso(String((e && e.message) || e), true));
    }
  } catch (e) {
    aviso(String((e && e.message) || e), true);
  }
  setTimeout(() => {
    const activo = document.activeElement;
    if (!activo || activo === document.body) {
      const destino = retornoEnfocable(retorno) ? retorno : $("abrir-paleta");
      if (destino) destino.focus({ preventScroll: true });
    }
  }, 0);
}

function abrirPaleta() {
  const modal = $("modal-paleta");
  if (!modal || PA.abierto) return;
  if (typeof personalizarAbierto === "function" && personalizarAbierto()) cerrarPersonalizar(false);
  if (typeof cerrarDescargas === "function" && DL && DL.abierto) cerrarDescargas(false);
  if (typeof cerrarAtajos === "function" && AT.abierto) cerrarAtajos(false);
  if (typeof cerrarMenuInstancia === "function") cerrarMenuInstancia(false);
  if (typeof cerrarMenuJugar === "function") cerrarMenuJugar();
  const activo = document.activeElement;
  PA.retorno = retornoEnfocable(activo) ? activo : null;
  PA.comandos = paletaComandos();
  PA.filtro = "";
  PA.activo = 0;
  PA.abierto = true;
  modal.hidden = false;
  const input = $("paleta-q");
  input.value = "";
  pintarPaleta();
  input.focus({ preventScroll: true });
}

function cerrarPaleta(devolverFoco = true) {
  const modal = $("modal-paleta");
  if (!modal || !PA.abierto) return;
  modal.hidden = true;
  PA.abierto = false;
  const retorno = PA.retorno;
  PA.retorno = null;
  if (!devolverFoco) return;
  const destino = retornoEnfocable(retorno) ? retorno : $("abrir-paleta");
  if (destino) destino.focus({ preventScroll: true });
}

function trampaFocoPaleta(evento) {
  if (!PA.abierto) return false;
  const key = evento.key;
  if (key === "Escape") {
    evento.preventDefault();
    cerrarPaleta(true);
    return true;
  }
  if (key === "Tab") {
    const lista = paletaEnfocables();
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
  if (key === "ArrowDown") {
    evento.preventDefault();
    moverPaletaActivo(1);
    return true;
  }
  if (key === "ArrowUp") {
    evento.preventDefault();
    moverPaletaActivo(-1);
    return true;
  }
  if (key === "Home" && PA.visibles.length) {
    evento.preventDefault();
    PA.activo = 0;
    pintarPaletaActivo();
    return true;
  }
  if (key === "End" && PA.visibles.length) {
    evento.preventDefault();
    PA.activo = PA.visibles.length - 1;
    pintarPaletaActivo();
    return true;
  }
  if (key === "Enter") {
    if (evento.isComposing) return true;
    evento.preventDefault();
    ejecutarComandoPaleta(PA.visibles[PA.activo]);
    return true;
  }
  return false;
}

function conectarPaleta() {
  const modal = $("modal-paleta");
  if (!modal) return;
  const abrir = $("abrir-paleta");
  if (abrir) abrir.addEventListener("click", abrirPaleta);
  $("paleta-cerrar").addEventListener("click", () => cerrarPaleta(true));
  modal.addEventListener("pointerdown", (e) => {
    if (e.target === modal) cerrarPaleta(true);
  });
  $("paleta-q").addEventListener("input", (e) => {
    PA.filtro = e.target.value || "";
    PA.activo = 0;
    pintarPaleta();
  });
}

function atajosEnfocables() {
  const caja = document.querySelector("#modal-atajos .atajos-caja");
  if (!caja) return [];
  return Array.from(caja.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
  )).filter((el) => !el.disabled && !el.hidden && el.getClientRects().length > 0);
}

function abrirAtajos() {
  const modal = $("modal-atajos");
  if (!modal || AT.abierto) return;
  if (typeof personalizarAbierto === "function" && personalizarAbierto()) cerrarPersonalizar(false);
  if (PA.abierto) cerrarPaleta(false);
  if (typeof cerrarDescargas === "function" && DL && DL.abierto) cerrarDescargas(false);
  if (typeof cerrarMenuInstancia === "function") cerrarMenuInstancia(false);
  const activo = document.activeElement;
  AT.retorno = retornoEnfocable(activo) ? activo : null;
  AT.abierto = true;
  modal.hidden = false;
  const cerrar = $("atajos-cerrar");
  if (cerrar) cerrar.focus({ preventScroll: true });
}

function cerrarAtajos(devolverFoco = true) {
  const modal = $("modal-atajos");
  if (!modal || !AT.abierto) return;
  modal.hidden = true;
  AT.abierto = false;
  const retorno = AT.retorno;
  AT.retorno = null;
  if (!devolverFoco) return;
  const destino = retornoEnfocable(retorno) ? retorno : $("abrir-atajos");
  if (destino) destino.focus({ preventScroll: true });
}

function trampaFocoAtajos(evento) {
  if (!AT.abierto) return false;
  if (evento.key === "Escape") {
    evento.preventDefault();
    cerrarAtajos(true);
    return true;
  }
  if (evento.key !== "Tab") return false;
  const lista = atajosEnfocables();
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

function conectarAtajos() {
  const modal = $("modal-atajos");
  const abrir = $("abrir-atajos");
  if (!modal) return;
  if (abrir) abrir.addEventListener("click", abrirAtajos);
  $("atajos-cerrar").addEventListener("click", () => cerrarAtajos(true));
  modal.addEventListener("pointerdown", (e) => {
    if (e.target === modal) cerrarAtajos(true);
  });
}

// Para las capturas visuales: cerrar paleta y atajos sin dejar estado.
function reiniciarPaletaAtajos() {
  cerrarPaleta(false);
  cerrarAtajos(false);
  PA.comandos = [];
  PA.visibles = [];
  PA.filtro = "";
  PA.activo = 0;
}
