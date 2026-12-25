/** La API (o la demo) no tiene lo que se pide: un partido o un jugador con un id que no existe. */
export class NoEncontrado extends Error {
  constructor(mensaje = 'No existe lo que se pide') {
    super(mensaje)
    this.name = 'NoEncontrado'
  }
}

/** La API no responde (red caída, servidor parado). Solo lo lanza el cliente HTTP, nunca el estático. */
export class SinConexion extends Error {
  constructor(mensaje = 'No hay conexión con la API') {
    super(mensaje)
    this.name = 'SinConexion'
  }
}

/** Las dos causas de un 503 de la API, para dar el texto en español cuando el servidor no trae motivo. */
export const TEXTO_503_BASE_SIN_ACTUALIZAR =
  'La base de datos no está al día o no responde. Lanza el DAG `pizarra_ingesta` o inténtalo en unos minutos.'
export const TEXTO_503_BORRADO =
  'No se ha podido borrar el partido: la base de datos no acepta escrituras ahora mismo.'

/**
 * El texto en español de una respuesta con error. El servidor ya manda su motivo en español
 * (`{"detail": "…"}`) en los dos 503 que conoce: la base sin actualizar (cualquier ruta de la API)
 * y el borrado sin permiso de escritura (`DELETE /api/mi-partido/{id}`). Si no llega motivo (un
 * proxy, un corte), un 503 se explica según el método; el resto, con el código.
 */
export function textoDeError(estado: number, detalle?: unknown, metodo = 'GET'): string {
  if (typeof detalle === 'string' && detalle.trim()) return detalle
  if (estado === 503) return metodo === 'DELETE' ? TEXTO_503_BORRADO : TEXTO_503_BASE_SIN_ACTUALIZAR
  return `La API ha respondido ${estado}`
}
