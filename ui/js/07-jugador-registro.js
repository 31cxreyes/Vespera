// Vespera - avatar del jugador y registro del juego.
// ------------------------------------------------------------------ jugador
function pintarAvatarJugador(valor) {
  const avatar = $("jugador-avatar");
  if (!avatar) return;
  const nombre = String(valor || "").trim();
  avatar.textContent = (nombre ? nombre[0] : "?").toUpperCase();
}

// ------------------------------------------------------------------ registro
function nivelDe(linea) {
  if (/\/ERROR\]/.test(linea) || /\/FATAL\]/.test(linea)) return "ln-error";
  if (/\/WARN\]/.test(linea)) return "ln-warn";
  if (/\/INFO\]/.test(linea)) return "ln-info";
  return "";
}

function pintarLog() {
  const caja = $("caja-log");
  const filtro = ($("log-filtro").value || "").trim().toLowerCase();
  const lineas = filtro
    ? S.logLineas.filter((l) => l.toLowerCase().includes(filtro))
    : S.logLineas;
  const alFinal = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 40;
  caja.textContent = "";
  if (!lineas.length) {
    const sp = document.createElement("span");
    sp.className = "ln";
    sp.textContent = S.logLineas.length
      ? "ninguna línea coincide con el filtro"
      : (S.activa ? "todavía no hay registro · jugá y volvé a mirar" : "elegí una instancia para ver su registro");
    caja.appendChild(sp);
    return;
  }
  const trozo = document.createDocumentFragment();
  lineas.forEach((texto) => {
    const sp = document.createElement("span");
    sp.className = `ln ${nivelDe(texto)}`.trim();
    sp.textContent = texto || " ";
    trozo.appendChild(sp);
  });
  caja.appendChild(trozo);
  if (alFinal) caja.scrollTop = caja.scrollHeight;
}

function pintarDiagnostico(diag) {
  const caja = $("log-diagnostico");
  if (!caja) return;
  caja.textContent = "";
  const causa = diag && diag.causa_probable;
  if (!causa) {
    caja.classList.add("oculto");
    caja.classList.remove("diagnostico-error", "diagnostico-aviso");
    return;
  }
  caja.classList.remove("oculto", "diagnostico-error", "diagnostico-aviso");
  caja.classList.add(causa.gravedad === "aviso" ? "diagnostico-aviso" : "diagnostico-error");
  const titulo = document.createElement("p");
  titulo.className = "diagnostico-titulo";
  titulo.textContent = `Causa probable: ${causa.titulo || "error detectado"}`;
  caja.appendChild(titulo);
  if (causa.detalle) {
    const detalle = document.createElement("p");
    detalle.className = "diagnostico-detalle";
    detalle.textContent = causa.detalle;
    caja.appendChild(detalle);
  }
  if (causa.sugerencia) {
    const sugerencia = document.createElement("p");
    sugerencia.className = "diagnostico-sugerencia";
    sugerencia.textContent = causa.sugerencia;
    caja.appendChild(sugerencia);
  }
  const otros = (diag.hallazgos || []).filter((h) => h.id !== causa.id);
  if (otros.length) {
    const lista = document.createElement("ul");
    lista.className = "diagnostico-lista";
    otros.slice(0, 5).forEach((h) => {
      const item = document.createElement("li");
      item.textContent = `${h.titulo}${h.detalle ? `: ${h.detalle}` : ""}`;
      lista.appendChild(item);
    });
    caja.appendChild(lista);
  }
}

async function anotarCausaCrash() {
  if (!S.activa) return;
  const texto = $("crash-texto");
  if (!texto || texto.dataset.causa) return;
  for (const fuente of ["juego", "arranque"]) {
    try {
      const d = await pedir(
        `/api/log?instancia=${encodeURIComponent(S.activa.id)}&fuente=${fuente}&lineas=5`);
      const causa = d.diagnostico && d.diagnostico.causa_probable;
      if (causa) {
        texto.textContent += ` Causa probable: ${causa.titulo}. ${causa.sugerencia || ""}`.trim();
        texto.dataset.causa = "1";
        pintarDiagnostico(d.diagnostico);
        return;
      }
    } catch (e) {
      // sin log legible: se queda el mensaje generico del crash
    }
  }
}

async function cargarLog(silencioso = false) {
  if (!S.activa) { pintarLog(); pintarDiagnostico(null); return; }
  const fuente = $("log-fuente").value;
  try {
    const d = await pedir(
      `/api/log?instancia=${encodeURIComponent(S.activa.id)}&fuente=${fuente}&lineas=400`);
    S.logLineas = d.lineas || [];
    $("log-resumen").textContent = d.resumen || "registro";
    pintarDiagnostico(d.diagnostico);
    pintarLog();
  } catch (e) {
    if (!silencioso) aviso(String(e.message), true);
  }
}

function pararRelojLog() {
  if (S.relojLog) {
    clearInterval(S.relojLog);
    S.relojLog = null;
  }
}

function arrancarRelojLog() {
  pararRelojLog();
  if (!$("log-auto").checked) return;
  S.relojLog = setInterval(() => {
    if (S.activa && S.vista === "registro") cargarLog(true);
  }, 3000);
}
