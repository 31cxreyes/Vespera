// Vespera - actualizacion en lote de los mods pendientes.

async function actualizarTodosMods() {
  if (!S.activa) return;
  const idInst = S.activa.id;
  const pendientes = (S.actualizacionesMods || []).slice();
  const boton = $("mods-actualizar-todo");
  if (!pendientes.length || !boton || boton.disabled) return;
  boton.disabled = true;
  let hechos = 0;
  let fallos = 0;
  try {
    for (let i = 0; i < pendientes.length; i += 1) {
      if (!S.activa || S.activa.id !== idInst) break;
      boton.textContent = `Actualizando ${i + 1}/${pendientes.length}`;
      const ok = await actualizarMod(pendientes[i], null, idInst, { recargar: false });
      if (ok) hechos += 1;
      else fallos += 1;
    }
  } finally {
    boton.disabled = false;
    boton.textContent = "Actualizar todo";
    if (S.activa && S.activa.id === idInst) await cargarActualizacionesMods(true);
  }
  if (fallos) aviso(`${hechos} actualizado${hechos === 1 ? "" : "s"} · ${fallos} con error`, true);
  else if (hechos) aviso(`${hechos} mod${hechos === 1 ? "" : "s"} actualizado${hechos === 1 ? "" : "s"}`);
}
