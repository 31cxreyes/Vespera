// Vespera - badges de actualizaciones de mods y barra fina de nueva version.
const CLAVE_VERSION_DESCARTADA = "vespera.actualizador.version-descartada";

function leerVersionDescartada() {
  try {
    if (typeof localStorage === "undefined") return "";
    return localStorage.getItem(CLAVE_VERSION_DESCARTADA) || "";
  } catch { return ""; }
}

function descartarVersion(version) {
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.setItem(CLAVE_VERSION_DESCARTADA, String(version || ""));
  } catch { /* almacenamiento bloqueado: el aviso vuelve a mostrarse */ }
}

function descartarVersionActual() {
  const d = typeof AZ !== "undefined" ? AZ.datos : null;
  if (!d) return;
  descartarVersion(d.ultima || "");
  pintarBarraNuevaVersion();
}

function pintarBadgesMods() {
  const n = (S.actualizacionesMods || []).length;
  const item = document.querySelector('.sb-item[data-vista="mods"]');
  if (item) {
    const badge = item.querySelector(".sb-badge");
    if (badge) {
      badge.textContent = n > 99 ? "99+" : String(n);
      badge.classList.toggle("oculto", n === 0);
    }
    item.classList.toggle("sb-item-con-badge", n > 0);
    item.setAttribute(
      "aria-label",
      n ? `Mods, ${n} actualizaci${n === 1 ? "ón" : "ones"} disponible${n === 1 ? "" : "s"}` : "Mods",
    );
  }
  const chip = $("hero-mods-actualizaciones");
  if (chip) {
    chip.classList.toggle("oculto", n === 0);
    chip.textContent = n
      ? `${n} actualizaci${n === 1 ? "ón" : "ones"} de mods pendiente${n === 1 ? "" : "s"}`
      : "";
  }
}

function versionNuevaDisponible() {
  const d = typeof AZ !== "undefined" ? AZ.datos : null;
  if (!d || !d.disponible) return "";
  const nueva = String(d.ultima || "").trim();
  if (!nueva) return "";
  const actual = String(d.actual || (typeof S !== "undefined" ? S.version : "") || "0.2.0").trim();
  const normal = (v) => v.replace(/^v/i, "");
  if (normal(nueva) === normal(actual)) return "";
  if (leerVersionDescartada() === nueva) return "";
  return nueva;
}

function pintarBarraNuevaVersion() {
  const barra = $("barra-nueva-version");
  if (!barra) return;
  const nueva = versionNuevaDisponible();
  const visible = Boolean(nueva);
  const estabaVisible = !barra.hidden;
  barra.hidden = !visible;
  document.body.classList.toggle("con-barra-version", visible);
  barra.dataset.version = nueva;
  const texto = $("barra-nueva-version-texto");
  if (!visible) return;
  const d = typeof AZ !== "undefined" ? AZ.datos : null;
  const actual = S.version || "0.2.0";
  const peso = d && d.instalador && d.instalador.tamano ? ` · instalador ${mbActualizador(d.instalador.tamano)}` : "";
  if (texto) texto.textContent = `Nueva versión ${nueva} disponible · tenés ${actual}${peso}`;
  if (!estabaVisible && typeof cerrarMenuInstancia === "function") cerrarMenuInstancia(false);
}

function conectarBarraNuevaVersion() {
  const ver = $("barra-nueva-version-ver");
  if (ver) {
    ver.addEventListener("click", () => {
      mostrarDrawer("ajustes");
      mostrarSeccionAjustes("cuenta", true);
      const bloque = $("actualizador-bloque");
      if (bloque) bloque.scrollIntoView({ block: "center" });
    });
  }
  const cerrar = $("barra-nueva-version-cerrar");
  if (cerrar) cerrar.addEventListener("click", descartarVersionActual);
  pintarBarraNuevaVersion();
}

// Para las capturas visuales: sin version descartada guardada ni barra visible.
function reiniciarBarraNuevaVersion() {
  try {
    if (typeof localStorage !== "undefined") localStorage.removeItem(CLAVE_VERSION_DESCARTADA);
  } catch { /* nada */ }
  pintarBarraNuevaVersion();
}
