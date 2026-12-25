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
