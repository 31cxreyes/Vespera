// Vespera - ajustes globales, de instancia, fondo, crash, packs y GPU.
// ------------------------------------------------------------------ ajustes
function pintarAjustesGlobales() {
  const modo = S.ajustes.modo === "experto" ? "experto" : "guiado";
  $("ajuste-modo-interfaz").value = modo;
  const cristal = S.ajustes.cristal !== false;
  const cajaCristal = $("ajuste-cristal");
  if (cajaCristal) cajaCristal.checked = cristal;
  aplicarOscuridadFondo(S.ajustes.oscurecer_fondo || 0);
  aplicarCristal(cristal);
  cargarTelefonos();
  cargarClaveCurseForge();
}

function pintarClaveCurseForge(info) {
  S.cfEstado = info || { configurada: false, origen: "" };
  const estado = $("cf-estado");
  if (estado) {
    estado.textContent = S.cfEstado.configurada
      ? (S.cfEstado.origen === "entorno"
        ? `activa por ${S.cfEstado.variable || "entorno"}`
        : "clave guardada")
      : "sin clave";
  }
}

async function cargarClaveCurseForge() {
  if (!$("cf-estado")) return;
  try {
    const d = await pedir("/api/curseforge/clave");
    pintarClaveCurseForge(d);
  } catch {
    pintarClaveCurseForge(null);
  }
}

async function guardarClaveCurseForge() {
  const campo = $("cf-clave");
  const pista = $("cf-pista");
  const valor = campo ? campo.value.trim() : "";
  if (!valor) {
    if (pista) pista.textContent = "pega una clave antes de guardar";
    return;
  }
  try {
    const d = await enviar("/api/curseforge/clave", { clave: valor });
    pintarClaveCurseForge(d);
    if (campo) campo.value = "";
    if (pista) pista.textContent = d.origen === "entorno"
      ? "el entorno ya tiene una clave activa; se usara esa"
      : "clave guardada en datos/curseforge-key.txt";
  } catch (e) {
    if (pista) pista.textContent = String(e.message);
  }
}

async function quitarClaveCurseForge() {
  const pista = $("cf-pista");
  try {
    const d = await enviar("/api/curseforge/clave", { clave: "" });
    pintarClaveCurseForge(d);
    if ($("cf-clave")) $("cf-clave").value = "";
    if (pista) pista.textContent = d.configurada
      ? "la clave del entorno sigue activa"
      : "clave borrada";
  } catch (e) {
    if (pista) pista.textContent = String(e.message);
  }
}

function pintarTelefonos() {
  const caja = $("lista-telefonos");
  const estado = $("telefono-estado");
  if (!caja || !estado) return;
  const info = S.telefonoInfo || {};
  const lista = S.telefonos || [];
  if (info.modo_red) {
    const donde = info.ip ? `${info.ip}:${info.puerto}` : `puerto ${info.puerto || ""}`;
    const esquema = info.https ? "https" : "http";
    estado.textContent = `red local activa en ${esquema}://${donde} · ${lista.length} ${lista.length === 1 ? "teléfono" : "teléfonos"}`;
  } else {
    estado.textContent = "modo local: iniciá el backend con --host 0.0.0.0 para entrar desde el teléfono";
  }
  if (info.aviso) $("telefono-aviso").textContent = info.aviso;
  caja.innerHTML = "";
  lista.forEach((d) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    const creado = d.creado ? d.creado.replace("T", " ").replace("Z", " UTC") : "";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(d.nombre)}</div>
        <div class="tarjeta-meta">${esc(d.id)}${creado ? " · " + esc(creado) : ""}</div>
      </div>
      <div class="tarjeta-acciones">
        <button data-a="rotar">Rotar clave</button>
        <button data-a="revocar">Revocar</button>
      </div>`;
    t.querySelector('[data-a="rotar"]').addEventListener("click", () => rotarTelefono(d.id));
    t.querySelector('[data-a="revocar"]').addEventListener("click", () => revocarTelefono(d));
    caja.appendChild(t);
  });
}

async function cargarTelefonos() {
  if (!$("lista-telefonos")) return;
  try {
    const d = await pedir("/api/telefono");
    S.telefonoInfo = d;
    S.telefonos = d.dispositivos || [];
  } catch (e) {
    S.telefonoInfo = null;
    S.telefonos = [];
  }
  pintarTelefonos();
}

function mostrarEnlaceTelefono(enlace) {
  const caja = $("telefono-enlace-caja");
  const campo = $("telefono-enlace");
  if (!caja || !campo) return;
  campo.value = enlace || "";
  caja.classList.toggle("oculto", !enlace);
}

async function crearTelefono() {
  const entrada = $("telefono-nombre");
  const boton = $("telefono-crear");
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Agregando…";
  }
  try {
    const d = await enviar("/api/telefono/dispositivos", {
      nombre: (entrada && entrada.value.trim()) || "",
    });
    if (entrada) entrada.value = "";
    mostrarEnlaceTelefono(d.dispositivo && d.dispositivo.enlace);
    await cargarTelefonos();
    aviso("teléfono agregado · copiá el enlace ahora, no se vuelve a mostrar");
  } catch (e) { aviso(String(e.message), true); }
  finally {
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Agregar teléfono";
    }
  }
}

async function rotarTelefono(id) {
  try {
    const d = await enviar("/api/telefono/dispositivos/rotar", { id });
    mostrarEnlaceTelefono(d.dispositivo && d.dispositivo.enlace);
    await cargarTelefonos();
    aviso("clave rotada · el enlace anterior ya no sirve");
  } catch (e) { aviso(String(e.message), true); }
}

async function revocarTelefono(dispositivo) {
  if (!dispositivo) return;
  try {
    await enviar("/api/telefono/dispositivos/revocar", { id: dispositivo.id });
    mostrarEnlaceTelefono("");
    await cargarTelefonos();
    aviso(`acceso revocado para ${dispositivo.nombre}`);
  } catch (e) { aviso(String(e.message), true); }
}

function aplicarModoInterfaz() {
  const modo = S.ajustes.modo === "experto" ? "experto" : "guiado";
  S.modo = modo;
  const experto = modo === "experto";
  document.body.classList.toggle("modo-experto", experto);
  document.body.classList.toggle("modo-basico", !experto);
  if (!experto && S.vista && !VISTAS_BASICAS.has(S.vista)) mostrarDrawer("inicio");
  document.querySelectorAll(".solo-dev").forEach((n) => n.classList.toggle("oculto", !S.dev));
}

async function guardarModoInterfaz() {
  const boton = $("ajuste-modo-guardar");
  const modo = $("ajuste-modo-interfaz").value;
  boton.disabled = true;
  boton.textContent = "Guardando…";
  try {
    const d = await enviar("/api/ajustes", { modo });
    S.ajustes = d.ajustes;
    aplicarModoInterfaz();
    pintarAjustesGlobales();
    aviso("modo guardado");
  } catch (e) { aviso(String(e.message), true); }
  finally {
    boton.disabled = false;
    boton.textContent = "Guardar";
  }
}

function aplicarCristal(valor) {
  document.body.classList.toggle("cristal", Boolean(valor));
}

async function guardarAjustesGlobales() {
  try {
    const d = await enviar("/api/ajustes", {
      cristal: Boolean($("ajuste-cristal").checked),
    });
    S.ajustes = d.ajustes;
    pintarAjustesGlobales();
    aviso("ajustes guardados");
  } catch (e) { aviso(String(e.message), true); }
}

function pintarAjustesInstancia() {
  const i = S.activa;
  const sin = !i;
  ["ajuste-nombre", "ajuste-version", "ajuste-ram", "ajuste-ancho", "ajuste-alto", "ajuste-guardar", "ajuste-borrar", "ajuste-respaldo", "ajuste-exportar", "ajuste-exportar-mrpack"].forEach((id) => {
    if ($(id)) $(id).disabled = sin;
  });
  if (sin) {
    $("ajuste-nombre").value = "";
    $("ajuste-version").value = "";
    $("ajuste-ancho").value = "";
    $("ajuste-alto").value = "";
    ramSugerida = null;
    ramSugeridaToken += 1;
    respaldosLista = [];
    jvmPresets = [];
    respaldoToken += 1;
    jvmToken += 1;
    pintarRespaldos();
    pintarPresetsJvm();
    $("ram-pista").textContent = "";
    $("ram-usar").classList.add("oculto");
    $("ajuste-cargador-estado").textContent = "—";
    $("ajuste-cargador").classList.add("oculto");
    $("ajuste-java").textContent = "";
    if ($("ajuste-java-guiado")) $("ajuste-java-guiado").textContent = "";
    $("ajuste-shaders").checked = false;
    $("ajuste-shaders").disabled = true;
    S.shaders = null;
    pintarShaders();
    $("ajuste-gpu").disabled = true;
    $("gpu-actual").textContent = "automático";
    $("gpu-pista").textContent = "elegí una instancia para configurar sus gráficos";
    return;
  }
  $("ajuste-nombre").value = i.nombre;
  $("ajuste-version").value = i.version;
  $("ajuste-ram").value = i.ram;
  $("ram-valor").textContent = `${(i.ram / 1024).toFixed(1)} GB`;
  cargarRamSugerida(i);
  cargarRespaldos(i);
  cargarPresetsJvm(i);
  $("ajuste-ancho").value = i.ancho || 1280;
  $("ajuste-alto").value = i.alto || 720;
  $("ajuste-shaders").checked = Boolean(i.shaders);
  $("ajuste-shaders").disabled = false;
  $("ajuste-gpu").disabled = false;
  if ($("ajuste-jvm")) $("ajuste-jvm").value = i.jvm_args || "";
  $("shaders-estado").textContent = i.shaders ? "activados" : "apagados";
  $("shaders-pista").textContent = "Complementary Reimagined · se descarga la primera vez";
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  const esVanilla = cargador === "" || cargador === "vanilla";
  $("ajuste-cargador-estado").textContent = esVanilla
    ? `Vanilla · Minecraft ${i.mc || i.version}`
    : `${NOMBRE_CARGADOR[cargador] || cargador} ${i.cargador_version || ""} · Minecraft ${i.mc || i.version}`;
  $("ajuste-cargador").classList.toggle("oculto", esVanilla);
  pintarJava();
  mirarShadersPista();
  cargarRecursos();
}

async function mirarShadersPista() {
  if (!S.activa) {
    S.shaders = null;
    pintarShaders();
    return;
  }
  const id = S.activa.id;
  try {
    const d = await pedir(`/api/shaders?instancia=${encodeURIComponent(id)}`);
    if (S.activa && S.activa.id === id) {
      S.shaders = d;
      pintarShaders();
      const req = d.requisito && d.requisito.texto ? ` · ${d.requisito.texto}` : "";
      $("shaders-pista").textContent = `${d.resumen || "apagados"}${req}`;
    }
  } catch {
    if (S.activa && S.activa.id === id) {
      S.shaders = null;
      pintarShaders();
    }
  }
}

// ------------------------------------------------------------------ RAM sugerida
let ramSugerida = null;
let ramSugeridaToken = 0;

async function cargarRamSugerida(i) {
  const token = ++ramSugeridaToken;
  const mc = i.mc || "";
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  ramSugerida = null;
  $("ram-usar").classList.add("oculto");
  if (!mc) {
    $("ram-pista").textContent = "";
    return;
  }
  $("ram-pista").textContent = "buscando memoria recomendada…";
  try {
    const d = await pedir(`/api/ram-recomendada?mc=${encodeURIComponent(mc)}&cargador=${encodeURIComponent(cargador)}`);
    if (token !== ramSugeridaToken || !S.activa || S.activa.id !== i.id) return;
    ramSugerida = d;
    $("ram-pista").textContent = `Recomendada: ${d.texto} · ${d.detalle}`;
    actualizarBotonRam();
  } catch {
    if (token === ramSugeridaToken) $("ram-pista").textContent = "";
  }
}

function actualizarBotonRam() {
  const boton = $("ram-usar");
  if (!boton) return;
  const actual = Number($("ajuste-ram").value);
  const mostrar = Boolean(ramSugerida) && Number(ramSugerida.mb) !== actual;
  boton.classList.toggle("oculto", !mostrar);
}

function usarRamRecomendada() {
  if (!ramSugerida) return;
  $("ajuste-ram").value = ramSugerida.mb;
  $("ram-valor").textContent = ramSugerida.texto;
  actualizarBotonRam();
}

async function respaldarInstancia() {
  if (!S.activa) return;
  const boton = $("ajuste-respaldo");
  boton.disabled = true;
  boton.textContent = "Respaldando…";
  try {
    const d = await enviar("/api/instancias/respaldo", { id: S.activa.id });
    aviso(`respaldo listo · ${d.mb} MB`);
  } catch (e) {
    aviso(String(e.message).toUpperCase(), true);
  } finally {
    if (S.activa) cargarRespaldos(S.activa);
    boton.disabled = false;
    boton.textContent = "Respaldar";
  }
}

// ------------------------------------------------------------------ respaldos
let respaldosLista = [];
let respaldoToken = 0;

async function cargarRespaldos(i) {
  const token = ++respaldoToken;
  try {
    const d = await pedir(`/api/instancias/respaldos?id=${encodeURIComponent(i.id)}`);
    if (token !== respaldoToken || !S.activa || S.activa.id !== i.id) return;
    respaldosLista = d.respaldos || [];
    pintarRespaldos();
  } catch {
    if (token === respaldoToken) { respaldosLista = []; pintarRespaldos(); }
  }
}

function pintarRespaldos() {
  const caja = $("respaldo-lista");
  const pista = $("respaldo-pista");
  if (!caja || !pista) return;
  caja.innerHTML = "";
  if (!respaldosLista.length) {
    pista.textContent = S.activa ? "sin respaldos todavía" : "";
    return;
  }
  pista.textContent = `${respaldosLista.length} respaldo(s); se guardan los 3 más recientes`;
  respaldosLista.forEach((r) => {
    const fila = document.createElement("div");
    fila.className = "tarjeta";
    const texto = document.createElement("div");
    const nombre = document.createElement("div");
    nombre.className = "tarjeta-nombre";
    nombre.textContent = r.nombre;
    const meta = document.createElement("div");
    meta.className = "tarjeta-meta";
    meta.textContent = `${r.fecha || ""} · ${r.mb} MB`.trim();
    texto.append(nombre, meta);
    const acciones = document.createElement("div");
    acciones.className = "tarjeta-acciones";
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "mini";
    boton.textContent = "Restaurar";
    boton.addEventListener("click", () => restaurarRespaldo(r.nombre, boton));
    acciones.append(boton);
    fila.append(texto, acciones);
    caja.append(fila);
  });
}

async function restaurarRespaldo(nombre, boton) {
  if (!S.activa) return;
  const seguro = confirm(`Restaurar "${nombre}"?\n\nSe sobrescriben mundos, config y opciones de "${S.activa.nombre}". Antes se guarda un respaldo de lo actual.`);
  if (!seguro) return;
  if (boton) { boton.disabled = true; boton.textContent = "Restaurando…"; }
  try {
    const d = await enviar("/api/instancias/restaurar", { id: S.activa.id, nombre });
    respaldosLista = d.respaldos || [];
    pintarRespaldos();
    aviso(`restaurado · ${d.archivos} archivo(s)`);
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    if (boton) { boton.disabled = false; boton.textContent = "Restaurar"; }
  }
}

// ------------------------------------------------------------------ presets JVM
let jvmPresets = [];
let jvmToken = 0;

async function cargarPresetsJvm(i) {
  const token = ++jvmToken;
  try {
    const d = await pedir(`/api/jvm/presets?instancia=${encodeURIComponent(i.id)}`);
    if (token !== jvmToken || !S.activa || S.activa.id !== i.id) return;
    jvmPresets = d.presets || [];
    pintarPresetsJvm();
  } catch {
    if (token === jvmToken) { jvmPresets = []; pintarPresetsJvm(); }
  }
}

function pintarPresetsJvm() {
  const selector = $("ajuste-jvm-preset");
  const pista = $("jvm-pista");
  if (!selector || !pista) return;
  selector.innerHTML = "";
  const vacio = document.createElement("option");
  vacio.value = "";
  vacio.textContent = "Elegir preset…";
  selector.append(vacio);
  jvmPresets.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.nombre;
    selector.append(opt);
  });
  if (!jvmPresets.length) {
    pista.textContent = S.activa ? "sin presets para esta versión" : "";
    return;
  }
  const rec = jvmPresets.find((p) => p.recomendado) || jvmPresets[0];
  pista.textContent = `${rec.descripcion} Se aplica al pulsar Guardar.`;
}

function usarPresetJvm() {
  const id = $("ajuste-jvm-preset").value;
  const p = jvmPresets.find((x) => x.id === id);
  if (!p) { aviso("elige un preset", true); return; }
  $("ajuste-jvm").value = p.texto;
  $("jvm-pista").textContent = `${p.nombre} listo; pulsa Guardar para aplicarlo.`;
  aviso("preset aplicado al campo JVM");
}

async function guardarAjustes() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/ajustar", {
      id: S.activa.id,
      nombre: $("ajuste-nombre").value,
      version: $("ajuste-version").value,
      ram: Number($("ajuste-ram").value),
      ancho: Number($("ajuste-ancho").value) || 1280,
      alto: Number($("ajuste-alto").value) || 720,
      jvm_args: $("ajuste-jvm") ? $("ajuste-jvm").value : "",
    });
    S.activa = d.instancia;
    S.instancias = S.instancias.map((i) => (i.id === d.instancia.id ? d.instancia : i));
    pintarRail();
    pintarHero();
    aviso("guardado");
    await Promise.all([cargarMundos(), cargarServidores(), cargarMods(), cargarRecursos()]);
  } catch (e) { aviso(String(e.message), true); }
}

function ocultarCrash() {
  const caja = $("crash-caja");
  if (caja) caja.classList.add("oculto");
  const texto = $("crash-texto");
  if (texto) delete texto.dataset.causa;
}

function mostrarCrash(fase) {
  const caja = $("crash-caja");
  if (!caja) return;
  const codigo = fase && fase.codigo != null ? ` Código de salida: ${fase.codigo}.` : "";
  const texto = $("crash-texto");
  texto.textContent = `${fase.detalle || "El juego se cerró con un error."}${codigo} Podés abrir el registro para ver qué pasó.`;
  delete texto.dataset.causa;
  caja.classList.remove("oculto");
  if (typeof anotarCausaCrash === "function") anotarCausaCrash();
}

async function duplicarInstancia() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/duplicar", { id: S.activa.id });
    await recargarInstancias();
    if (d.instancia) await seleccionar(d.instancia.id);
    aviso("instancia duplicada");
  } catch (e) { aviso(String(e.message), true); }
}

async function exportarInstancia(formato = "zip") {
  if (!S.activa) { aviso("elegí una instancia", true); return; }
  try {
    const cuerpo = { id: S.activa.id };
    if (formato === "mrpack") cuerpo.formato = "mrpack";
    const d = await enviar("/api/instancias/exportar", cuerpo);
    if (formato === "mrpack") {
      aviso(`.mrpack exportado (${d.archivos || 0} mods, ${d.overrides || 0} archivos) · ${d.archivo || "listo"}`);
    } else {
      aviso(`exportada · ${d.archivo || "listo"}`);
    }
  } catch (e) { aviso(String(e.message), true); }
}

async function exportarMrpack() {
  return exportarInstancia("mrpack");
}

const PISTA_PACK = "Importá un .mrpack de Modrinth o un .zip con mods. Un zip de CurseForge que solo lista IDs no se puede bajar sin clave de API.";
let packZipPendiente = null;

async function subirPack(archivo, mc = "", cargador = "") {
  aviso("importando pack…");
  pintarEstadoTira({ fase: "descargando", detalle: archivo.name });
  try {
    const r = await fetch(
      `/api/modpacks/importar?nombre=${encodeURIComponent(archivo.name.replace(/\.(mrpack|zip)$/i, ""))}&mc=${encodeURIComponent(mc)}&cargador=${encodeURIComponent(cargador)}`,
      { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
    );
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
    await recargarInstancias();
    if (d.instancia) await seleccionar(d.instancia.id);
    aviso(`pack importado · ${d.instancia.nombre}`);
    mostrarDrawer("inicio");
    return true;
  } catch (err) {
    aviso(String(err.message), true);
    return false;
  } finally {
    pintarEstadoTira();
  }
}

function pintarPacksCatalogo() {
  const caja = $("lista-packs-catalogo");
  if (!caja) return;
  caja.innerHTML = "";
  const pista = $("pack-catalogo-pista");
  if (pista) pista.classList.toggle("oculto", (S.packsCatalogo || []).length > 0);
  (S.packsCatalogo || []).forEach((p) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(p.titulo)}</div>
        <div class="tarjeta-meta">${esc(p.autor || "")} · ${esc(p.descargas || 0)} descargas</div>
        <div class="pista">${esc(p.descripcion || "")}</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="instalar">Instalar pack</button></div>`;
    const boton = t.querySelector("button");
    boton.addEventListener("click", () => instalarPackCatalogo(p.slug || p.id, boton));
    caja.appendChild(t);
  });
}

async function buscarPacksCatalogo(evento) {
  if (evento) evento.preventDefault();
  const q = ($("pack-q") && $("pack-q").value) || "";
  const mc = ($("pack-busca-mc") && $("pack-busca-mc").value) || "";
  const cargador = ($("pack-busca-cargador") && $("pack-busca-cargador").value) || "";
  const estado = $("pack-busca-estado");
  if (estado) estado.textContent = "buscando packs…";
  try {
    const d = await pedir(
      `/api/modpacks/buscar?q=${encodeURIComponent(q)}&mc=${encodeURIComponent(mc)}&cargador=${encodeURIComponent(cargador)}`);
    S.packsCatalogo = d.resultados || [];
    pintarPacksCatalogo();
    if (estado) {
      estado.textContent = S.packsCatalogo.length
        ? `${S.packsCatalogo.length} packs encontrados`
        : "sin resultados en Modrinth con esos filtros";
    }
  } catch (e) {
    if (estado) estado.textContent = "";
    aviso(String(e.message), true);
  }
}

async function instalarPackCatalogo(slug, boton) {
  if (!slug) return;
  const mc = ($("pack-busca-mc") && $("pack-busca-mc").value.trim()) || "";
  const cargador = ($("pack-busca-cargador") && $("pack-busca-cargador").value) || "";
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Instalando…";
  }
  aviso(`instalando pack ${slug}…`);
  pintarEstadoTira({ fase: "descargando", detalle: slug });
  try {
    const d = await enviar("/api/modpacks/instalar", { slug, mc, cargador });
    await recargarInstancias();
    if (d.instancia) await seleccionar(d.instancia.id);
    aviso(`pack instalado · ${d.instancia.nombre}${d.version ? " " + d.version : ""}`);
    mostrarDrawer("inicio");
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Instalar pack";
    }
    pintarEstadoTira();
  }
}

async function importarPack(e) {
  const archivo = e.target.files && e.target.files[0];
  e.target.value = "";
  if (!archivo) return;
  const zipSuelto = archivo.name.toLowerCase().endsWith(".zip");
  if (zipSuelto) {
    packZipPendiente = archivo;
    $("pack-zip-campos").classList.remove("oculto");
    $("pack-pista").textContent = `Zip elegido: ${archivo.name}. Indicá la versión de Minecraft y el cargador, y pulsá "Importar zip".`;
    $("pack-mc").focus();
    return;
  }
  packZipPendiente = null;
  $("pack-zip-campos").classList.add("oculto");
  $("pack-pista").textContent = PISTA_PACK;
  await subirPack(archivo);
}

async function confirmarPackZip() {
  const archivo = packZipPendiente;
  if (!archivo) {
    aviso("elegí primero un archivo .zip", true);
    return;
  }
  const mc = ($("pack-mc").value || "").trim();
  if (!mc) {
    aviso("falta la versión de Minecraft (ej. 1.20.1)", true);
    $("pack-mc").focus();
    return;
  }
  const cargador = $("pack-cargador").value || "fabric";
  const boton = $("pack-confirmar");
  boton.disabled = true;
  boton.textContent = "Importando…";
  try {
    const ok = await subirPack(archivo, mc, cargador);
    if (ok) {
      packZipPendiente = null;
      $("pack-zip-campos").classList.add("oculto");
      $("pack-pista").textContent = PISTA_PACK;
      $("pack-mc").value = "";
    }
  } finally {
    boton.disabled = false;
    boton.textContent = "Importar zip";
  }
}

async function borrarInstancia() {
  if (!S.activa || !confirm(`¿Eliminar "${S.activa.nombre}"? La carpeta va a la papelera.`)) return;
  try {
    await enviar("/api/instancias/borrar", { id: S.activa.id });
    S.activa = null;
    pararSondeo();
    await recargarInstancias();
    if (S.activa) await seleccionar(S.activa.id);
    else {
      pintarHero();
      aviso("crea una instancia para empezar");
    }
  } catch (e) { aviso(String(e.message), true); }
}

function pintarRecursos() {
  const caja = $("lista-recursos");
  if (!caja) return;
  caja.innerHTML = "";
  const packs = S.recursos || [];
  const activos = packs.filter((p) => p.activo).length;
  if ($("recursos-estado")) {
    $("recursos-estado").textContent = packs.length
      ? `${activos} de ${packs.length} activos`
      : "sin packs";
  }
  packs.forEach((p) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    const tamano = p.tamano ? ` · ${(p.tamano / 1024 / 1024).toFixed(1)} MB` : "";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(p.nombre)}</div>
        <div class="tarjeta-meta">${p.activo ? "activo" : "apagado"} · ${esc(p.tipo)}${tamano}</div>
      </div>
      <div class="tarjeta-acciones">
        <button data-a="alternar">${p.activo ? "Desactivar" : "Activar"}</button>
      </div>`;
    t.querySelector("button").addEventListener("click", () => alternarRecurso(p));
    caja.appendChild(t);
  });
}

async function cargarRecursos() {
  if (!$("lista-recursos")) return;
  if (!S.activa) {
    S.recursos = [];
    pintarRecursos();
    return;
  }
  try {
    const d = await pedir(`/api/recursos?instancia=${encodeURIComponent(S.activa.id)}`);
    S.recursos = d.packs || [];
    pintarRecursos();
  } catch (e) {
    S.recursos = [];
    pintarRecursos();
  }
}

async function alternarRecurso(p) {
  if (!S.activa || !p) return;
  try {
    await enviar("/api/recursos/activar", {
      instancia: S.activa.id,
      archivo: p.archivo,
      activo: !p.activo,
    });
    await cargarRecursos();
    aviso(p.activo ? `resource pack ${p.nombre} desactivado` : `resource pack ${p.nombre} activado`);
  } catch (e) { aviso(String(e.message), true); }
}

function pintarBusquedaRecursos() {
  const caja = $("lista-recursos-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaRecursos || []).forEach((r) => {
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
    boton.addEventListener("click", () => instalarRecurso(r.slug || r.id, boton));
    caja.appendChild(t);
  });
}

async function buscarRecursos(evento) {
  if (evento) evento.preventDefault();
  if (!S.activa) return;
  const q = ($("recursos-q") && $("recursos-q").value) || "";
  const estado = $("recursos-busqueda-estado");
  if (estado) estado.textContent = "buscando…";
  try {
    const d = await pedir(
      `/api/recursos/buscar?instancia=${encodeURIComponent(S.activa.id)}&tipo=resourcepack&q=${encodeURIComponent(q)}`);
    S.busquedaRecursos = d.resultados || [];
    pintarBusquedaRecursos();
    if (estado) {
      estado.textContent = S.busquedaRecursos.length
        ? `${S.busquedaRecursos.length} resultados`
        : "sin resultados en Modrinth";
    }
  } catch (e) {
    if (estado) estado.textContent = "";
    aviso(String(e.message), true);
  }
}

async function instalarRecurso(slug, boton) {
  if (!S.activa || !slug) return;
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Instalando…";
  }
  try {
    const d = await enviar("/api/recursos/instalar", {
      instancia: S.activa.id, slug, tipo: "resourcepack",
    });
    S.recursos = d.packs || [];
    pintarRecursos();
    aviso(`resource pack instalado · ${d.archivo || slug}`);
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Instalar";
    }
  }
}

async function alternarShaders(evento) {
  if (!S.activa) return;
  const caja = evento.target;
  const activo = caja.checked;
  caja.disabled = true;
  $("shaders-estado").textContent = activo ? "instalando…" : "apagando…";
  try {
    const d = await enviar("/api/shaders", { instancia: S.activa.id, activo });
    const estado = { ...S.activa, shaders: d.activo };
    S.activa = estado;
    S.instancias = S.instancias.map((i) => (i.id === estado.id ? estado : i));
    caja.checked = d.activo;
    S.shaders = d;
    pintarShaders();
    $("shaders-estado").textContent = d.activo ? "activados" : "apagados";
    $("shaders-pista").textContent = d.activo && d.pack
      ? `Complementary Reimagined · ${d.pack}`
      : "Complementary Reimagined · realismo · se descarga la primera vez";
    aviso(d.activo ? "shaders activados · reiniciá el juego si estaba abierto"
                   : "shaders apagados");
  } catch (e) {
    caja.checked = !activo;
    $("shaders-estado").textContent = activo ? "apagados" : "activados";
    aviso(String(e.message), true);
  } finally {
    caja.disabled = false;
  }
}

async function reinstalarCargador() {
  if (!S.activa) return;
  const i = S.activa;
  const cargador = String(i.cargador || "").toLowerCase();
  if (!cargador || cargador === "vanilla") return;
  const boton = $("ajuste-cargador");
  boton.disabled = true;
  boton.textContent = "Instalando…";
  try {
    await enviar("/api/instancias/cargador", { id: i.id });
    const res = await esperarFase(`cargador-${i.id}`, (f) => { boton.textContent = f.detalle || "Instalando…"; });
    if (res.fase !== "listo") throw new Error(res.detalle || "no se pudo instalar el cargador");
    aviso(`${NOMBRE_CARGADOR[cargador] || cargador} listo`);
  } catch (e) {
    aviso(String(e.message).toUpperCase(), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Reinstalar cargador";
  }
}

async function cargarGpu(forzar = false) {
  if (!S.activa) return;
  const sel = $("ajuste-gpu");
  const boton = $("gpu-detectar");
  if (forzar) {
    boton.disabled = true;
    boton.textContent = "Buscando…";
  }
  try {
    const d = await pedir(`/api/gpu?instancia=${encodeURIComponent(S.activa.id)}`);
    S.gpus = d.gpus || [];
    sel.innerHTML = "";
    const auto = document.createElement("option");
    auto.value = "";
    auto.textContent = "automático · decide Windows";
    sel.appendChild(auto);
    S.gpus.forEach((g) => {
      const o = document.createElement("option");
      o.value = g.id;
      const vram = g.vram_gb ? ` · ${g.vram_gb} GB` : "";
      o.textContent = `${g.nombre}${vram}`;
      sel.appendChild(o);
    });
    const preferido = d.preferido || "";
    if (preferido && S.gpus.some((g) => g.id === preferido)) sel.value = preferido;
    else sel.value = "";
    $("gpu-actual").textContent = preferido
      ? (S.gpus.find((g) => g.id === preferido)?.tipo || "elegida")
      : "automático";
    $("gpu-pista").textContent = d.resumen || (d.ok === false ? d.motivo : "no se detectaron gráficas");
  } catch (e) {
    sel.innerHTML = '<option value="">automático · decide Windows</option>';
    $("gpu-actual").textContent = "automático";
    $("gpu-pista").textContent = "no se pudo leer las gráficas";
    if (forzar) aviso(String(e.message), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Detectar";
  }
}

async function guardarGpu() {
  if (!S.activa) return;
  const sel = $("ajuste-gpu");
  const gpu = sel.value;
  sel.disabled = true;
  $("gpu-pista").textContent = "aplicando…";
  try {
    const d = await enviar("/api/gpu", { instancia: S.activa.id, gpu });
    const nombre = gpu ? (S.gpus.find((g) => g.id === gpu)?.nombre || gpu) : "";
    $("gpu-actual").textContent = gpu ? (S.gpus.find((g) => g.id === gpu)?.tipo || "elegida") : "automático";
    $("gpu-pista").textContent = d.resumen || "";
    aviso(gpu ? `${nombre} · reiniciá el juego si estaba abierto` : "gráficos en automático");
  } catch (e) {
    aviso(String(e.message), true);
    await cargarGpu();
  } finally {
    sel.disabled = false;
  }
}

async function validarVersionAjuste() {
  const version = $("ajuste-version").value.trim();
  if (!version) return;
  try {
    const d = await pedir(`/api/versiones?buscar=${encodeURIComponent(version)}`);
    const exacta = (d.versiones || []).find((v) => v.id === version);
    aviso(exacta ? `versión válida · Java ${exacta.java}` : "esa versión no existe", !exacta);
  } catch (e) { aviso(String(e.message), true); }
}

// ------------------------------------------------------------------ fondo
function aplicarFondo(f) {
  const caja = $("fondo");
  if (!caja) return;
  const viejo = document.getElementById("fondo-video");
  if (viejo) viejo.remove();
  caja.style.backgroundImage = "";
  document.body.classList.remove("fondo-propio", "fondo-oscuro");
  if (!f || !f.tipo || !f.existe) return;  // queda el de fábrica del CSS
  document.body.classList.add("fondo-propio");

  const url = `/api/fondo/archivo?v=${encodeURIComponent(f.archivo || "")}`;
  if (f.tipo === "video") {
    const v = document.createElement("video");
    v.id = "fondo-video";
    v.src = url;
    v.muted = true;
    v.loop = true;
    v.autoplay = true;
    v.playsInline = true;
    v.setAttribute("aria-hidden", "true");
    caja.appendChild(v);
    const arrancar = () => {
      v.play().catch(() => {});
      medirFondo(() => v);
    };
    v.addEventListener("canplay", arrancar, { once: true });
    arrancar();
  } else {
    caja.style.backgroundImage = `url("${url}")`;
    const img = new Image();
    img.onload = () => medirFondo(() => img);
    img.onerror = () => {};
    img.src = url;
  }
}

// Mide el brillo del fondo y marca body.fondo-oscuro: sobre fondos oscuros el
// hero invierte a tinta papel y las piezas de vidrio ganan cuerpo. Pesa más la
// zona donde vive el texto que el promedio de toda la imagen.
function medirFondo(origen) {
  try {
    const lienzo = document.createElement("canvas");
    lienzo.width = lienzo.height = 32;
    const ctx = lienzo.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(origen(), 0, 0, 32, 32);
    const datos = ctx.getImageData(0, 0, 32, 32).data;
    let total = 0;
    let zona = 0;
    let nZona = 0;
    for (let i = 0; i < datos.length; i += 4) {
      const n = i / 4;
      const x = n % 32;
      const y = Math.floor(n / 32);
      const luz = 0.2126 * datos[i] + 0.7152 * datos[i + 1] + 0.0722 * datos[i + 2];
      total += luz;
      if (x >= 9 && x <= 24 && y >= 9 && y <= 23) { zona += luz; nZona += 1; }
    }
    const media = total / (datos.length / 4);
    const mediaZona = nZona ? zona / nZona : media;
    document.body.classList.toggle("fondo-oscuro", mediaZona * 0.68 + media * 0.32 < 132);
  } catch {
    /* imagen que el navegador no deja leer: se queda con el vidrio claro */
  }
}

function pintarFondo(f) {
  const pista = $("fondo-pista");
  if (!pista) return;
  if (f && f.tipo && f.existe) {
    pista.textContent = `${f.tipo === "video" ? "vídeo" : "imagen"} · ${f.nombre || f.archivo}`;
  } else if (f && f.archivo) {
    pista.textContent = "el archivo ya no está · elegí otro";
  } else {
    pista.textContent = "sin fondo propio · se usa el de fábrica";
  }
}

async function elegirFondo() {
  const boton = $("fondo-elegir");
  boton.disabled = true;
  boton.textContent = "Eligiendo…";
  try {
    const d = await enviar("/api/fondo/elegir", {});
    if (d.cancelado) return;
    pintarFondo(d);
    aplicarFondo(d);
    aviso(d.tipo === "video" ? "fondo de vídeo listo" : "fondo listo");
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Elegir imagen o vídeo";
  }
}

async function quitarFondo() {
  try {
    const d = await enviar("/api/fondo/quitar", {});
    pintarFondo(d);
    aplicarFondo(d);
    aviso("fondo de fábrica");
  } catch (e) { aviso(String(e.message), true); }
}

function valorOscuridad(valor) {
  const n = Number(valor);
  return Number.isFinite(n) ? Math.max(0, Math.min(100, Math.round(n))) : 0;
}

function aplicarOscuridadFondo(valor) {
  const n = valorOscuridad(valor);
  const capa = $("fondo-oscuro");
  if (capa) capa.style.opacity = String((n / 100) * 0.88);
  const mando = $("fondo-oscuro-mando");
  if (mando && valorOscuridad(mando.value) !== n) mando.value = String(n);
  const etiqueta = $("fondo-oscuro-valor");
  if (etiqueta) etiqueta.textContent = `${n}%`;
}

let esperaOscuridad = null;
async function guardarOscuridadFondo() {
  clearTimeout(esperaOscuridad);
  const valor = valorOscuridad($("fondo-oscuro-mando").value);
  try {
    const d = await enviar("/api/ajustes", { oscurecer_fondo: valor });
    S.ajustes = d.ajustes;
  } catch (e) { aviso(String(e.message), true); }
}
