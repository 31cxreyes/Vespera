// Vespera - telefono en la red local: estado, alta, enlace de un solo uso, QR y lista.

const TELEFONO_UI = { copiadoTimer: null };

function telefonoFechaLegible(iso) {
  if (!iso) return "sin fecha";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).replace("T", " ").replace("Z", " UTC");
  try {
    return d.toLocaleString("es-AR", {
      day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit",
    });
  } catch (e) {
    return `${d.toISOString().slice(0, 16).replace("T", " ")} UTC`;
  }
}

function telefonoPuedeCrear() {
  return Boolean(S.telefonoInfo && S.telefonoInfo.modo_red && !S.telefonoError);
}

function telefonoPuedeRevocar() {
  return Boolean(S.telefonoInfo && !S.telefonoError);
}

function pintarEstadoTelefono() {
  const caja = $("telefono-estado-caja");
  const titulo = $("telefono-estado");
  const meta = $("telefono-estado-detalle");
  const punto = $("telefono-estado-punto");
  if (!caja || !titulo || !meta) return;
  const info = S.telefonoInfo;
  const error = S.telefonoError;
  const lista = S.telefonos || [];
  let estado = "cargando";
  let texto = "Comprobando la red local…";
  let detalle = "Consultando el estado del servidor…";
  if (error) {
    estado = "error";
    texto = error.titulo;
    detalle = error.detalle;
  } else if (info) {
    if (info.modo_red) {
      estado = "red";
      const esquema = info.https ? "https" : "http";
      const n = lista.length;
      const donde = info.ip ? `${esquema}://${info.ip}:${info.puerto || ""}` : `${esquema} · sin IP de red detectada`;
      texto = info.https ? "Red local activa (HTTPS)" : "Red local activa";
      detalle = `${donde} · ${n} ${n === 1 ? "teléfono" : "teléfonos"}`;
    } else {
      estado = "local";
      texto = "Solo en esta PC";
      detalle = `El servidor escucha solo en 127.0.0.1${info.puerto ? `:${info.puerto}` : ""}: desde el teléfono no se puede entrar todavía.`;
    }
  }
  caja.dataset.estado = estado;
  if (punto) {
    punto.classList.toggle("vivo", estado === "red");
    punto.classList.toggle("muerto", estado !== "red");
  }
  titulo.textContent = texto;
  meta.textContent = detalle;

  const aviso = $("telefono-aviso");
  if (aviso) {
    let textoAviso = "";
    if (info && info.aviso) {
      textoAviso = info.aviso;
      if (!info.https) {
        textoAviso += " Usalo solo en una red Wi‑Fi de confianza y nunca abras el puerto a internet.";
      }
    }
    aviso.textContent = textoAviso;
    aviso.classList.toggle("oculto", !textoAviso);
    aviso.classList.toggle("aviso-http", Boolean(info && !info.https && textoAviso));
    aviso.classList.toggle("aviso-tls", Boolean(info && info.https && textoAviso));
  }

  const paso1 = $("telefono-paso-1-texto");
  if (paso1) {
    if (error) {
      paso1.textContent = "Abrí escritorio\\servidor-telefono.bat (o escritorio\\servidor-telefono-https.bat para HTTPS autofirmado, o ejecutá python servidor.py --host 0.0.0.0 desde la carpeta del launcher) y dejá esa ventana abierta.";
    } else if (info && info.modo_red) {
      const esquema = info.https ? "https" : "http";
      const donde = info.ip ? `${esquema}://${info.ip}:${info.puerto || ""}` : "la red local";
      paso1.textContent = `La red local ya está activa en ${donde}. Dejá el servidor corriendo mientras usás el teléfono: si lo cerrás, el teléfono deja de entrar.`;
    } else {
      paso1.textContent = "Ahora mismo el servidor escucha solo en esta PC (127.0.0.1). Cerrá este servidor y abrí escritorio\\servidor-telefono.bat (o escritorio\\servidor-telefono-https.bat para HTTPS autofirmado), o ejecutá python servidor.py --host 0.0.0.0 desde la carpeta del launcher. Dejá esa ventana abierta.";
    }
  }

  const puedeCrear = telefonoPuedeCrear();
  const entrada = $("telefono-nombre");
  const crear = $("telefono-crear");
  if (entrada) entrada.disabled = !puedeCrear;
  if (crear) crear.disabled = !puedeCrear;
  const pista = $("telefono-alta-pista");
  if (pista) {
    if (error) pista.textContent = "No se pueden administrar teléfonos desde acá. En la PC, abrí Ajustes → Teléfono.";
    else if (info && !info.modo_red) pista.textContent = "Primero activá la red local (paso 1) en la PC: recién ahí el enlace puede funcionar en el teléfono.";
    else pista.textContent = "Cada teléfono recibe su propio enlace. Se muestra una sola vez: guardalo o pasalo al teléfono en el momento.";
  }
}

function pintarListaTelefonos() {
  const caja = $("lista-telefonos");
  const cuenta = $("telefono-cuenta");
  if (!caja) return;
  const lista = S.telefonos || [];
  const info = S.telefonoInfo;
  const error = S.telefonoError;
  if (cuenta) {
    cuenta.textContent = error ? "" : `${lista.length} ${lista.length === 1 ? "registrado" : "registrados"}`;
  }
  caja.textContent = "";
  if (error) {
    const vacio = document.createElement("p");
    vacio.className = "pista telefono-vacio";
    vacio.textContent = error.detalle;
    caja.appendChild(vacio);
    return;
  }
  if (!lista.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista telefono-vacio";
    vacio.textContent = info && info.modo_red
      ? "Todavía no hay teléfonos registrados. Ponele un nombre al tuyo y tocá «Agregar teléfono»."
      : "Todavía no hay teléfonos registrados. Activá la red local (paso 1) para poder agregar uno.";
    caja.appendChild(vacio);
    return;
  }
  const puedeRotar = telefonoPuedeCrear();
  const puedeRevocar = telefonoPuedeRevocar();
  lista.forEach((d) => {
    const nombreTxt = d.nombre || "Teléfono sin nombre";
    const t = document.createElement("div");
    t.className = "telefono-item";
    const ficha = document.createElement("div");
    ficha.className = "telefono-item-info";
    const nombre = document.createElement("div");
    nombre.className = "telefono-item-nombre";
    nombre.textContent = nombreTxt;
    const meta = document.createElement("div");
    meta.className = "telefono-item-meta";
    const activo = document.createElement("span");
    activo.className = "telefono-item-estado";
    activo.textContent = "Activo";
    meta.append(activo, document.createTextNode(` · Registrado el ${telefonoFechaLegible(d.creado)} · ID ${d.id}`));
    ficha.append(nombre, meta);
    const acciones = document.createElement("div");
    acciones.className = "telefono-item-acciones";
    const rotar = document.createElement("button");
    rotar.type = "button";
    rotar.className = "mini";
    rotar.dataset.a = "rotar";
    rotar.textContent = "Renovar enlace";
    rotar.disabled = !puedeRotar;
    rotar.setAttribute("aria-label", `Renovar enlace de ${nombreTxt}`);
    rotar.addEventListener("click", () => rotarTelefono(d.id));
    const revocar = document.createElement("button");
    revocar.type = "button";
    revocar.className = "mini peligro";
    revocar.dataset.a = "revocar";
    revocar.textContent = "Revocar acceso";
    revocar.disabled = !puedeRevocar;
    revocar.setAttribute("aria-label", `Revocar acceso de ${nombreTxt}`);
    revocar.addEventListener("click", () => revocarTelefono(d));
    acciones.append(rotar, revocar);
    t.append(ficha, acciones);
    caja.appendChild(t);
  });
}

function pintarTelefonos() {
  if (!$("lista-telefonos") || !$("telefono-estado")) return;
  pintarEstadoTelefono();
  pintarListaTelefonos();
}

async function cargarTelefonos() {
  if (!$("lista-telefonos")) return;
  if (!S.telefonoInfo && !S.telefonoError) pintarTelefonos();
  try {
    const d = await pedir("/api/telefono");
    S.telefonoInfo = d;
    S.telefonos = d.dispositivos || [];
    S.telefonoError = null;
  } catch (e) {
    const texto = String((e && e.message) || e || "");
    S.telefonoInfo = null;
    S.telefonos = [];
    if (/403|solo la pc|solo la clave principal|administrar telefonos|prohibid/i.test(texto)) {
      S.telefonoError = {
        titulo: "Solo con la clave principal",
        detalle: "Este teléfono no puede administrar otros teléfonos. Abrí Ajustes → Teléfono en la PC (con la clave principal) para agregar, renovar o revocar accesos.",
      };
    } else {
      S.telefonoError = {
        titulo: "No se pudo consultar el teléfono",
        detalle: "El servidor no respondió lo esperado. Revisá que siga corriendo y volvé a abrir esta sección.",
      };
    }
  }
  pintarTelefonos();
}

function limpiarPortapapelesTelefono() {
  clearTimeout(TELEFONO_UI.copiadoTimer);
  TELEFONO_UI.copiadoTimer = null;
  const copiado = $("telefono-copiado");
  const boton = $("telefono-copiar");
  if (copiado) copiado.textContent = "";
  if (boton) boton.textContent = "Copiar enlace";
}

function limpiarQrTelefono() {
  const lienzo = $("telefono-qr-lienzo");
  const caja = $("telefono-qr");
  if (lienzo) lienzo.textContent = "";
  if (caja) caja.classList.add("oculto");
}

function ocultarEnlaceTelefono() {
  const caja = $("telefono-enlace-caja");
  const campo = $("telefono-enlace");
  if (campo) campo.value = "";
  if (caja) caja.classList.add("oculto");
  limpiarQrTelefono();
  limpiarPortapapelesTelefono();
}

function pintarQrTelefono(enlace) {
  const caja = $("telefono-qr");
  const lienzo = $("telefono-qr-lienzo");
  if (!caja || !lienzo) return;
  lienzo.textContent = "";
  if (!enlace || typeof QRCode !== "function") {
    caja.classList.add("oculto");
    return;
  }
  try {
    const qr = new QRCode({
      content: enlace,
      padding: 2,
      width: 168,
      height: 168,
      color: "#14101c",
      background: "#ffffff",
      ecl: "M",
      join: true,
    });
    const doc = new DOMParser().parseFromString(qr.svg(), "image/svg+xml");
    const raiz = doc.documentElement;
    if (!raiz || raiz.nodeName.toLowerCase() !== "svg"
        || doc.querySelector("parsererror, script, foreignObject, image, use, a")) {
      caja.classList.add("oculto");
      return;
    }
    const importado = document.importNode(raiz, true);
    importado.setAttribute("role", "presentation");
    importado.setAttribute("focusable", "false");
    importado.removeAttribute("width");
    importado.removeAttribute("height");
    lienzo.appendChild(importado);
    caja.classList.remove("oculto");
  } catch (e) {
    lienzo.textContent = "";
    caja.classList.add("oculto");
  }
}

function mostrarEnlaceTelefono(enlace) {
  const caja = $("telefono-enlace-caja");
  const campo = $("telefono-enlace");
  if (!caja || !campo) return;
  const texto = String(enlace || "").trim();
  if (!texto) {
    ocultarEnlaceTelefono();
    return;
  }
  limpiarPortapapelesTelefono();
  campo.value = texto;
  caja.classList.remove("oculto");
  pintarQrTelefono(texto);
  if (typeof caja.scrollIntoView === "function") caja.scrollIntoView({ block: "nearest" });
}

function copiarConSeleccionTelefono(campo) {
  try {
    campo.focus();
    campo.select();
    if (typeof campo.setSelectionRange === "function") campo.setSelectionRange(0, campo.value.length);
    return Boolean(document.execCommand && document.execCommand("copy"));
  } catch (e) {
    return false;
  }
}

async function copiarEnlaceTelefono() {
  const campo = $("telefono-enlace");
  if (!campo || !campo.value) return;
  let ok = false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(campo.value);
      ok = true;
    }
  } catch (e) {
    ok = false;
  }
  if (!ok) ok = copiarConSeleccionTelefono(campo);
  const copiado = $("telefono-copiado");
  const boton = $("telefono-copiar");
  clearTimeout(TELEFONO_UI.copiadoTimer);
  if (copiado) {
    copiado.textContent = ok ? "Copiado" : "No se pudo copiar: el enlace quedó seleccionado, copialo a mano.";
  }
  if (boton) boton.textContent = ok ? "Copiado" : "Copiar enlace";
  if (ok) {
    TELEFONO_UI.copiadoTimer = setTimeout(() => {
      const texto = $("telefono-copiado");
      const b = $("telefono-copiar");
      if (texto) texto.textContent = "";
      if (b) b.textContent = "Copiar enlace";
    }, 1500);
  } else {
    campo.focus();
    campo.select();
  }
}

async function crearTelefono() {
  const entrada = $("telefono-nombre");
  const boton = $("telefono-crear");
  if (!telefonoPuedeCrear()) {
    const pista = $("telefono-alta-pista");
    if (pista) pista.textContent = "Primero activá la red local (paso 1): recién ahí el enlace puede funcionar en el teléfono.";
    return;
  }
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Agregando…";
  }
  try {
    const d = await enviar("/api/telefono/dispositivos", {
      nombre: (entrada && entrada.value.trim()) || "",
    });
    if (entrada) entrada.value = "";
    await cargarTelefonos();
    mostrarEnlaceTelefono(d.dispositivo && d.dispositivo.enlace);
    if (!d.dispositivo || !d.dispositivo.enlace) {
      const pista = $("telefono-alta-pista");
      if (pista) pista.textContent = "El teléfono quedó registrado, pero no se pudo armar el enlace: revisá que la PC tenga IP en la red local (Wi‑Fi).";
    }
    aviso("teléfono agregado · copiá el enlace ahora, no se vuelve a mostrar");
  } catch (e) { aviso(String(e.message), true); }
  finally {
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Agregar teléfono";
    }
    pintarEstadoTelefono();
  }
}

async function rotarTelefono(id) {
  try {
    const d = await enviar("/api/telefono/dispositivos/rotar", { id });
    await cargarTelefonos();
    mostrarEnlaceTelefono(d.dispositivo && d.dispositivo.enlace);
    aviso("enlace renovado · el anterior ya no sirve");
  } catch (e) { aviso(String(e.message), true); }
}

async function revocarTelefono(dispositivo) {
  if (!dispositivo) return;
  try {
    await enviar("/api/telefono/dispositivos/revocar", { id: dispositivo.id });
    ocultarEnlaceTelefono();
    await cargarTelefonos();
    aviso(`acceso revocado para ${dispositivo.nombre}`);
  } catch (e) { aviso(String(e.message), true); }
}
