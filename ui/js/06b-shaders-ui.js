// Vespera - selector y busqueda de shaders instalados.

function pintarShaders() {
  const sel = $("shaders-pack");
  const boton = $("shaders-usar");
  if (!sel || !boton) return;
  const d = S.shaders || {};
  const lista = Array.isArray(d.disponibles) ? d.disponibles : [];
  sel.innerHTML = "";
  if (!lista.length) {
    const opcion = document.createElement("option");
    opcion.value = "";
    opcion.textContent = "sin packs · instalá uno abajo";
    sel.appendChild(opcion);
    sel.disabled = true;
    boton.disabled = true;
    return;
  }
  const vacia = document.createElement("option");
  vacia.value = "";
  vacia.textContent = "elegir pack…";
  sel.appendChild(vacia);
  lista.forEach((nombre) => {
    const opcion = document.createElement("option");
    opcion.value = nombre;
    opcion.textContent = nombre;
    if (d.activo && d.pack === nombre) opcion.selected = true;
    sel.appendChild(opcion);
  });
  sel.disabled = false;
  boton.disabled = false;
}

async function usarPackShaders() {
  if (!S.activa) return;
  const sel = $("shaders-pack");
  const boton = $("shaders-usar");
  const pack = sel ? sel.value : "";
  if (!pack) {
    aviso("elegí un pack de shaders instalado", true);
    return;
  }
  const req = S.shaders && S.shaders.requisito;
  if (req && req.ok === false) {
    aviso(req.texto || "shaders no disponibles para esta instancia", true);
    return;
  }
  if (boton) boton.disabled = true;
  const ident = S.activa.id;
  try {
    const d = await enviar("/api/shaders", { instancia: ident, pack });
    if (!S.activa || S.activa.id !== ident) return;
    S.shaders = d;
    const estado = { ...S.activa, shaders: Boolean(d.activo) };
    S.activa = estado;
    S.instancias = S.instancias.map((i) => (i.id === ident ? estado : i));
    if ($("ajuste-shaders")) $("ajuste-shaders").checked = Boolean(d.activo);
    if ($("shaders-estado")) $("shaders-estado").textContent = d.activo ? "activados" : "apagados";
    if ($("shaders-pista")) $("shaders-pista").textContent = d.pack ? `shader activo · ${d.pack}` : "shaders listos";
    pintarShaders();
    aviso(d.pack ? `shader activo: ${d.pack}` : "shader aplicado");
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    if (boton) boton.disabled = false;
  }
}

function pintarBusquedaShaders() {
  const caja = $("lista-shaders-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaShaders || []).forEach((r) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(r.titulo)}</div>
        <div class="tarjeta-meta">${esc(r.autor || "")} · ${esc(r.descargas || 0)} descargas</div>
        <div class="pista">${esc(r.descripcion || "")}</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="instalar">Instalar</button></div>`;
    const boton = t.querySelector("button");
    boton.addEventListener("click", () => instalarShader(r.slug || r.id, boton));
    caja.appendChild(t);
  });
}

async function buscarShaders(evento) {
  if (evento) evento.preventDefault();
  const estado = $("shaders-busqueda-estado");
  if (!S.activa) {
    if (estado) estado.textContent = "elegí una instancia primero";
    return;
  }
  const q = ($("shaders-q") && $("shaders-q").value) || "";
  if (estado) estado.textContent = "buscando…";
  try {
    const d = await pedir(
      `/api/recursos/buscar?instancia=${encodeURIComponent(S.activa.id)}&tipo=shader&q=${encodeURIComponent(q)}`);
    S.busquedaShaders = d.resultados || [];
    pintarBusquedaShaders();
    if (estado) {
      estado.textContent = S.busquedaShaders.length
        ? `${S.busquedaShaders.length} resultados`
        : "sin resultados en Modrinth";
    }
  } catch (e) {
    if (estado) estado.textContent = "";
    aviso(String(e.message), true);
  }
}

async function instalarShader(slug, boton, tarea = null, instancia = "") {
  if (!S.activa || !slug) return;
  const idInst = instancia || S.activa.id;
  if (!tarea) {
    tarea = dlCrear("shader", `Instalar shader ${slug}`, {
      detalle: "en cola",
      reintentar: () => instalarShader(slug, null, null, idInst),
    });
  }
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Instalando…";
  }
  try {
    dlActualizar(tarea, "descargando e instalando…");
    const d = await enviar("/api/recursos/instalar", {
      instancia: idInst, slug, tipo: "shader",
    });
    dlCerrar(tarea, "ok", d.pack || d.archivo || slug);
    aviso(`shader instalado · ${d.pack || d.archivo || slug}`);
    if (S.activa && S.activa.id === idInst) await mirarShadersPista();
  } catch (e) {
    dlCerrar(tarea, "error", String(e.message));
    aviso(String(e.message), true);
  } finally {
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Instalar";
    }
  }
}
