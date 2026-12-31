// Vespera - mundos, mods y busqueda en Modrinth.
const MD = {
  abierto: false,
  sesion: 0,
  slug: "",
  fuente: "modrinth",
  detalle: null,
  cargando: false,
  retorno: null,
  retornoSlug: "",
};

// ------------------------------------------------------------------ mundos
async function entrarMundo(m) {
  if (!S.activa) return;
  try {
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "mundo", valor: m.carpeta },
    });
    await recargarInstancias();
    cerrarDrawer();
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarMundos() {
  const caja = $("lista-mundos");
  caja.innerHTML = "";
  $("mundos-cuenta").textContent = `${S.mundos.length} mundo${S.mundos.length === 1 ? "" : "s"}`;

  if (!S.activa) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "elegí una instancia para ver sus mundos.";
    caja.appendChild(p);
    return;
  }
  if (!S.mundos.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "sin mundos todavía. Crea uno en el juego y aparecerá aquí.";
    caja.appendChild(p);
    return;
  }

  S.mundos.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div class="tarjeta-nombre">${esc(m.nombre)}${m.roto ? " · dañado" : ""}</div>
      <div class="tarjeta-meta">${esc(m.version || "sin versión")} · ${esc(m.peso_mb)} MB${m.jugado ? " · " + esc(m.jugado) : ""}${m.modo ? " · " + esc(m.modo) : ""}</div>
      <div class="tarjeta-acciones">
        <button data-a="jugar">Jugar directo</button>
        <button data-a="carpeta">Carpeta</button>
        <button data-a="respaldo">Respaldo</button>
        <button data-a="duplicar">Duplicar</button>
        <button data-a="borrar" class="peligro">Borrar</button>
      </div>`;

    const accion = async (que) => {
      try {
        if (que === "jugar") {
          await entrarMundo(m);
        } else if (que === "carpeta") {
          await enviar("/api/mundos/abrir", { instancia: S.activa.id, carpeta: m.carpeta });
        } else if (que === "respaldo") {
          const r = await enviar("/api/mundos/respaldar", { instancia: S.activa.id, carpeta: m.carpeta });
          aviso(`respaldo listo: ${r.mb} MB`);
        } else if (que === "duplicar") {
          await enviar("/api/mundos/duplicar", { instancia: S.activa.id, carpeta: m.carpeta });
          await cargarMundos();
        } else if (que === "borrar") {
          if (!confirm(`¿Mover "${m.nombre}" a la papelera?`)) return;
          await enviar("/api/mundos/borrar", { instancia: S.activa.id, carpeta: m.carpeta });
          await cargarMundos();
        }
      } catch (e) { aviso(String(e.message), true); }
    };

    t.querySelectorAll("button[data-a]").forEach((b) =>
      b.addEventListener("click", () => accion(b.dataset.a)));
    caja.appendChild(t);
  });
}

let modsInstancia = "";

async function cargarMods() {
  if (!S.activa) {
    S.mods = [];
    S.actualizacionesMods = [];
    S.fijadosMods = [];
    modsInstancia = "";
    pintarMods();
    if (typeof pintarBadgesMods === "function") pintarBadgesMods();
    return;
  }
  const idPedido = S.activa.id;
  if (modsInstancia !== idPedido) {
    modsInstancia = idPedido;
    // Restaurar lo ya revisado de esta instancia evita que el badge parpadee
    // o desaparezca al volver dentro del enfriamiento de 5 minutos.
    const guardadas = REV_MODS.cache[idPedido];
    S.actualizacionesMods = guardadas ? guardadas.actualizaciones.slice() : [];
    S.fijadosMods = guardadas ? guardadas.fijados.slice() : [];
    if (typeof pintarBadgesMods === "function") pintarBadgesMods();
  }
  try {
    const d = await pedir(`/api/mods?instancia=${encodeURIComponent(idPedido)}`);
    if (!S.activa || S.activa.id !== idPedido) return;
    S.mods = d.mods || [];
    const fase = d.fase || {};
    if (fase.fase === "instalando") $("mods-estado").textContent = `instalando · ${fase.detalle || ""}`;
    else if (fase.fase === "error") $("mods-estado").textContent = fase.detalle || "falló";
  } catch {
    if (!S.activa || S.activa.id !== idPedido) return;
    S.mods = [];
  }
  pintarMods();
  programarRevisionMods();
}

function pintarActualizacionesMods() {
  const caja = $("lista-mods-actualizaciones");
  const cabeza = $("mods-actualizaciones-cabeza");
  if (!caja || !cabeza) return;
  caja.innerHTML = "";
  if (typeof pintarBadgesMods === "function") pintarBadgesMods();
  const lista = S.actualizacionesMods || [];
  if (!S.activa || !lista.length) {
    cabeza.classList.add("oculto");
    return;
  }
  const fijados = (S.fijadosMods || []).length;
  $("mods-actualizaciones-cuenta").textContent =
    `${lista.length} actualizacion${lista.length === 1 ? "" : "es"}${fijados ? ` · ${fijados} fijado${fijados === 1 ? "" : "s"}` : ""}`;
  cabeza.classList.remove("oculto");
  lista.forEach((a) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(a.titulo)}</div>
        <div class="tarjeta-meta">${esc(a.version_actual || "sin versión")} → ${esc(a.version_nueva || "nueva")}${a.archivo_nuevo ? " · " + esc(a.archivo_nuevo) : ""}</div>
      </div>
      <div class="tarjeta-acciones">
        <button data-a="actualizar">Actualizar</button>
      </div>`;
    t.querySelector("[data-a=actualizar]").addEventListener("click", () => actualizarMod(a));
    caja.appendChild(t);
  });
}

const REV_MODS = { firma: "", temporizador: 0, ultima: {}, cache: {} };
const REV_MODS_ESPERA_MS = 5 * 60 * 1000;

function firmaRevisionMods() {
  if (!S.activa) return "";
  const mods = (S.mods || []).map((m) => `${m.archivo}:${m.version || ""}`).join(",");
  return `${S.activa.id}|${mods}`;
}

function programarRevisionMods() {
  if (!S.activa) return;
  if (typeof pintarBadgesMods === "function") pintarBadgesMods();
  const instancia = S.activa.id;
  const cargador = String(S.activa.cargador || "vanilla").toLowerCase();
  if (cargador === "vanilla" || !(S.mods || []).length) return;
  const firma = firmaRevisionMods();
  if (firma === REV_MODS.firma) return;
  // Enfriamiento por instancia: la revisión silenciosa no repite consultas a
  // Modrinth si esa instancia ya se revisó hace poco (el botón manual sí).
  const previa = REV_MODS.ultima[instancia] || 0;
  const espera = REV_MODS_ESPERA_MS - (Date.now() - previa);
  clearTimeout(REV_MODS.temporizador);
  if (espera > 0) {
    // Enfriamiento: reintentar la revisión silenciosa al vencer el plazo.
    REV_MODS.temporizador = setTimeout(() => {
      if (!S.activa || S.activa.id !== instancia) return;
      programarRevisionMods();
    }, espera + 100);
    return;
  }
  REV_MODS.temporizador = setTimeout(() => {
    if (!S.activa || S.activa.id !== instancia) return;
    cargarActualizacionesMods(true);
  }, 700);
}

function programarReintentoRevisionMods(instancia) {
  clearTimeout(REV_MODS.temporizador);
  REV_MODS.temporizador = setTimeout(() => {
    if (!S.activa || S.activa.id !== instancia) return;
    programarRevisionMods();
  }, 60 * 1000);
}

async function cargarActualizacionesMods(silencioso = false) {
  if (!S.activa) { if (!silencioso) aviso("elegí una instancia", true); return; }
  const instancia = S.activa.id;
  const boton = $("mods-actualizaciones");
  if (!silencioso && boton) boton.disabled = true;
  if (!silencioso && $("mods-estado")) $("mods-estado").textContent = "buscando actualizaciones en Modrinth...";
  try {
    const d = await pedir(`/api/mods/actualizaciones?instancia=${encodeURIComponent(instancia)}`);
    if (!S.activa || S.activa.id !== instancia) return;
    if (!d.ok) {
      REV_MODS.firma = "";
      delete REV_MODS.ultima[instancia];
      if (silencioso) programarReintentoRevisionMods(instancia);
      else aviso(String(d.motivo || "no se pudieron buscar actualizaciones"), true);
      return;
    }
    S.actualizacionesMods = d.actualizaciones || [];
    S.fijadosMods = d.fijados || [];
    REV_MODS.cache[instancia] = {
      actualizaciones: S.actualizacionesMods.slice(),
      fijados: S.fijadosMods.slice(),
    };
    REV_MODS.firma = firmaRevisionMods();
    REV_MODS.ultima[instancia] = Date.now();
    pintarActualizacionesMods();
    const n = S.actualizacionesMods.length;
    const fij = S.fijadosMods.length;
    if (!silencioso) {
      aviso(n ? `${n} mod${n === 1 ? "" : "s"} con actualización${fij ? ` · ${fij} fijado${fij === 1 ? "" : "s"}` : ""}` : "todos los mods están al día");
    }
  } catch (e) {
    REV_MODS.firma = "";
    delete REV_MODS.ultima[instancia];
    if (silencioso) programarReintentoRevisionMods(instancia);
    else aviso(String(e.message), true);
  } finally {
    if (!silencioso && boton) boton.disabled = false;
  }
}

function pintarMods() {
  const caja = $("lista-mods");
  const estado = $("mods-estado");
  if (!caja) return;
  caja.innerHTML = "";
  const form = $("form-mods");
  const busqueda = $("lista-mods-busqueda");
  const banner = $("mods-vanilla");
  const cargador = String((S.activa && S.activa.cargador) || "vanilla").toLowerCase();
  const vanilla = Boolean(S.activa) && cargador === "vanilla";
  const sinInstancia = !S.activa;
  if (form) form.classList.toggle("oculto", sinInstancia || vanilla);
  if (busqueda && (sinInstancia || vanilla)) busqueda.innerHTML = "";
  if (banner) banner.classList.toggle("oculto", !vanilla);
  if (sinInstancia) {
    $("mods-cuenta").textContent = "Mods";
    estado.textContent = "elegí una instancia para ver sus mods.";
    pintarActualizacionesMods();
    return;
  }
  $("mods-cuenta").textContent = `${S.mods.length} mod${S.mods.length === 1 ? "" : "s"}`;
  if (vanilla) {
    estado.textContent = "esta instancia es Vanilla.";
  } else if (!estado.textContent || estado.textContent.startsWith("esta instancia") || estado.textContent.startsWith("buscando actualizaciones")) {
    estado.textContent = `${S.activa.mc || S.activa.version} · ${NOMBRE_CARGADOR[cargador] || cargador} · búsqueda filtrada por versión y cargador`;
  }
  if (!S.mods.length) {
    if (vanilla) {
      const p = document.createElement("p");
      p.className = "pista";
      p.textContent = "cuando crees una instancia con Fabric, Forge, NeoForge o Quilt vas a poder sumar mods acá.";
      caja.appendChild(p);
    } else {
      const vacio = document.createElement("div");
      vacio.className = "estado-vacio";
      const texto = document.createElement("p");
      texto.className = "pista";
      texto.textContent = "todavía no hay mods en esta instancia.";
      const boton = document.createElement("button");
      boton.type = "button";
      boton.className = "mini";
      boton.textContent = `Buscar mods para ${S.activa.mc || S.activa.version || "esta versión"}`;
      boton.addEventListener("click", () => { if ($("mods-q")) $("mods-q").focus(); });
      vacio.append(texto, boton);
      caja.appendChild(vacio);
    }
  }
  S.mods.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    const deModrinth = m.origen === "modrinth" && m.id;
    const deDetalle = m.origen === "modrinth" && (m.id || m.slug);
    const extra = `${m.pin ? " · fijado" : ""}${m.historial ? ` · ${m.historial} versión${m.historial === 1 ? "" : "es"} anterior${m.historial === 1 ? "" : "es"}` : ""}`;
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}${m.activo ? "" : " · apagado"}</div>
        <div class="tarjeta-meta">${esc(m.archivo)}${m.version ? " · " + esc(m.version) : ""}${esc(extra)}</div>
      </div>
      <div class="tarjeta-acciones">
        ${deDetalle ? `<button data-a="detalle">Detalle</button>` : ""}
        <button data-a="toggle">${m.activo ? "Apagar" : "Prender"}</button>
        ${deModrinth ? `<button data-a="pin">${m.pin ? "Soltar" : "Fijar"}</button>` : ""}
        ${deModrinth ? `<button data-a="actualizar">Actualizar</button>` : ""}
        ${m.historial ? `<button data-a="volver">Volver</button>` : ""}
        <button data-a="quitar" class="peligro">Quitar</button>
      </div>`;
    t.querySelector("[data-a=toggle]").addEventListener("click", async () => {
      try {
        await enviar("/api/mods/activar", { instancia: S.activa.id, archivo: m.archivo, activo: !m.activo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    const bDetalle = t.querySelector("[data-a=detalle]");
    if (bDetalle) {
      bDetalle.dataset.slug = String(m.slug || m.id || "");
      bDetalle.dataset.fuente = "modrinth";
      bDetalle.setAttribute("aria-label", `Ver detalle de ${m.titulo || m.slug || m.archivo}`);
      bDetalle.addEventListener("click", () => abrirDetalleMod({
        slug: m.slug || m.id, fuente: "modrinth", titulo: m.titulo || "", boton: bDetalle,
      }));
    }
    const bPin = t.querySelector("[data-a=pin]");
    if (bPin) {
      bPin.title = m.pin ? "Permitir que se actualice de nuevo" : "No actualizar automáticamente";
      bPin.addEventListener("click", async () => {
        try {
          await enviar("/api/mods/fijar", { instancia: S.activa.id, archivo: m.archivo, fijado: !m.pin });
          await cargarMods();
          if (S.actualizacionesMods.length) await cargarActualizacionesMods();
        } catch (e) { aviso(String(e.message), true); }
      });
    }
    const bAct = t.querySelector("[data-a=actualizar]");
    if (bAct) {
      bAct.addEventListener("click", () => actualizarMod({
        archivo: m.archivo, titulo: m.titulo, version_nueva: "última", archivo_nuevo: "",
      }));
    }
    const bVolver = t.querySelector("[data-a=volver]");
    if (bVolver) {
      bVolver.title = "Volver a la versión anterior";
      bVolver.addEventListener("click", () => volverVersionMod(m));
    }
    t.querySelector("[data-a=quitar]").addEventListener("click", async () => {
      if (!confirm(`¿Quitar ${m.titulo}?`)) return;
      try {
        await enviar("/api/mods/quitar", { instancia: S.activa.id, archivo: m.archivo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    caja.appendChild(t);
  });
  pintarActualizacionesMods();
  pintarBusquedaMods();
}

async function esperarMods(etiqueta, tarea = null, instanciaId = "") {
  const idInst = instanciaId || (S.activa && S.activa.id) || "";
  if (!idInst) return false;
  try {
    for (let paso = 0; paso < 180; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1000));
      const d = await pedir(`/api/mods?instancia=${encodeURIComponent(idInst)}`);
      const fase = d.fase || {};
      const activa = Boolean(S.activa && S.activa.id === idInst);
      if (fase.fase === "instalando") {
        dlActualizar(tarea, fase.detalle || "instalando");
        if (activa) {
          $("mods-estado").textContent = fase.detalle || "instalando";
          pintarEstadoTira(fase);
        }
      }
      if (fase.fase === "listo") {
        dlCerrar(tarea, "ok", fase.detalle || "");
        aviso(`listo · ${fase.detalle || etiqueta}`);
        if (activa || !S.activa) await cargarMods();
        pintarEstadoTira();
        return true;
      }
      if (fase.fase === "error") {
        dlCerrar(tarea, "error", fase.detalle || "");
        aviso(String(fase.detalle), true);
        pintarEstadoTira();
        return false;
      }
      if (paso % 5 === 4) dlActualizar(tarea, "descargando…");
    }
    dlCerrar(tarea, "error", "la instalación tarda demasiado");
    aviso("la instalación tarda demasiado", true);
    return false;
  } catch (e) {
    dlCerrar(tarea, "error", String(e.message));
    aviso(String(e.message), true);
    return false;
  }
}

async function actualizarMod(m, tarea = null, instancia = "", opciones = {}) {
  if (!S.activa || !m || !m.archivo) return false;
  const idInst = instancia || S.activa.id;
  const titulo = m.titulo || m.archivo;
  const recargar = opciones.recargar !== false;
  if (!tarea) {
    tarea = dlCrear("mod", `Actualizar ${titulo}${m.version_nueva ? ` a ${m.version_nueva}` : ""}`, {
      detalle: "en cola",
      reintentar: () => actualizarMod(m, null, idInst),
    });
  }
  instancia = idInst;
  try {
    const cuerpo = { instancia, archivo: m.archivo };
    if (m.version_id_nueva) cuerpo.version_id = m.version_id_nueva;
    dlActualizar(tarea, "descargando…");
    await enviar("/api/mods/actualizar", cuerpo);
    aviso(`actualizando ${titulo}${m.version_nueva ? " a " + m.version_nueva : ""}`);
    if (S.activa && S.activa.id === instancia) {
      pintarEstadoTira({ fase: "descargando", detalle: titulo });
    }
    const ok = await esperarMods(titulo, tarea, instancia);
    if (ok && recargar && S.activa && S.activa.id === instancia) await cargarActualizacionesMods();
    return ok;
  } catch (e) {
    dlCerrar(tarea, "error", String(e.message));
    aviso(String(e.message), true);
    return false;
  }
}



async function volverVersionMod(m, tarea = null, instancia = "") {
  if (!S.activa || !m || !m.archivo) return;
  const idInst = instancia || S.activa.id;
  const titulo = m.titulo || m.archivo;
  if (!tarea && !confirm(`¿Volver ${m.titulo} a la versión anterior?`)) return;
  if (!tarea) {
    tarea = dlCrear("mod", `Volver ${titulo} a la versión anterior`, {
      detalle: "en cola",
      reintentar: () => volverVersionMod(m, null, idInst),
    });
  }
  instancia = idInst;
  try {
    dlActualizar(tarea, "descargando…");
    await enviar("/api/mods/rollback", { instancia, archivo: m.archivo });
    aviso(`volviendo ${titulo} a la versión anterior`);
    if (await esperarMods(titulo, tarea, instancia)) await cargarActualizacionesMods();
  } catch (e) {
    dlCerrar(tarea, "error", String(e.message));
    aviso(String(e.message), true);
  }
}

function pintarBusquedaMods() {
  const caja = $("lista-mods-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaMods || []).forEach((m) => {
    const slug = m.slug || m.id;
    const fuente = m.origen || "modrinth";
    const nombre = m.titulo || m.slug || "Mod";
    const tarjeta = document.createElement("div");
    tarjeta.className = "mod-card";

    const icono = document.createElement("div");
    icono.className = "mod-card-icono mod-icono";
    icono.setAttribute("aria-hidden", "true");
    pintarIconoMod(icono, m.icono, nombre);
    tarjeta.appendChild(icono);

    const datos = document.createElement("div");
    datos.className = "mod-card-datos";
    const abrir = document.createElement("button");
    abrir.type = "button";
    abrir.className = "mod-card-abrir";
    abrir.title = `Ver detalle de ${nombre}`;
    const titulo = document.createElement("span");
    titulo.className = "mod-card-titulo";
    titulo.textContent = nombre;
    const autor = document.createElement("span");
    autor.className = "mod-card-autor";
    autor.textContent = m.autor ? `por ${m.autor}` : "autor desconocido";
    abrir.append(titulo, autor);

    const desc = document.createElement("p");
    desc.className = "mod-card-desc";
    desc.textContent = m.descripcion || "Sin descripción disponible.";
    const meta = document.createElement("span");
    meta.className = "mod-card-meta";
    meta.textContent = `${formatearDescargasMod(m.descargas)} descargas`;
    datos.append(abrir, desc, meta);
    tarjeta.appendChild(datos);

    const acciones = document.createElement("div");
    acciones.className = "tarjeta-acciones mod-card-acciones";
    const bDetalle = document.createElement("button");
    bDetalle.type = "button";
    bDetalle.dataset.a = "detalle";
    bDetalle.dataset.slug = String(slug || "");
    bDetalle.dataset.fuente = fuente;
    bDetalle.textContent = "Detalle";
    bDetalle.setAttribute("aria-label", `Ver detalle de ${nombre}`);
    bDetalle.addEventListener("click", () => abrirDetalleMod({
      slug, fuente, titulo: nombre, boton: bDetalle,
    }));
    const bInstalar = document.createElement("button");
    bInstalar.type = "button";
    bInstalar.dataset.a = "instalar";
    bInstalar.textContent = "Instalar";
    bInstalar.setAttribute("aria-label", `Instalar ${nombre}`);
    bInstalar.addEventListener("click", () => instalarMod(slug, fuente));
    acciones.append(bDetalle, bInstalar);
    tarjeta.appendChild(acciones);

    caja.appendChild(tarjeta);
  });
}

async function buscarMods(evento) {
  if (evento) evento.preventDefault();
  if (!S.activa) return;
  const cargador = String(S.activa.cargador || "vanilla").toLowerCase();
  if (cargador === "vanilla") {
    aviso("esta instancia es Vanilla: los mods necesitan Fabric, Forge, NeoForge o Quilt", true);
    return;
  }
  const q = ($("mods-q") && $("mods-q").value) || "";
  const fuente = ($("mods-fuente") && $("mods-fuente").value) || "modrinth";
  S.modsFuente = fuente;
  try {
    const d = await pedir(`/api/mods/buscar?instancia=${encodeURIComponent(S.activa.id)}&q=${encodeURIComponent(q)}&fuente=${encodeURIComponent(fuente)}`);
    S.busquedaMods = d.resultados || [];
    pintarBusquedaMods();
    const nombre = fuente === "curseforge" ? "CurseForge" : "Modrinth";
    if (!S.busquedaMods.length) {
      aviso(`sin resultados en ${nombre} para esta versión y cargador`);
      const caja = $("lista-mods-busqueda");
      if (caja) {
        const vacio = document.createElement("div");
        vacio.className = "estado-vacio";
        const texto = document.createElement("p");
        texto.className = "pista";
        texto.textContent = `sin resultados en ${nombre} para ${S.activa.mc || S.activa.version} con ${NOMBRE_CARGADOR[cargador] || cargador}.`;
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "mini";
        boton.textContent = "Limpiar búsqueda";
        boton.addEventListener("click", () => {
          if ($("mods-q")) $("mods-q").value = "";
          buscarMods();
        });
        vacio.append(texto, boton);
        caja.appendChild(vacio);
      }
    }
  } catch (e) { aviso(String(e.message), true); }
}

async function instalarMod(slug, origen = "modrinth", tarea = null, instancia = "") {
  if (!S.activa || !slug) return;
  const idInst = instancia || S.activa.id;
  instancia = idInst;
  if (!tarea) {
    tarea = dlCrear("mod", `Instalar ${slug}`, {
      detalle: "en cola",
      reintentar: () => instalarMod(slug, origen, null, idInst),
    });
  }
  try {
    dlActualizar(tarea, "descargando dependencias…");
    await enviar("/api/mods/instalar", { instancia, slug, origen });
    aviso(`instalando ${slug} y sus dependencias`);
    if (S.activa && S.activa.id === instancia) {
      pintarEstadoTira({ fase: "descargando", detalle: slug });
    }
    for (let paso = 0; paso < 180; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1000));
      const d = await pedir(`/api/mods?instancia=${encodeURIComponent(instancia)}`);
      const fase = d.fase || {};
      const activa = Boolean(S.activa && S.activa.id === instancia);
      if (fase.fase === "instalando") {
        dlActualizar(tarea, fase.detalle || "instalando");
        if (activa) {
          $("mods-estado").textContent = fase.detalle || "instalando";
          pintarEstadoTira(fase);
        }
      }
      if (fase.fase === "listo") {
        dlCerrar(tarea, "ok", fase.detalle || "");
        aviso(`listo · ${fase.detalle || slug}`);
        if (activa || !S.activa) await cargarMods();
        pintarEstadoTira();
        return;
      }
      if (fase.fase === "error") {
        dlCerrar(tarea, "error", fase.detalle || "");
        aviso(String(fase.detalle), true);
        pintarEstadoTira();
        return;
      }
      if (paso % 5 === 4) dlActualizar(tarea, "descargando…");
    }
    dlCerrar(tarea, "error", "la instalación tarda demasiado");
    aviso("la instalación tarda demasiado", true);
  } catch (e) {
    dlCerrar(tarea, "error", String(e.message));
    aviso(String(e.message), true);
  }
}

// ------------------------------------------------------------------ detalle de mods
function formatearDescargasMod(valor) {
  const n = Number(valor);
  if (!Number.isFinite(n) || n <= 0) return "0";
  const escalas = [[1e9, "mil M"], [1e6, "M"], [1e3, "mil"]];
  for (const [escala, sufijo] of escalas) {
    if (n >= escala) {
      const cociente = n / escala;
      const cifra = cociente >= 100
        ? String(Math.round(cociente))
        : cociente.toFixed(1).replace(/\.0$/, "").replace(".", ",");
      return `${cifra} ${sufijo}`;
    }
  }
  return String(Math.round(n));
}

function monogramaMod(titulo) {
  const letras = String(titulo || "").trim().replace(/^[^A-Za-z0-9ÁÉÍÓÚÜÑáéíóúüñ]+/, "");
  return (letras[0] || "?").toUpperCase();
}

function urlImagenSeguraMod(valor) {
  if (typeof valor !== "string") return "";
  const texto = valor.trim();
  if (!texto || texto !== valor) return "";
  try {
    const u = new URL(texto);
    if (u.protocol !== "https:" || u.username || u.password) return "";
    return u.href;
  } catch { return ""; }
}

function urlEnlaceSeguraMod(valor) {
  if (typeof valor !== "string") return "";
  const texto = valor.trim();
  if (!texto) return "";
  try {
    const u = new URL(texto);
    if (u.protocol !== "http:" && u.protocol !== "https:") return "";
    return u.href;
  } catch { return ""; }
}

function pintarIconoMod(caja, url, titulo) {
  if (!caja) return;
  caja.textContent = "";
  caja.classList.remove("mod-icono-texto");
  const segura = urlImagenSeguraMod(url);
  if (!segura) {
    caja.classList.add("mod-icono-texto");
    caja.textContent = monogramaMod(titulo);
    return;
  }
  const img = document.createElement("img");
  img.alt = "";
  img.loading = "lazy";
  img.decoding = "async";
  img.referrerPolicy = "no-referrer";
  img.addEventListener("error", () => {
    caja.textContent = monogramaMod(titulo);
    caja.classList.add("mod-icono-texto");
  }, { once: true });
  img.src = segura;
  caja.appendChild(img);
}

// Markdown acotado a nodos del DOM: nunca se interpreta HTML remoto.
function agregarInlineMod(padre, texto) {
  const patron = /(`+)([^`]+?)\1|\*\*([^*]+?)\*\*|__([^_]+?)__|\*([^*\s](?:[^*]*?[^*\s])?)\*|(?<![\w])_([^_\s](?:[^_]*?[^_\s])?)_(?![\w])|\[([^\]]+)\]\(([^()\s]+)\)/g;
  let ultimo = 0;
  let hallado = patron.exec(texto);
  while (hallado) {
    if (hallado.index > ultimo) {
      padre.appendChild(document.createTextNode(texto.slice(ultimo, hallado.index)));
    }
    const grupos = hallado.slice(1);
    if (grupos[0] !== undefined) {
      const codigo = document.createElement("code");
      codigo.textContent = grupos[1];
      padre.appendChild(codigo);
    } else if (grupos[2] !== undefined || grupos[3] !== undefined) {
      const fuerte = document.createElement("strong");
      agregarInlineMod(fuerte, grupos[2] !== undefined ? grupos[2] : grupos[3]);
      padre.appendChild(fuerte);
    } else if (grupos[4] !== undefined || grupos[5] !== undefined) {
      const enfasis = document.createElement("em");
      agregarInlineMod(enfasis, grupos[4] !== undefined ? grupos[4] : grupos[5]);
      padre.appendChild(enfasis);
    } else if (grupos[6] !== undefined) {
      const url = urlEnlaceSeguraMod(grupos[7]);
      if (url) {
        const enlace = document.createElement("a");
        enlace.href = url;
        enlace.target = "_blank";
        enlace.rel = "noopener noreferrer";
        agregarInlineMod(enlace, grupos[6]);
        padre.appendChild(enlace);
      } else {
        padre.appendChild(document.createTextNode(grupos[6]));
      }
    }
    ultimo = hallado.index + hallado[0].length;
    hallado = patron.exec(texto);
  }
  if (ultimo < texto.length) {
    padre.appendChild(document.createTextNode(texto.slice(ultimo)));
  }
}

function renderMarkdownMod(texto, contenedor) {
  const lineas = String(texto || "").replace(/\r\n?/g, "\n").replaceAll("\u0000", "").split("\n");
  let i = 0;
  let parrafo = [];
  const volcarParrafo = () => {
    if (!parrafo.length) return;
    const p = document.createElement("p");
    parrafo.forEach((linea, indice) => {
      if (indice) p.appendChild(document.createTextNode(" "));
      agregarInlineMod(p, linea.trim());
    });
    contenedor.appendChild(p);
    parrafo = [];
  };
  while (i < lineas.length) {
    const linea = lineas[i];
    const cerca = /^\s{0,3}(`{3,}|~{3,})/.exec(linea);
    if (cerca) {
      volcarParrafo();
      const marca = cerca[1];
      const caracter = marca[0] === "`" ? "`" : "~";
      const cierre = new RegExp(`^\\s{0,3}${caracter}{${marca.length},}\\s*$`);
      const codigo = [];
      i += 1;
      while (i < lineas.length && !cierre.test(lineas[i])) {
        codigo.push(lineas[i]);
        i += 1;
      }
      i += 1;
      const pre = document.createElement("pre");
      const code = document.createElement("code");
      code.textContent = codigo.join("\n");
      pre.appendChild(code);
      contenedor.appendChild(pre);
      continue;
    }
    if (/^\s*$/.test(linea)) {
      volcarParrafo();
      i += 1;
      continue;
    }
    const titulo = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/.exec(linea);
    if (titulo) {
      volcarParrafo();
      const nivel = Math.min(6, Math.max(3, titulo[1].length + 2));
      const h = document.createElement(`h${nivel}`);
      agregarInlineMod(h, titulo[2]);
      contenedor.appendChild(h);
      i += 1;
      continue;
    }
    if (/^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/.test(linea)) {
      volcarParrafo();
      contenedor.appendChild(document.createElement("hr"));
      i += 1;
      continue;
    }
    if (/^\s{0,3}>\s?/.test(linea)) {
      volcarParrafo();
      const cita = document.createElement("blockquote");
      const citas = [];
      while (i < lineas.length && /^\s{0,3}>\s?/.test(lineas[i])) {
        citas.push(lineas[i].replace(/^\s{0,3}>\s?/, ""));
        i += 1;
      }
      renderMarkdownMod(citas.join("\n"), cita);
      contenedor.appendChild(cita);
      continue;
    }
    if (/^\s{0,3}([-*+]|\d{1,3}[.)])\s+/.test(linea)) {
      volcarParrafo();
      const primero = /^(\s{0,3})([-*+]|\d{1,3}[.)])\s+/.exec(linea);
      const esLista = /^\d/.test(primero[2]);
      const lista = document.createElement(esLista ? "ol" : "ul");
      while (i < lineas.length) {
        const anidado = /^(\s{2,})([-*+]|\d{1,3}[.)])\s+(.*)$/.exec(lineas[i]);
        if (anidado) {
          let ultimoItem = lista.lastElementChild;
          if (!ultimoItem) {
            ultimoItem = document.createElement("li");
            lista.appendChild(ultimoItem);
          }
          let sub = ultimoItem.lastElementChild;
          if (!sub || !/^(UL|OL)$/.test(sub.tagName)) {
            sub = document.createElement(/^\d/.test(anidado[2]) ? "ol" : "ul");
            ultimoItem.appendChild(sub);
          }
          const li = document.createElement("li");
          agregarInlineMod(li, anidado[3].trim());
          sub.appendChild(li);
          i += 1;
          continue;
        }
        const tope = /^\s{0,3}([-*+]|\d{1,3}[.)])\s+(.*)$/.exec(lineas[i]);
        if (!tope || /^\d/.test(tope[1]) !== esLista) break;
        const li = document.createElement("li");
        agregarInlineMod(li, tope[2].trim());
        lista.appendChild(li);
        i += 1;
      }
      contenedor.appendChild(lista);
      continue;
    }
    parrafo.push(linea);
    i += 1;
  }
  volcarParrafo();
}

function mdEnfocables() {
  const caja = document.querySelector("#modal-mod .mod-detalle");
  if (!caja) return [];
  return Array.from(caja.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
  )).filter((el) => !el.disabled && !el.hidden && el.getClientRects().length > 0);
}

function mdTrampaFoco(evento) {
  if (!MD.abierto || evento.key !== "Tab") return;
  const lista = mdEnfocables();
  if (!lista.length) {
    evento.preventDefault();
    return;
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
}

function abrirDetalleMod(opcion) {
  const datos = opcion || {};
  const slug = String(datos.slug || "").trim();
  const fuente = datos.fuente === "curseforge" ? "curseforge" : "modrinth";
  if (!slug || !S.activa || !$("modal-mod")) return;
  MD.abierto = true;
  MD.slug = slug;
  MD.fuente = fuente;
  MD.detalle = null;
  MD.cargando = true;
  MD.sesion += 1;
  const sesion = MD.sesion;
  const activador = datos.boton || document.activeElement;
  MD.retorno = activador instanceof HTMLElement ? activador : null;
  MD.retornoSlug = slug;
  $("modal-mod").hidden = false;
  $("mod-detalle-fuente").textContent = fuente === "curseforge" ? "CurseForge" : "Modrinth";
  $("mod-detalle-titulo").textContent = datos.titulo || slug;
  $("mod-detalle-autor").textContent = "";
  $("mod-detalle-chips").textContent = "";
  pintarIconoMod($("mod-detalle-icono"), "", datos.titulo || slug);
  const enlace = $("mod-detalle-enlace");
  enlace.hidden = true;
  enlace.removeAttribute("href");
  const instalar = $("mod-detalle-instalar");
  instalar.hidden = true;
  instalar.disabled = true;
  instalar.removeAttribute("data-slug");
  instalar.removeAttribute("data-fuente");
  instalar.removeAttribute("data-titulo");
  $("mod-detalle-pista").textContent = "";
  const cuerpo = $("mod-detalle-cuerpo");
  cuerpo.textContent = "";
  cuerpo.scrollTop = 0;
  const carga = document.createElement("p");
  carga.className = "pista mod-detalle-cargando";
  carga.textContent = "cargando detalle…";
  cuerpo.appendChild(carga);
  const cerrar = $("mod-detalle-cerrar");
  if (cerrar) cerrar.focus({ preventScroll: true });
  cargarDetalleMod(sesion, slug, fuente, datos.titulo || "");
}

async function cargarDetalleMod(sesion, slug, fuente, tituloProvisional) {
  try {
    const consulta = `instancia=${encodeURIComponent(S.activa.id)}&slug=${encodeURIComponent(slug)}&fuente=${encodeURIComponent(fuente)}`;
    const d = await pedir(`/api/mods/detalle?${consulta}`);
    if (sesion !== MD.sesion || !MD.abierto) return;
    if (!d || !d.detalle) throw new Error("respuesta sin detalle");
    MD.detalle = d.detalle;
    MD.cargando = false;
    pintarDetalleMod(d.detalle, tituloProvisional);
  } catch (e) {
    if (sesion !== MD.sesion || !MD.abierto) return;
    MD.cargando = false;
    MD.detalle = null;
    pintarErrorDetalleMod(String((e && e.message) || e));
  }
}

function pintarErrorDetalleMod(mensaje) {
  const cuerpo = $("mod-detalle-cuerpo");
  if (!cuerpo) return;
  cuerpo.textContent = "";
  const caja = document.createElement("div");
  caja.className = "mod-detalle-error";
  const p = document.createElement("p");
  p.className = "pista";
  p.textContent = `no se pudo cargar el detalle: ${mensaje}`;
  const reintentar = document.createElement("button");
  reintentar.type = "button";
  reintentar.className = "mini";
  reintentar.textContent = "Reintentar";
  reintentar.addEventListener("click", () => {
    if (!MD.abierto || MD.cargando) return;
    MD.sesion += 1;
    const sesion = MD.sesion;
    MD.cargando = true;
    cuerpo.textContent = "";
    const carga = document.createElement("p");
    carga.className = "pista mod-detalle-cargando";
    carga.textContent = "cargando detalle…";
    cuerpo.appendChild(carga);
    cargarDetalleMod(sesion, MD.slug, MD.fuente, $("mod-detalle-titulo").textContent);
  });
  caja.append(p, reintentar);
  cuerpo.appendChild(caja);
  $("mod-detalle-instalar").hidden = true;
  $("mod-detalle-instalar").disabled = true;
  $("mod-detalle-pista").textContent = "";
}

function pintarDetalleMod(d, tituloProvisional) {
  const fuente = d.fuente === "curseforge" ? "curseforge" : "modrinth";
  const nombre = d.titulo || tituloProvisional || d.slug || "Mod";
  $("mod-detalle-fuente").textContent = fuente === "curseforge" ? "CurseForge" : "Modrinth";
  $("mod-detalle-titulo").textContent = nombre;
  $("mod-detalle-autor").textContent = d.autor ? `por ${d.autor}` : "autor desconocido";
  pintarIconoMod($("mod-detalle-icono"), d.icono, nombre);

  const chips = $("mod-detalle-chips");
  chips.textContent = "";
  const agregarChip = (texto, destacado) => {
    const chip = document.createElement("span");
    chip.className = destacado ? "mod-chip origen" : "mod-chip";
    chip.textContent = texto;
    chips.appendChild(chip);
  };
  agregarChip(`${formatearDescargasMod(d.descargas)} descargas`, true);
  agregarChip(fuente === "curseforge" ? "CurseForge" : "Modrinth", true);
  if (d.instalado) agregarChip("instalado", true);
  (Array.isArray(d.categorias) ? d.categorias : []).slice(0, 8).forEach((categoria) => {
    if (typeof categoria === "string" && categoria.trim()) agregarChip(categoria.trim(), false);
  });

  const cuerpo = $("mod-detalle-cuerpo");
  cuerpo.textContent = "";
  const descripcion = document.createElement("div");
  descripcion.className = "mod-detalle-desc";
  if (typeof d.descripcion === "string" && d.descripcion.trim()) {
    renderMarkdownMod(d.descripcion, descripcion);
  } else {
    const p = document.createElement("p");
    p.textContent = d.resumen || "Este mod no publicó una descripción.";
    descripcion.appendChild(p);
  }
  cuerpo.appendChild(descripcion);

  const imagenes = (Array.isArray(d.galeria) ? d.galeria : [])
    .map((url) => urlImagenSeguraMod(url)).filter(Boolean).slice(0, 6);
  if (imagenes.length) {
    const galeria = document.createElement("div");
    galeria.className = "mod-galeria";
    imagenes.forEach((url, indice) => {
      const img = document.createElement("img");
      img.className = "mod-galeria-img";
      img.alt = `Captura de ${nombre} ${indice + 1}`;
      img.loading = "lazy";
      img.decoding = "async";
      img.referrerPolicy = "no-referrer";
      img.addEventListener("error", () => {
        const caja = img.parentElement;
        img.remove();
        if (caja && !caja.querySelector("img")) caja.remove();
      }, { once: true });
      img.src = url;
      galeria.appendChild(img);
    });
    cuerpo.appendChild(galeria);
  }

  const enlace = $("mod-detalle-enlace");
  const url = urlEnlaceSeguraMod(d.enlace);
  if (url) {
    enlace.href = url;
    enlace.textContent = `Ver en ${fuente === "curseforge" ? "CurseForge" : "Modrinth"} ↗`;
    enlace.hidden = false;
  } else {
    enlace.hidden = true;
    enlace.removeAttribute("href");
  }

  const instalar = $("mod-detalle-instalar");
  instalar.hidden = false;
  instalar.disabled = false;
  instalar.textContent = d.instalado ? "Instalar de nuevo" : "Instalar";
  instalar.dataset.slug = String(d.slug || MD.slug || "");
  instalar.dataset.fuente = fuente;
  instalar.dataset.titulo = nombre;
  $("mod-detalle-pista").textContent = d.instalado
    ? "ya está instalado en esta instancia"
    : "se instala con sus dependencias obligatorias";
}

function cerrarDetalleMod() {
  if (!MD.abierto) return;
  MD.abierto = false;
  MD.sesion += 1;
  MD.cargando = false;
  MD.detalle = null;
  $("modal-mod").hidden = true;
  const volver = MD.retorno;
  const slugRetorno = MD.retornoSlug;
  MD.retorno = null;
  MD.retornoSlug = "";
  let destino = volver && document.contains(volver) && !volver.disabled ? volver : null;
  if (!destino && slugRetorno) {
    // Si la lista se repinto mientras el modal estaba abierto, el disparador
    // original quedo suelto: se busca el boton equivalente de la lista nueva.
    destino = Array.from(document.querySelectorAll('[data-a="detalle"]')).find(
      (b) => b.dataset.slug === slugRetorno && !b.disabled && b.getClientRects().length > 0,
    ) || null;
  }
  if (destino) {
    destino.focus({ preventScroll: true });
    return;
  }
  const alternativa = $("mods-q");
  if (alternativa && alternativa.getClientRects().length > 0) {
    alternativa.focus({ preventScroll: true });
  }
}

function instalarDetalleMod() {
  const boton = $("mod-detalle-instalar");
  if (!boton || boton.disabled) return;
  const slug = boton.dataset.slug || MD.slug;
  const fuente = boton.dataset.fuente || MD.fuente || "modrinth";
  if (!slug) return;
  cerrarDetalleMod();
  instalarMod(slug, fuente);
}

function conectarDetalleMods() {
  const cerrar = $("mod-detalle-cerrar");
  if (cerrar) cerrar.addEventListener("click", cerrarDetalleMod);
  const overlay = $("modal-mod");
  if (overlay) {
    overlay.addEventListener("click", (evento) => {
      if (evento.target === overlay) cerrarDetalleMod();
    });
  }
  const instalar = $("mod-detalle-instalar");
  if (instalar) instalar.addEventListener("click", instalarDetalleMod);
  // En captura: Escape y Tab son del modal y no llegan al drawer ni al wizard.
  document.addEventListener("keydown", (evento) => {
    if (!MD.abierto) return;
    if (evento.key === "Tab") {
      mdTrampaFoco(evento);
      return;
    }
    if (evento.key === "Escape") {
      evento.preventDefault();
      evento.stopPropagation();
      evento.stopImmediatePropagation();
      cerrarDetalleMod();
    }
  }, true);
}
