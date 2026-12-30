import type {
  Alerta,
  ClienteApi,
  EventoReplay,
  ExplicacionReplay,
  Respuesta,
} from './tipos'
import { NoEncontrado } from './errores'

/**
 * Cliente de la demo estática: lee los ficheros que guarda `pizarra/estatico.py` (T701).
 * No hay servidor ni modelo: todo es lo que la API respondió al exportar.
 */

export const AVISO_SIN_RESPUESTA =
  'En la demo solo están las preguntas propuestas; con el proyecto en local puedes preguntar lo que quieras'

export const AVISO_SIN_SUBIDA =
  'En la demo no se pueden subir partidos: hace falta el proyecto en local'

/** La demo no tiene guardada esa pregunta; el mensaje es el aviso para la persona. */
export class SinRespuestaGuardada extends Error {
  constructor() {
    super(AVISO_SIN_RESPUESTA)
  }
}

/** Lo mismo que `clave()` de `pizarra/api/respuestas.py`: así se busca la pregunta guardada. */
export function clavePregunta(pregunta: string): string {
  const sinTildes = pregunta
    .toLowerCase()
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
  return sinTildes
    .replace(/[^\p{L}\p{N}\p{Pc}\s-]/gu, ' ')
    .split(/\s+/)
    .filter(Boolean)
    .join(' ')
}

type MensajeReplay =
  | { evento: 'evento'; datos: EventoReplay }
  | { evento: 'alerta'; datos: Alerta }
  | { evento: 'explicacion'; datos: ExplicacionReplay }
  | { evento: 'fin'; datos: Record<string, never> }

/** La clave del torneo en `respuestas/`, como `CLAVE_TORNEO` de la API. */
const CLAVE_TORNEO = 0

/** Segundo del partido de un mensaje; `null` en los que no tienen hora propia (`fin`). */
function segundoDe(mensaje: MensajeReplay): number | null {
  if (mensaje.evento === 'fin') return null
  const { minuto, segundo } = mensaje.evento === 'explicacion' ? mensaje.datos.alerta : mensaje.datos
  return minuto * 60 + segundo
}

export function clienteEstatico(baseDatos: string): ClienteApi & {
  /** ¿Hay respuesta guardada para esta pregunta? `id` `null` es el torneo. */
  tieneRespuesta(id: number | null, pregunta: string): Promise<boolean>
} {
  const base = baseDatos.replace(/\/$/, '')
  const memoria = new Map<string, Promise<unknown>>()

  /** El fichero, o `null` si no existe. Un servidor que responde `index.html` a todo cuenta como «no existe». */
  async function traer(ruta: string): Promise<Response | null> {
    const respuesta = await fetch(`${base}/${ruta}`)
    if (respuesta.status === 404) return null
    if (!respuesta.ok) throw new Error(`No se puede leer ${ruta} (${respuesta.status})`)
    if (respuesta.headers.get('content-type')?.includes('text/html')) return null
    return respuesta
  }

  async function json<T>(ruta: string): Promise<T> {
    const respuesta = await traer(ruta)
    if (!respuesta) throw new NoEncontrado(`La demo no incluye ${ruta}`)
    return (await respuesta.json()) as T
  }

  /** Como `json`, pero cada fichero se lee una sola vez (replay y respuestas). */
  function unaVez<T>(ruta: string): Promise<T> {
    let promesa = memoria.get(ruta) as Promise<T> | undefined
    if (!promesa) {
      promesa = json<T>(ruta)
      // Un fallo no se queda guardado: reintentar vuelve a pedirlo.
      promesa.catch(() => memoria.delete(ruta))
      memoria.set(ruta, promesa)
    }
    return promesa
  }

  const api = (ruta: string) => `api/${ruta}.json`
  /**
   * La Euro va en las rutas de siempre; cada torneo más, en `api/torneos/<origen>/...`
   * (`pizarra/estatico.py`): un fichero no puede llevar `?torneo=`.
   */
  const deTorneo = (recurso: 'partidos' | 'ranking' | 'goleadores', torneo?: string) => {
    if (torneo && torneo !== 'euro2024') return api(`torneos/${torneo}/${recurso}`)
    return api(recurso === 'partidos' ? recurso : `torneo/${recurso}`)
  }
  const delPartido = (id: number, recurso = '') => api(`partidos/${id}${recurso}`)

  async function texto(ruta: string): Promise<string> {
    return (await (await traer(ruta))?.text()) ?? ''
  }
  const deSeleccion = (seleccion: string, recurso: string) =>
    `api/selecciones/${encodeURIComponent(seleccion)}/${recurso}`

  async function guardadas(id: number | null) {
    try {
      return await unaVez<Record<string, Respuesta>>(`respuestas/${id ?? CLAVE_TORNEO}.json`)
    } catch {
      return {}
    }
  }

  async function responder(id: number | null, pregunta: string): Promise<Respuesta> {
    const guardada = (await guardadas(id))[clavePregunta(pregunta)]
    if (!guardada) throw new SinRespuestaGuardada()
    return guardada
  }

  return {
    partidos: (torneo) => unaVez(deTorneo('partidos', torneo)),
    partido: (id) => json(delPartido(id)),
    metricas: (id) => json(delPartido(id, '/metricas')),
    redPases: (id, seleccion) =>
      json(delPartido(id, `/red-pases/${encodeURIComponent(seleccion)}`)),
    tiros: (id) => json(delPartido(id, '/tiros')),
    xtJugadores: (id) => json(delPartido(id, '/xt-jugadores')),
    xtZonas: (id) => json(delPartido(id, '/xt-zonas')),
    jugador: (id, jugadorId) => json(delPartido(id, `/jugadores/${jugadorId}`)),
    // La demo solo guarda las fotos de las alertas y los momentos clave: el resto es «sin foto».
    async foto360(id, eventoId) {
      return (await traer(`${delPartido(id, `/foto-360/${encodeURIComponent(eventoId)}`)}`))?.json() ?? null
    },
    // La demo no lleva seguimiento (los datos de PFF no se publican): siempre «sin seguimiento».
    async seguimiento() {
      return null
    },
    async colocacion() {
      return null
    },
    async presiones() {
      return null
    },
    async fisico() {
      return null
    },
    async seguimientoDeJugador() {
      return null
    },
    async rivalesSuperados(id) {
      return (await traer(delPartido(id, '/rivales-superados')))?.json() ?? null
    },
    async presionAlRecibir(id) {
      return (await traer(delPartido(id, '/presion-al-recibir')))?.json() ?? null
    },

    replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alExplicacion, alCerrar }) {
      let parado = false
      let espera: number | undefined

      async function reproducir() {
        const todos = await unaVez<MensajeReplay[]>(delPartido(id, '/replay'))
        const inicio = todos.findIndex(
          (mensaje) => mensaje.evento !== 'fin' && (segundoDe(mensaje) ?? 0) >= desde * 60,
        )
        const mensajes = inicio < 0 ? [] : todos.slice(inicio)

        let i = 0
        // La hora de cada mensaje se cuenta desde el principio: los temporizadores
        // del navegador no bajan de unos ms y, a mucha velocidad, esperar evento a
        // evento acumularía retraso.
        let toca = performance.now()
        let ultimo = segundoDe(mensajes[0] ?? { evento: 'fin', datos: {} }) ?? 0
        const avanzar = () => {
          while (!parado && i < mensajes.length) {
            const mensaje = mensajes[i]!
            i += 1
            if (mensaje.evento === 'evento') alEvento(mensaje.datos)
            else if (mensaje.evento === 'alerta') alAlerta(mensaje.datos)
            else if (mensaje.evento === 'explicacion') alExplicacion?.(mensaje.datos)
            else break // `fin`

            // Como `ReplaySource`: entre una parte y la siguiente no se espera.
            const propio = segundoDe(mensaje) ?? ultimo
            const siguiente = mensajes[i]
            const proximo = siguiente ? (segundoDe(siguiente) ?? propio) : propio
            const salto = proximo - propio
            ultimo = propio
            if (salto > 0) toca += (salto * 1000) / velocidad
            const falta = toca - performance.now()
            if (salto > 0 && falta > 0) {
              espera = window.setTimeout(avanzar, falta)
              return
            }
          }
          if (!parado) alCerrar?.(true)
        }
        if (!parado) avanzar()
      }

      reproducir().catch(() => alCerrar?.(false))
      return () => {
        parado = true
        window.clearTimeout(espera)
      }
    },

    // Los datos de API-Football no se publican en la demo (ADR 0015): no hay directos.
    directo: async () => ({ datos: [], fuente: { tabla: 'gold.partido_directo', filtros: {} } }),
    flujoDirecto(_id, { alCerrar }) {
      const espera = window.setTimeout(() => alCerrar(false), 0)
      return () => window.clearTimeout(espera)
    },

    async explicar(id, alerta) {
      // No hay modelo: solo las explicaciones verificadas que acompañan al replay.
      const todos = await unaVez<MensajeReplay[]>(delPartido(id, '/replay'))
      for (const mensaje of todos) {
        if (mensaje.evento !== 'explicacion') continue
        const { minuto, segundo, tipo, seleccion } = mensaje.datos.alerta
        if (
          minuto === alerta.minuto &&
          segundo === alerta.segundo &&
          tipo === alerta.tipo &&
          seleccion === alerta.seleccion
        ) {
          return mensaje.datos.respuesta
        }
      }
      throw new Error('La demo no incluye la explicación de esta alerta')
    },

    preguntar: (id, pregunta) => responder(id, pregunta),
    preguntarDelTorneo: (pregunta) => responder(null, pregunta),
    async tieneRespuesta(id, pregunta) {
      return clavePregunta(pregunta) in (await guardadas(id))
    },

    informe: (id) => texto(`api/partidos/${id}/informe.md`),
    async informeDatos(id) {
      return (await traer(`${delPartido(id, '/informe/datos')}`))?.json() ?? null
    },
    informeSeleccion: (seleccion) => texto(`${deSeleccion(seleccion, 'informe')}.md`),
    prepararRival: (seleccion) => texto(`${deSeleccion(seleccion, 'rival')}.md`),
    async estilo(seleccion) {
      return (await traer(`${deSeleccion(seleccion, 'estilo')}.json`))?.json() ?? null
    },
    rankingTorneo: (torneo) => unaVez(deTorneo('ranking', torneo)),
    goleadoresTorneo: (torneo) => unaVez(deTorneo('goleadores', torneo)),

    // Sin servidor no se procesa nada: la página lo explica antes de llegar aquí.
    subirPartido: () => Promise.reject(new Error(AVISO_SIN_SUBIDA)),
    comprobarPartido: () => Promise.reject(new Error(AVISO_SIN_SUBIDA)),
    listarSubidos: async () => ({
      datos: [],
      fuente: { tabla: 'gold.partido', filtros: { origen: 'subido' } },
    }),
    borrarSubido: () => Promise.reject(new Error(AVISO_SIN_SUBIDA)),
  }
}
