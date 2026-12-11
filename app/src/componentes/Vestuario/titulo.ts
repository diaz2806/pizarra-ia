import type { Alerta } from '../../api'
import { nombreSeleccion } from '../../estilos/selecciones'

/**
 * El título de una alerta en español: el Observador escribe la selección como en Gold
 * (`Spain`) y los decimales con punto. Los goles añaden quién marcó.
 */
export function tituloAlerta(alerta: Alerta): string {
  const texto = alerta.descripcion
    .replaceAll(alerta.seleccion, nombreSeleccion(alerta.seleccion))
    .replace(/(\d)\.(\d)/g, '$1,$2')
  const { jugador, autogol } = alerta.datos
  return alerta.tipo === 'gol' && !autogol && typeof jugador === 'string'
    ? `${texto}: ${jugador}`
    : texto
}
