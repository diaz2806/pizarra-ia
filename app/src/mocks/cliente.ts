/** La API de mentira, con los datos que genera `scripts/generar_mocks.py`. */
import type {
  Alerta,
  ClienteApi,
  Consulta,
  EventoReplay,
  Metricas,
  Partido,
  RedPases,
  Respuesta,
} from '../api/tipos'
import partidosJson from './datos/partidos.json'

const FINAL = 3943043
const partidos = partidosJson as unknown as Consulta<Partido[]>

type MensajeReplay =
  | { evento: 'evento'; datos: EventoReplay }
  | { evento: 'alerta'; datos: Alerta }

function soloLaFinal(id: number) {
  if (id !== FINAL) throw new Error('Los datos de ejemplo solo incluyen la final')
}

async function respuestas(id: number) {
  soloLaFinal(id)
  const { default: datos } = await import('./datos/respuestas.json')
  return datos as unknown as { explicar: Respuesta; pregunta: Respuesta }
}

export const clienteMock: ClienteApi = {
  partidos: async () => partidos,

  async partido(id) {
    const datos = partidos.datos.find((partido) => partido.id === id)
    if (!datos) throw new Error(`No existe el partido ${id}`)
    return { datos, fuente: { ...partidos.fuente, filtros: { id } } }
  },

  async metricas(id) {
    soloLaFinal(id)
    return (await import('./datos/metricas.json')).default as unknown as Metricas
  },

  async redPases(id, seleccion) {
    soloLaFinal(id)
    const { default: datos } = await import('./datos/red-pases.json')
    const redes = datos as unknown as Record<string, Consulta<RedPases>>
    const red = redes[seleccion]
    if (!red) throw new Error(`No existe la selección ${seleccion}`)
    return red
  },

  replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alCerrar }) {
    let parado = false
    let espera: number | undefined

    async function reproducir() {
      soloLaFinal(id)
      const { default: datos } = await import('./datos/replay.json')
      const todos = datos as unknown as MensajeReplay[]
      const inicio = todos.findIndex((mensaje) => mensaje.datos.minuto >= desde)
      const mensajes = inicio < 0 ? [] : todos.slice(inicio)
      const segundo = ({ datos }: MensajeReplay) => datos.minuto * 60 + datos.segundo

      let i = 0
      // La hora a la que toca cada mensaje se cuenta desde el principio: los
      // temporizadores del navegador no bajan de unos milisegundos y, a mucha
      // velocidad, esperar evento a evento acumularía retraso.
      let toca = performance.now()
      const avanzar = () => {
        while (!parado && i < mensajes.length) {
          const mensaje = mensajes[i]!
          i += 1
          if (mensaje.evento === 'evento') alEvento(mensaje.datos)
          else alAlerta(mensaje.datos)
          // Como `ReplaySource`: entre una parte y la siguiente no se espera.
          const siguiente = mensajes[i]
          const salto = siguiente ? segundo(siguiente) - segundo(mensaje) : 0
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

  explicar: async (id) => (await respuestas(id)).explicar,

  preguntar: async (id) => (await respuestas(id)).pregunta,

  async informe(id) {
    soloLaFinal(id)
    return (await import('./datos/informe.json')).default.markdown
  },
}
