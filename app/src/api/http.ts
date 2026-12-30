import { NoEncontrado, SinConexion, textoDeError } from './errores'
import type { ClienteApi, PasoAnalista, Respuesta } from './tipos'

/** Veces que se reabre el flujo del directo tras un corte antes de darlo por perdido. */
const REINTENTOS_DIRECTO = 2
const ESPERA_REINTENTO_MS = 5000

/** `fetch` que, si la API no responde (red caída, servidor parado), lanza `SinConexion`. */
async function conRed(entrada: string, opciones?: RequestInit): Promise<Response> {
  try {
    return await fetch(entrada, opciones)
  } catch {
    throw new SinConexion('La API no responde')
  }
}

export function clienteHttp(base: string): ClienteApi {
  const raiz = base.replace(/\/$/, '')
  const url = (ruta: string) => `${raiz}/api/partidos${ruta}`

  async function pedir(ruta: string, cuerpo?: unknown, completa = false): Promise<Response> {
    const respuesta = await conRed(
      completa ? `${base.replace(/\/$/, '')}${ruta}` : url(ruta),
      cuerpo === undefined
        ? undefined
        : {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(cuerpo),
          },
    )
    if (respuesta.status === 404) throw new NoEncontrado('La API no encuentra lo que se pide')
    if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
    return respuesta
  }

  /** `?torneo=` salvo en la Euro, que es el valor por defecto de la API. */
  const deTorneo = (torneo?: string) =>
    torneo && torneo !== 'euro2024' ? `?torneo=${encodeURIComponent(torneo)}` : ''

  async function pedirSeleccion(
    seleccion: string,
    recurso: string,
    torneo?: string,
  ): Promise<Response | null> {
    const respuesta = await conRed(
      `${base.replace(/\/$/, '')}/api/selecciones/${encodeURIComponent(seleccion)}/${recurso}${deTorneo(torneo)}`,
    )
    if (respuesta.status === 404) return null
    if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
    return respuesta
  }

  const json = async <T>(ruta: string, cuerpo?: unknown): Promise<T> =>
    (await pedir(ruta, cuerpo)).json() as Promise<T>

  async function opcional<T>(ruta: string): Promise<T | null> {
    const respuesta = await conRed(url(ruta))
    if (respuesta.status === 404) return null
    if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
    return (await respuesta.json()) as T
  }

  async function preguntarEnFlujo(
    peticion: Promise<Response>,
    alProgreso?: (paso: PasoAnalista) => void,
  ): Promise<Respuesta> {
    // POST con SSE: EventSource solo hace GET, así que el flujo se lee a mano.
    const respuesta = await peticion
    if (!respuesta.body) throw new Error('La API no ha devuelto el flujo')
    for await (const [nombre, datos] of mensajesSse(respuesta.body)) {
      if (nombre === 'progreso') alProgreso?.(datos as PasoAnalista)
      else if (nombre === 'respuesta') return datos as Respuesta
      else if (nombre === 'error') throw new Error('El Analista no está disponible')
    }
    throw new Error('El flujo se ha cortado sin respuesta')
  }

  return {
    partidos: (torneo) => json(deTorneo(torneo)),
    partido: (id) => json(`/${id}`),
    metricas: (id) => json(`/${id}/metricas`),
    redPases: (id, seleccion) => json(`/${id}/red-pases/${encodeURIComponent(seleccion)}`),
    tiros: (id) => json(`/${id}/tiros`),
    xtJugadores: (id) => json(`/${id}/xt-jugadores`),
    xtZonas: (id) => json(`/${id}/xt-zonas`),
    seguimiento: (id, periodo, desde, hasta) =>
      opcional(`/${id}/seguimiento?periodo=${periodo}&desde=${desde}&hasta=${hasta}`),
    colocacion: (id, periodo, desde, hasta) =>
      opcional(`/${id}/colocacion?periodo=${periodo}&desde=${desde}&hasta=${hasta}`),
    presiones: (id) => opcional(`/${id}/presiones`),
    fisico: (id) => opcional(`/${id}/fisico`),
    seguimientoDeJugador: (id, jugadorId) => opcional(`/${id}/jugadores/${jugadorId}/seguimiento`),
    jugador: (id, jugadorId) => json(`/${id}/jugadores/${jugadorId}`),
    // 404 = sin datos 360 de eso: se enseña como ausencia, no como error.
    foto360: (id, eventoId) => opcional(`/${id}/foto-360/${encodeURIComponent(eventoId)}`),
    rivalesSuperados: (id) => opcional(`/${id}/rivales-superados`),
    presionAlRecibir: (id) => opcional(`/${id}/presion-al-recibir`),
    replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alExplicacion, alCerrar }) {
      const flujo = new EventSource(url(`/${id}/replay?velocidad=${velocidad}&desde=${desde}`))
      const evento = (mensaje: MessageEvent<string>) => alEvento(JSON.parse(mensaje.data))
      flujo.addEventListener('message', evento)
      flujo.addEventListener('evento', evento)
      flujo.addEventListener('alerta', (mensaje: MessageEvent<string>) =>
        alAlerta(JSON.parse(mensaje.data)),
      )
      flujo.addEventListener('explicacion', (mensaje: MessageEvent<string>) =>
        alExplicacion?.(JSON.parse(mensaje.data)),
      )
      // Al cerrarse el flujo, EventSource reconectaría y repetiría el partido.
      const terminar = (completo: boolean) => {
        flujo.close()
        alCerrar?.(completo)
      }
      flujo.addEventListener('fin', () => terminar(true))
      flujo.onerror = () => terminar(false)
      return () => flujo.close()
    },
    directo: async () => (await pedir('/api/directo', undefined, true)).json(),
    flujoDirecto(id, { alEstado, alEstadisticas, alAlerta, alExplicacion, alCerrar }) {
      // Si el flujo se corta, se reabre hasta REINTENTOS_DIRECTO veces, con una espera entre
      // medias; después se da por cortado. Las alertas repetidas al reabrir las filtra la página.
      let flujo: EventSource | undefined
      let espera: number | undefined
      let reintentos = 0
      let parado = false
      const abrir = () => {
        const actual = new EventSource(`${raiz}/api/directo/${id}/flujo`)
        flujo = actual
        const leer = <T>(nombre: string, alegar: (dato: T) => void) =>
          actual.addEventListener(nombre, (mensaje) =>
            alegar(JSON.parse((mensaje as MessageEvent<string>).data) as T),
          )
        leer('estado', alEstado)
        leer('estadisticas', alEstadisticas)
        leer('alerta', alAlerta)
        leer('explicacion', alExplicacion)
        actual.addEventListener('fin', () => {
          actual.close()
          alCerrar(true)
        })
        // EventSource reconectaría solo y sin límite: se cierra a mano y se reabre con espera.
        actual.onerror = () => {
          actual.close()
          if (parado) return
          if (reintentos >= REINTENTOS_DIRECTO) {
            alCerrar(false)
            return
          }
          reintentos += 1
          espera = window.setTimeout(abrir, ESPERA_REINTENTO_MS)
        }
      }
      abrir()
      return () => {
        parado = true
        window.clearTimeout(espera)
        flujo?.close()
      }
    },
    explicar: (id, alerta) => json(`/${id}/explicar`, alerta),
    preguntar: (id, pregunta, alProgreso) =>
      preguntarEnFlujo(pedir(`/${id}/pregunta/flujo`, { texto: pregunta }), alProgreso),
    preguntarDelTorneo: (pregunta, alProgreso) =>
      preguntarEnFlujo(pedir('/api/torneo/pregunta/flujo', { texto: pregunta }, true), alProgreso),
    informe: async (id) => (await pedir(`/${id}/informe`)).text(),
    // 404 = aún no hay datos del partido: la pantalla lo enseña como vacío.
    async informeDatos(id) {
      const respuesta = await conRed(url(`/${id}/informe/datos`))
      if (respuesta.status === 404) return null
      if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
      return respuesta.json()
    },
    // 404 = aún no hay datos de esa selección: la pantalla lo enseña como vacío.
    informeSeleccion: async (seleccion, torneo) =>
      (await pedirSeleccion(seleccion, 'informe', torneo))?.text() ?? '',
    prepararRival: async (seleccion, torneo) =>
      (await pedirSeleccion(seleccion, 'rival', torneo))?.text() ?? '',
    estilo: async (seleccion, torneo) =>
      (await pedirSeleccion(seleccion, 'estilo', torneo))?.json() ?? null,
    rankingTorneo: async (torneo) =>
      (await pedir(`/api/torneo/ranking${deTorneo(torneo)}`, undefined, true)).json(),
    goleadoresTorneo: async (torneo) =>
      (await pedir(`/api/torneo/goleadores${deTorneo(torneo)}`, undefined, true)).json(),

    async subirPartido({ formato, eventos, alineaciones, partido, jugadores, local, visitante, fecha, competicion }) {
      const formulario = new FormData()
      formulario.append('formato', formato)
      formulario.append('eventos', eventos)
      if (alineaciones) formulario.append('alineaciones', alineaciones)
      if (partido) formulario.append('partido', partido)
      if (jugadores) formulario.append('jugadores', jugadores)
      formulario.append('local', local)
      formulario.append('visitante', visitante)
      formulario.append('fecha', fecha)
      formulario.append('competicion', competicion)
      const respuesta = await conRed(`${raiz}/api/mi-partido`, { method: 'POST', body: formulario })
      if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
      return ((await respuesta.json()) as { partido_id: number }).partido_id
    },
    async comprobarPartido({ eventos, alineaciones, partido, jugadores }) {
      const formulario = new FormData()
      formulario.append('eventos', eventos)
      if (alineaciones) formulario.append('alineaciones', alineaciones)
      if (partido) formulario.append('partido', partido)
      if (jugadores) formulario.append('jugadores', jugadores)
      const respuesta = await conRed(`${raiz}/api/mi-partido/comprobar`, {
        method: 'POST',
        body: formulario,
      })
      if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
      return respuesta.json()
    },
    async listarSubidos() {
      const respuesta = await conRed(`${raiz}/api/mi-partido`)
      if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta))
      return respuesta.json()
    },
    async borrarSubido(id) {
      const respuesta = await conRed(`${raiz}/api/mi-partido/${id}`, { method: 'DELETE' })
      if (!respuesta.ok) throw new Error(await motivoDelServidor(respuesta, 'DELETE'))
    },
  }
}

/**
 * El motivo en español que da el servidor (`{"detail": "…"}`). Si no hay (un 500, un corte),
 * un texto genérico con el código.
 */
export async function motivoDelServidor(respuesta: Response, metodo = 'GET'): Promise<string> {
  let detalle: unknown
  try {
    detalle = ((await respuesta.json()) as { detail?: unknown }).detail
  } catch {
    // Sin JSON: se usa el texto genérico.
  }
  return textoDeError(respuesta.status, detalle, metodo)
}

/** Pares (nombre, datos) de un flujo de Server-Sent Events, a medida que llegan. */
export async function* mensajesSse(
  cuerpo: ReadableStream<Uint8Array>,
): AsyncGenerator<[string, unknown]> {
  const lector = cuerpo.getReader()
  const decodificador = new TextDecoder()
  let pendiente = ''
  for (;;) {
    const { value, done } = await lector.read()
    pendiente += decodificador.decode(value, { stream: !done }).replace(/\r\n/g, '\n')
    let corte = pendiente.indexOf('\n\n')
    while (corte !== -1) {
      const bloque = pendiente.slice(0, corte)
      pendiente = pendiente.slice(corte + 2)
      let nombre = 'message'
      const datos: string[] = []
      for (const linea of bloque.split('\n')) {
        if (linea.startsWith('event:')) nombre = linea.slice(6).trim()
        else if (linea.startsWith('data:')) datos.push(linea.slice(5).trimStart())
      }
      if (datos.length) yield [nombre, JSON.parse(datos.join('\n'))]
      corte = pendiente.indexOf('\n\n')
    }
    if (done) return
  }
}
