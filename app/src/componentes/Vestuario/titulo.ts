import type { Alerta, DatosAmenazaSostenida, TipoAlerta } from '../../api'
import { nombreSeleccion } from '../../estilos/selecciones'

const AMENAZA: TipoAlerta = 'amenaza_sostenida'

/** ¿Los `datos` de una alerta tienen la forma de `amenaza_sostenida` (ADR 0008)? */
export function sonDatosAmenaza(datos: Record<string, unknown>): datos is Record<string, unknown> & DatosAmenazaSostenida {
  return (
    typeof datos.xt === 'number' &&
    typeof datos.desde_minuto === 'number' &&
    typeof datos.hasta_minuto === 'number' &&
    typeof datos.acciones === 'number'
  )
}

const decimales = (n: number) => n.toFixed(2).replace('.', ',')

/**
 * El título de una alerta en español: el Observador escribe la selección como en Gold
 * (`Spain`) y los decimales con punto. Los goles añaden quién marcó, y
 * `amenaza_sostenida` se escribe con los números de `datos`.
 */
export function tituloAlerta(alerta: Alerta): string {
  const { datos } = alerta
  if (alerta.tipo === AMENAZA && sonDatosAmenaza(datos)) {
    // Una resta de los minutos que ya trae el Observador, no una métrica nueva.
    const minutos = Math.max(1, datos.hasta_minuto - datos.desde_minuto)
    return (
      `${nombreSeleccion(alerta.seleccion)} lleva ${minutos} ${minutos === 1 ? 'minuto' : 'minutos'} amenazando: ` +
      `${decimales(datos.xt)} de xT en ${datos.acciones} ${datos.acciones === 1 ? 'acción' : 'acciones'}`
    )
  }
  const texto = alerta.descripcion
    .replaceAll(alerta.seleccion, nombreSeleccion(alerta.seleccion))
    .replace(/(\d)\.(\d)/g, '$1,$2')
  const { jugador, autogol } = datos
  return alerta.tipo === 'gol' && !autogol && typeof jugador === 'string'
    ? `${texto}: ${jugador}`
    : texto
}
