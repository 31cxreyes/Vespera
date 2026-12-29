// Vespera - servidores locales: crear, administrar, consola y propiedades.
// ------------------------------------------------------------------ local
const SL = {
  lista: [],
  sel: null,
  versiones: [],
  cargadores: [],
  sugerida: null,
  reloj: null,
  props: {},
  propsAbiertas: false,
  respaldos: [],
  invitacion: null,
};

const SL_ESTADOS = {
  "sin-instalar": "sin instalar",
  instalando: "instalando…",
  detenido: "detenido",
  arrancando: "arrancando…",
  corriendo: "corriendo",
  deteniendo: "deteniendo…",
  error: "error",
};

function slPista(texto, error = false) {
  const p = $("local-pista");
  if (!p) return;
  p.textContent = texto || "";
  p.classList.toggle("pista-error", Boolean(error));
}

async function cargarVersionesLocal() {
  if (SL.versiones.length) return;
  try {
    const d = await pedir("/api/versiones?tipo=release");
    SL.versiones = (d.versiones || []).slice(0, 60);
  } catch (e) {
    SL.versiones = [];
    slPista("no se pudo leer el catálogo de versiones", true);
  }
  const sel = $("local-mc");
  if (!sel) return;
  sel.innerHTML = "";
  SL.versiones.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = v.id;
    sel.append(opt);
  });
  if (!SL.versiones.length) return;
  const preferida = S.activa && SL.versiones.some((v) => v.id === S.activa.mc) ? S.activa.mc : SL.versiones[0].id;
  sel.value = preferida;
  await alCambiarMcLocal();
}

async function alCambiarMcLocal() {
  const mc = $("local-mc").value;
  if (!mc) return;
  const cargador = $("local-cargador").value;
  try {
    const d = await pedir(`/api/cargadores?mc=${encodeURIComponent(mc)}`);
    SL.cargadores = d.cargadores || [];
  } catch {
    SL.cargadores = [];
  }
  pintarVersionesCargadorLocal();
  await actualizarRamLocal();
}

function pintarVersionesCargadorLocal() {
  const cargador = $("local-cargador").value;
  const campo = $("local-cargador-campo");
  const sel = $("local-cargador-version");
  if (!sel || !campo) return;
  sel.innerHTML = "";
  if (cargador === "vanilla") {
    campo.classList.add("oculto");
    return;
  }
  campo.classList.remove("oculto");
  const info = SL.cargadores.find((c) => c.id === cargador);
  const versiones = info ? info.versiones || [] : [];
  if (!versiones.length) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "sin versiones para esta combinación";
    sel.append(opt);
    return;
  }
  versiones.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v;
    opt.textContent = v;
    sel.append(opt);
  });
  if (info && info.recomendada) sel.value = info.recomendada;
}

async function actualizarRamLocal() {
  const mc = $("local-mc").value;
  const cargador = $("local-cargador").value;
  const boton = $("local-ram-usar");
  const pista = $("local-ram-pista");
  if (!mc) return;
  try {
    const d = await pedir(`/api/ram-recomendada?mc=${encodeURIComponent(mc)}&cargador=${encodeURIComponent(cargador)}`);
    SL.sugerida = d;
    const actual = Number($("local-ram").value);
    pista.textContent = `Recomendada para ${d.cargador_nombre || NOMBRE_CARGADOR[cargador] || cargador} ${mc}: ${d.texto || `${(d.mb / 1024).toFixed(1)} GB`}.`;
    if (boton) boton.classList.toggle("oculto", actual === d.mb);
  } catch {
    SL.sugerida = null;
    pista.textContent = "";
    if (boton) boton.classList.add("oculto");
  }
}

function usarRamLocal() {
  if (!SL.sugerida) return;
  $("local-ram").value = SL.sugerida.mb;
  $("local-ram-valor").textContent = `${(SL.sugerida.mb / 1024).toFixed(1)} GB`;
  $("local-ram-usar").classList.add("oculto");
}

async function cargarServidoresLocales() {
  try {
    const d = await pedir("/api/servidores-locales");
    SL.lista = d.servidores || [];
  } catch (e) {
    SL.lista = [];
    slPista(String(e.message), true);
  }
  pintarLocal();
}

function estadoLocal(s) {
  const fase = s.estado || "detenido";
  let texto = SL_ESTADOS[fase] || fase;
  if (s.jugadores && s.jugadores.online) texto += ` · ${s.jugadores.online} jugador(es)`;
  if (fase === "error" && s.error) texto += ` · ${s.error}`;
  return texto;
}

function pintarLocal() {
  const caja = $("local-lista");
  if (!caja) return;
  caja.innerHTML = "";
  $("local-cuenta").textContent = SL.lista.length
    ? `${SL.lista.length} servidor(es) local(es)`
    : "Servidor local";
  if (!SL.lista.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "Todavía no tienes servidores locales. Crea uno arriba y Vespera lo instala por ti.";
    caja.append(p);
  }
  SL.lista.forEach((s) => {
    const fila = document.createElement("div");
    fila.className = "tarjeta";
    const texto = document.createElement("div");
    const nombre = document.createElement("div");
    nombre.className = "tarjeta-nombre";
    nombre.textContent = s.nombre;
    const meta = document.createElement("div");
    meta.className = "tarjeta-meta";
    const cargador = NOMBRE_CARGADOR[s.cargador] || s.cargador;
    meta.textContent = `${s.mc} · ${cargador}${s.cargador_version ? " " + s.cargador_version : ""} · puerto ${s.puerto} · ${(s.ram / 1024).toFixed(1)} GB`;
    const estado = document.createElement("div");
    estado.className = "pista";
    estado.textContent = estadoLocal(s);
    texto.append(nombre, meta, estado);
    const acciones = document.createElement("div");
    acciones.className = "tarjeta-acciones";
    const admin = document.createElement("button");
    admin.type = "button";
    admin.className = "mini";
    admin.textContent = "Administrar";
    admin.addEventListener("click", () => seleccionarLocal(s.id));
    const marcha = document.createElement("button");
    marcha.type = "button";
    marcha.className = "mini";
    const activo = ["corriendo", "arrancando", "instalando", "deteniendo"].includes(s.estado);
    marcha.textContent = activo ? "Detener" : (s.instalado ? "Iniciar" : "Instalar e iniciar");
    marcha.disabled = ["instalando", "arrancando", "deteniendo"].includes(s.estado);
    marcha.addEventListener("click", () => (activo ? accionDetenerLocal(s.id) : accionIniciarLocal(s.id)));
    acciones.append(admin, marcha);
    fila.append(texto, acciones);
    caja.append(fila);
  });
  if (SL.sel) {
    const actual = SL.lista.find((x) => x.id === SL.sel);
    if (actual) pintarPanelLocal(actual, false);
    else { SL.sel = null; $("local-panel").classList.add("oculto"); }
  }
}

function seleccionarLocal(ident) {
  const s = SL.lista.find((x) => x.id === ident);
  if (!s) return;
  const cambio = SL.sel !== ident;
  SL.sel = ident;
  SL.propsAbiertas = false;
  SL.invitacion = null;
  if ($("local-propiedades-pista")) $("local-propiedades-pista").textContent = "";
  if ($("local-invitacion-caja")) $("local-invitacion-caja").classList.add("oculto");
  if ($("local-invitacion-pista")) $("local-invitacion-pista").textContent = "";
  pintarPanelLocal(s, cambio);
  cargarLogLocal(true);
  cargarRespaldosLocal();
  if (cambio) $("local-panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function pintarRespaldosLocal() {
  const caja = $("local-respaldos");
  if (!caja) return;
  caja.innerHTML = "";
  const lista = SL.respaldos || [];
  if (!lista.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "Todavía no hay respaldos del mundo.";
    caja.append(p);
    return;
  }
  lista.forEach((r) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(r.nombre)}</div>
        <div class="tarjeta-meta">${esc(r.fecha || "")} · ${esc(r.mb || 0)} MB</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="restaurar">Restaurar</button></div>`;
    t.querySelector("button").addEventListener("click", () => restaurarRespaldoLocal(r));
    caja.append(t);
  });
}

async function cargarRespaldosLocal() {
  if (!$("local-respaldos") || !SL.sel) return;
  try {
    const d = await pedir(`/api/servidores-locales/respaldos?id=${encodeURIComponent(SL.sel)}`);
    SL.respaldos = d.respaldos || [];
  } catch (e) { SL.respaldos = []; }
  pintarRespaldosLocal();
}

async function crearRespaldoLocal() {
  if (!SL.sel) return;
  const boton = $("local-respaldo-crear");
  if (boton) { boton.disabled = true; boton.textContent = "Respaldando…"; }
  try {
    const d = await enviar("/api/servidores-locales/respaldar", { id: SL.sel });
    SL.respaldos = d.respaldos || [];
    pintarRespaldosLocal();
    slPista(`respaldo listo · ${d.nombre} (${d.archivos} archivos)`);
  } catch (e) { slPista(String(e.message), true); }
  finally { if (boton) { boton.disabled = false; boton.textContent = "Respaldar mundo"; } }
}

async function restaurarRespaldoLocal(r) {
  if (!SL.sel || !r) return;
  if (!confirm(`¿Restaurar ${r.nombre}? El mundo actual se reemplaza por el del respaldo.`)) return;
  try {
    const d = await enviar("/api/servidores-locales/restaurar", { id: SL.sel, nombre: r.nombre });
    SL.respaldos = d.respaldos || SL.respaldos;
    pintarRespaldosLocal();
    slPista(`mundo restaurado desde ${r.nombre} (${d.archivos} archivos)`);
  } catch (e) { slPista(String(e.message), true); }
}

function pintarPanelLocal(s, rellenarCampos) {
  $("local-panel").classList.remove("oculto");
  $("local-panel-nombre").textContent = s.nombre;
  const cargador = NOMBRE_CARGADOR[s.cargador] || s.cargador;
  let estado = `Minecraft ${s.mc} · ${cargador}${s.cargador_version ? " " + s.cargador_version : ""} · ${estadoLocal(s)}`;
  if (s.texto_estado && ["instalando", "arrancando", "deteniendo"].includes(s.estado)) estado += ` · ${s.texto_estado}`;
  $("local-panel-estado").textContent = estado;
  $("local-panel-dir").textContent = s.direccion || `127.0.0.1:${s.puerto}`;
  const fase = s.estado;
  const ocupado = ["instalando", "arrancando", "deteniendo"].includes(fase);
  const vivo = fase === "corriendo" || fase === "arrancando";
  $("local-iniciar").disabled = ocupado || vivo;
  $("local-reiniciar").disabled = !["corriendo", "detenido", "error"].includes(fase);
  $("local-detener").disabled = !["corriendo", "arrancando"].includes(fase);
  $("local-reinstalar").disabled = ocupado;
  $("local-borrar").disabled = ocupado;
  $("local-comando").disabled = fase !== "corriendo";
  $("local-enviar").disabled = fase !== "corriendo";
  if (rellenarCampos) {
    $("local-e-ram").value = s.ram;
    $("local-e-ram-valor").textContent = `${(s.ram / 1024).toFixed(1)} GB`;
    $("local-e-puerto").value = s.puerto;
    $("local-e-max").value = s.max_jugadores;
    $("local-e-dificultad").value = s.difficulty || "normal";
    $("local-e-online").checked = Boolean(s.online_mode);
    $("local-e-jvm").value = s.jvm_args || "";
  }
}

async function crearServidorLocal() {
  const nombre = $("local-nombre").value.trim();
  const mc = $("local-mc").value;
  const cargador = $("local-cargador").value;
  const version = cargador === "vanilla" ? "" : $("local-cargador-version").value;
  if (!nombre) { slPista("ponle un nombre al servidor", true); $("local-nombre").focus(); return; }
  if (!mc) { slPista("falta la versión de Minecraft", true); return; }
  if (cargador !== "vanilla" && !version) { slPista(`no hay versiones de ${NOMBRE_CARGADOR[cargador]} para ${mc}`, true); return; }
  const boton = $("local-crear");
  boton.disabled = true;
  slPista("creando servidor…");
  try {
    const d = await enviar("/api/servidores-locales/crear", {
      nombre, mc, cargador, cargador_version: version,
      ram: Number($("local-ram").value), puerto: Number($("local-puerto").value),
      difficulty: $("local-dificultad").value, max_jugadores: Number($("local-max").value),
      online_mode: $("local-online").checked,
    });
    $("local-nombre").value = "";
    slPista("servidor creado. Pulsa Instalar e iniciar para descargarlo y prenderlo.");
    await cargarServidoresLocales();
    seleccionarLocal(d.servidor.id);
  } catch (e) {
    slPista(String(e.message), true);
  } finally {
    boton.disabled = false;
  }
}

async function accionLocal(accion, cuerpo, mensaje) {
  try {
    await enviar(`/api/servidores-locales/${accion}`, cuerpo);
    if (mensaje) slPista(mensaje);
    await cargarServidoresLocales();
    if (SL.sel) cargarLogLocal(true);
  } catch (e) {
    slPista(String(e.message), true);
    await cargarServidoresLocales();
  }
}

function accionIniciarLocal(ident) {
  slPista("iniciando servidor…");
  return accionLocal("iniciar", { id: ident }, "iniciando servidor…");
}

function accionDetenerLocal(ident) {
  return accionLocal("detener", { id: ident, forzar: false }, "deteniendo servidor…");
}

async function guardarCambiosLocal() {
  if (!SL.sel) return;
  const cuerpo = {
    id: SL.sel,
    ram: Number($("local-e-ram").value),
    puerto: Number($("local-e-puerto").value),
    max_jugadores: Number($("local-e-max").value),
    difficulty: $("local-e-dificultad").value,
    online_mode: $("local-e-online").checked,
    jvm_args: $("local-e-jvm").value.trim(),
  };
  try {
    const d = await enviar("/api/servidores-locales/ajustar", cuerpo);
    slPista("cambios guardados");
    const idx = SL.lista.findIndex((x) => x.id === SL.sel);
    if (idx >= 0) SL.lista[idx] = d.servidor;
    pintarLocal();
    pintarPanelLocal(d.servidor, true);
  } catch (e) {
    slPista(String(e.message), true);
  }
}

async function borrarServidorLocal() {
  if (!SL.sel) return;
  const s = SL.lista.find((x) => x.id === SL.sel);
  const nombre = s ? s.nombre : SL.sel;
  if (!confirm(`¿Borrar el servidor "${nombre}"?\n\nSe detiene si está corriendo y su carpeta va a la papelera de Vespera.`)) return;
  try {
    await enviar("/api/servidores-locales/borrar", { id: SL.sel });
    SL.sel = null;
    $("local-panel").classList.add("oculto");
    slPista("servidor borrado");
    await cargarServidoresLocales();
  } catch (e) {
    slPista(String(e.message), true);
  }
}

async function cargarLogLocal(forzar = false) {
  if (!SL.sel) return;
  const pre = $("local-consola");
  if (!pre) return;
  try {
    const d = await pedir(`/api/servidores-locales/log?id=${encodeURIComponent(SL.sel)}&lineas=160`);
    const cerca = pre.scrollHeight - pre.scrollTop - pre.clientHeight < 40;
    if (forzar || pre.textContent !== d.log) {
      pre.textContent = d.log || "(sin salida todavía)";
      if (cerca || forzar) pre.scrollTop = pre.scrollHeight;
    }
    if (d.estado) {
      const idx = SL.lista.findIndex((x) => x.id === SL.sel);
      if (idx >= 0) SL.lista[idx] = d.estado;
      pintarPanelLocal(d.estado, false);
    }
  } catch {
    /* el refresco siguiente lo reintenta */
  }
}

async function enviarComandoLocal(e) {
  e.preventDefault();
  if (!SL.sel) return;
  const campo = $("local-comando");
  const texto = campo.value.trim();
  if (!texto) return;
  campo.value = "";
  try {
    await enviar("/api/servidores-locales/comando", { id: SL.sel, comando: texto });
    await cargarLogLocal(true);
  } catch (err) {
    slPista(String(err.message), true);
  }
}

async function verPropiedadesLocal() {
  if (!SL.sel) return;
  const pista = $("local-propiedades-pista");
  if (SL.propsAbiertas) {
    SL.propsAbiertas = false;
    pista.textContent = "";
    $("local-e-propiedades").textContent = "Ver server.properties";
    return;
  }
  try {
    const d = await pedir(`/api/servidores-locales/propiedades?id=${encodeURIComponent(SL.sel)}`);
    SL.props = d.propiedades || {};
    SL.propsAbiertas = true;
    pista.textContent = Object.entries(SL.props).map(([k, v]) => `${k}=${v}`).join("  ·  ");
    $("local-e-propiedades").textContent = "Ocultar server.properties";
  } catch (err) {
    slPista(String(err.message), true);
  }
}

function refrescarRelojLocal() {
  clearInterval(SL.reloj);
  SL.reloj = setInterval(async () => {
    if (S.vista !== "local") return;
    if (SL.ocupado) return;
    SL.ocupado = true;
    try {
      const d = await pedir("/api/servidores-locales");
      SL.lista = d.servidores || [];
      pintarLocal();
      if (SL.sel) await cargarLogLocal(false);
    } catch {
      /* sin conexión momentánea */
    } finally {
      SL.ocupado = false;
    }
  }, 2600);
}

async function compartirServidorLocal() {
  if (!SL.sel) return;
  const boton = $("local-compartir");
  const pista = $("local-invitacion-pista");
  if (boton) boton.disabled = true;
  if (pista) { pista.textContent = "armando manifiesto de mods y configs…"; pista.classList.remove("pista-error"); }
  try {
    const d = await enviar("/api/servidores-locales/compartir", { id: SL.sel });
    SL.invitacion = d;
    if ($("local-codigo")) $("local-codigo").value = d.codigo || "";
    if ($("local-invitacion-caja")) $("local-invitacion-caja").classList.remove("oculto");
    const r = d.resumen || {};
    const texto = `invitación lista: ${r.mods || 0} mods, ${r.configs || 0} configs (${r.mb || 0} MB)`;
    if (pista) pista.textContent = d.aviso ? `${texto}. ${d.aviso}` : `${texto}. Comparte el código VSP1- con quien se une.`;
    if (d.aviso) slPista(d.aviso, true);
  } catch (e) {
    if (pista) { pista.textContent = String(e.message); pista.classList.add("pista-error"); }
  } finally {
    if (boton) boton.disabled = false;
  }
}

async function unirseServidorLocal() {
  const campo = $("local-unirse-codigo");
  const pista = $("local-unirse-pista");
  const boton = $("local-unirse");
  const codigo = campo ? campo.value.trim() : "";
  if (!codigo) {
    if (pista) { pista.textContent = "pega primero el código VSP1- del anfitrión"; pista.classList.add("pista-error"); }
    return;
  }
  if (boton) boton.disabled = true;
  if (pista) { pista.textContent = "conectando con el anfitrión y bajando archivos…"; pista.classList.remove("pista-error"); }
  try {
    const d = await enviar("/api/servidores-locales/unirse", { codigo });
    const r = d.resumen || {};
    const s = d.servidor || {};
    if (campo) campo.value = "";
    if (typeof recargarInstancias === "function") await recargarInstancias();
    if (pista) pista.textContent = `instancia "${d.instancia.nombre}" creada: ${r.mods || 0} mods, ${r.configs || 0} configs (${r.mb || 0} MB). Servidor ${s.direccion || ""} agregado a tu lista.`;
  } catch (e) {
    if (pista) { pista.textContent = String(e.message); pista.classList.add("pista-error"); }
  } finally {
    if (boton) boton.disabled = false;
  }
}

async function abrirServidorLocal() {
  await cargarVersionesLocal();
  await cargarServidoresLocales();
  refrescarRelojLocal();
}

function conectarServidorLocal() {
  const al = (id, evento, fn) => { if ($(id)) $(id).addEventListener(evento, fn); };
  al("local-refrescar", "click", async () => { await cargarServidoresLocales(); if (SL.sel) cargarLogLocal(true); });
  al("local-crear", "click", crearServidorLocal);
  al("local-mc", "change", alCambiarMcLocal);
  al("local-cargador", "change", async () => { pintarVersionesCargadorLocal(); await actualizarRamLocal(); });
  al("local-ram", "input", (e) => {
    $("local-ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
    if (SL.sugerida) $("local-ram-usar").classList.toggle("oculto", Number(e.target.value) === SL.sugerida.mb);
  });
  al("local-ram-usar", "click", usarRamLocal);
  al("local-iniciar", "click", () => SL.sel && accionLocal("iniciar", { id: SL.sel }, "iniciando servidor…"));
  al("local-reiniciar", "click", () => SL.sel && accionLocal("reiniciar", { id: SL.sel }, "reiniciando servidor…"));
  al("local-detener", "click", () => SL.sel && accionLocal("detener", { id: SL.sel, forzar: false }, "deteniendo servidor…"));
  al("local-reinstalar", "click", () => {
    if (!SL.sel) return;
    if (!confirm("¿Reinstalar el servidor? Se descarga de nuevo el cargador; los mundos y configs se conservan.")) return;
    accionLocal("reinstalar", { id: SL.sel }, "reinstalando servidor…");
  });
  al("local-abrir", "click", async () => { if (SL.sel) { try { await enviar("/api/servidores-locales/abrir", { id: SL.sel }); } catch (e) { slPista(String(e.message), true); } } });
  al("local-borrar", "click", borrarServidorLocal);
  al("local-e-guardar", "click", guardarCambiosLocal);
  al("local-e-ram", "input", (e) => { $("local-e-ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`; });
  al("local-e-propiedades", "click", verPropiedadesLocal);
  al("local-respaldo-crear", "click", crearRespaldoLocal);
  al("local-compartir", "click", compartirServidorLocal);
  al("local-copiar-codigo", "click", async () => {
    const texto = ($("local-codigo") && $("local-codigo").value) || "";
    if (!texto) return;
    try {
      await navigator.clipboard.writeText(texto);
      if ($("local-invitacion-pista")) $("local-invitacion-pista").textContent = "código copiado al portapapeles";
    } catch {
      if ($("local-codigo")) $("local-codigo").select();
      if ($("local-invitacion-pista")) $("local-invitacion-pista").textContent = "selecciona y copia el código manualmente";
    }
  });
  al("local-unirse", "click", unirseServidorLocal);
  al("local-log-refrescar", "click", () => cargarLogLocal(true));
  al("local-comando-form", "submit", enviarComandoLocal);
  al("local-copiar-dir", "click", async () => {
    if (!SL.sel) return;
    const s = SL.lista.find((x) => x.id === SL.sel);
    const texto = s ? s.direccion : "";
    try {
      await navigator.clipboard.writeText(texto);
      slPista(`dirección copiada: ${texto}`);
    } catch {
      slPista(`dirección: ${texto}`);
    }
  });
}
