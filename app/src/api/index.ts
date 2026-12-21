import { clienteEstatico } from './estatico'
import { clienteHttp } from './http'
import type { ClienteApi } from './tipos'

const base: string | undefined = import.meta.env.VITE_API_URL

/** Demo estática (GitHub Pages): datos precalculados, sin servidor ni modelo. */
export const modoDemo: boolean = import.meta.env.VITE_MODO === 'estatico'

const demo = modoDemo ? clienteEstatico(import.meta.env.VITE_DATOS_URL ?? './demo') : undefined

/** Sin `VITE_API_URL` (ni demo) la app funciona con los datos de ejemplo. */
export const usaMocks = !modoDemo && !base

/**
 * Cliente de los datos de ejemplo. `import()` dinámico: en los modos API y estático
 * el módulo (y sus JSON) no entra en el build ni se descarga.
 */
function clienteMockPerezoso(): ClienteApi {
  let modulo: Promise<ClienteApi> | undefined
  const cargar = () => (modulo ??= import('../mocks/cliente').then((m) => m.clienteMock))

  return {
    partidos: async () => (await cargar()).partidos(),
    partido: async (id) => (await cargar()).partido(id),
    metricas: async (id) => (await cargar()).metricas(id),
    redPases: async (id, seleccion) => (await cargar()).redPases(id, seleccion),
    tiros: async (id) => (await cargar()).tiros(id),
    jugador: async (id, jugadorId) => (await cargar()).jugador(id, jugadorId),
    // `replay` es síncrono: se arranca al cargar el módulo, salvo que ya se haya detenido.
    replay(id, opciones, manejadores) {
      let detenido = false
      let parar: (() => void) | undefined
      void cargar().then((cliente) => {
        if (!detenido) parar = cliente.replay(id, opciones, manejadores)
      })
      return () => {
        detenido = true
        parar?.()
      }
    },
    explicar: async (id, alerta) => (await cargar()).explicar(id, alerta),
    preguntar: async (id, pregunta, alProgreso) => (await cargar()).preguntar(id, pregunta, alProgreso),
    preguntarDelTorneo: async (pregunta, alProgreso) =>
      (await cargar()).preguntarDelTorneo(pregunta, alProgreso),
    informe: async (id) => (await cargar()).informe(id),
    informeSeleccion: async (seleccion) => (await cargar()).informeSeleccion(seleccion),
    prepararRival: async (seleccion) => (await cargar()).prepararRival(seleccion),
    estilo: async (seleccion) => (await cargar()).estilo(seleccion),
  }
}

export const api: ClienteApi = demo ?? (base ? clienteHttp(base) : clienteMockPerezoso())

/** Solo en la demo: ¿hay respuesta guardada para esta pregunta? `id` `null` es el torneo. */
export const tieneRespuesta = (id: number | null, pregunta: string): Promise<boolean> =>
  demo ? demo.tieneRespuesta(id, pregunta) : Promise.resolve(true)

export type * from './tipos'
