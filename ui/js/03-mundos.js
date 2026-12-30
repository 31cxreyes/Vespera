// Vespera - mundos, mods y busqueda en Modrinth.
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
    return;
  }
  if (modsInstancia !== S.activa.id) {
    modsInstancia = S.activa.id;
    S.actualizacionesMods = [];
    S.fijadosMods = [];
  }
  try {
    const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
    S.mods = d.mods || [];
    const fase = d.fase || {};
    if (fase.fase === "instalando") $("mods-estado").textContent = `instalando · ${fase.detalle || ""}`;
    else if (fase.fase === "error") $("mods-estado").textContent = fase.detalle || "falló";
  } catch { S.mods = []; }
  pintarMods();
}

function pintarActualizacionesMods() {
  const caja = $("lista-mods-actualizaciones");
  const cabeza = $("mods-actualizaciones-cabeza");
  if (!caja || !cabeza) return;
  caja.innerHTML = "";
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

async function cargarActualizacionesMods() {
  if (!S.activa) { aviso("elegí una instancia", true); return; }
  const boton = $("mods-actualizaciones");
  if (boton) boton.disabled = true;
  if ($("mods-estado")) $("mods-estado").textContent = "buscando actualizaciones en Modrinth...";
  try {
    const d = await pedir(`/api/mods/actualizaciones?instancia=${encodeURIComponent(S.activa.id)}`);
    if (!d.ok) {
      aviso(String(d.motivo || "no se pudieron buscar actualizaciones"), true);
      return;
    }
    S.actualizacionesMods = d.actualizaciones || [];
    S.fijadosMods = d.fijados || [];
    pintarActualizacionesMods();
    const n = S.actualizacionesMods.length;
    const fij = S.fijadosMods.length;
    aviso(n ? `${n} mod${n === 1 ? "" : "s"} con actualización${fij ? ` · ${fij} fijado${fij === 1 ? "" : "s"}` : ""}` : "todos los mods están al día");
  } catch (e) { aviso(String(e.message), true); }
  finally { if (boton) boton.disabled = false; }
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
    const extra = `${m.pin ? " · fijado" : ""}${m.historial ? ` · ${m.historial} versión${m.historial === 1 ? "" : "es"} anterior${m.historial === 1 ? "" : "es"}` : ""}`;
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}${m.activo ? "" : " · apagado"}</div>
        <div class="tarjeta-meta">${esc(m.archivo)}${m.version ? " · " + esc(m.version) : ""}${esc(extra)}</div>
      </div>
      <div class="tarjeta-acciones">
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

async function esperarMods(etiqueta) {
  for (let paso = 0; paso < 180; paso += 1) {
    await new Promise((listo) => setTimeout(listo, 1000));
    const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
    const fase = d.fase || {};
    if (fase.fase === "instalando") {
      $("mods-estado").textContent = fase.detalle || "instalando";
      pintarEstadoTira(fase);
    }
    if (fase.fase === "listo") {
      aviso(`listo · ${fase.detalle || etiqueta}`);
      await cargarMods();
      pintarEstadoTira();
      return true;
    }
    if (fase.fase === "error") {
      aviso(String(fase.detalle), true);
      pintarEstadoTira();
      return false;
    }
  }
  aviso("la instalación tarda demasiado", true);
  return false;
}

async function actualizarMod(m) {
  if (!S.activa || !m || !m.archivo) return;
  try {
    const cuerpo = { instancia: S.activa.id, archivo: m.archivo };
    if (m.version_id_nueva) cuerpo.version_id = m.version_id_nueva;
    await enviar("/api/mods/actualizar", cuerpo);
    aviso(`actualizando ${m.titulo}${m.version_nueva ? " a " + m.version_nueva : ""}`);
    pintarEstadoTira({ fase: "descargando", detalle: m.titulo || m.archivo });
    if (await esperarMods(m.titulo || m.archivo)) await cargarActualizacionesMods();
  } catch (e) { aviso(String(e.message), true); }
}

async function volverVersionMod(m) {
  if (!S.activa || !m || !m.archivo) return;
  if (!confirm(`¿Volver ${m.titulo} a la versión anterior?`)) return;
  try {
    await enviar("/api/mods/rollback", { instancia: S.activa.id, archivo: m.archivo });
    aviso(`volviendo ${m.titulo} a la versión anterior`);
    if (await esperarMods(m.titulo || m.archivo)) await cargarActualizacionesMods();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarBusquedaMods() {
  const caja = $("lista-mods-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaMods || []).forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}</div>
        <div class="tarjeta-meta">${esc(m.autor || "")} · ${esc(m.descargas || 0)} descargas</div>
        <div class="pista">${esc(m.descripcion || "")}</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="instalar">Instalar</button></div>`;
    t.querySelector("button").addEventListener("click", () => instalarMod(m.slug || m.id, m.origen || "modrinth"));
    caja.appendChild(t);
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

async function instalarMod(slug, origen = "modrinth") {
  if (!S.activa || !slug) return;
  try {
    await enviar("/api/mods/instalar", { instancia: S.activa.id, slug, origen });
    aviso(`instalando ${slug} y sus dependencias`);
    pintarEstadoTira({ fase: "descargando", detalle: slug });
    for (let paso = 0; paso < 180; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1000));
      const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
      const fase = d.fase || {};
      if (fase.fase === "instalando") {
        $("mods-estado").textContent = fase.detalle || "instalando";
        pintarEstadoTira(fase);
      }
      if (fase.fase === "listo") {
        aviso(`listo · ${fase.detalle || slug}`);
        await cargarMods();
        pintarEstadoTira();
        return;
      }
      if (fase.fase === "error") {
        aviso(String(fase.detalle), true);
        pintarEstadoTira();
        return;
      }
    }
    aviso("la instalación tarda demasiado", true);
  } catch (e) { aviso(String(e.message), true); }
}
