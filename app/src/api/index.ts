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

  // `replay` es síncrono: se arranca al cargar el módulo, salvo que ya se haya detenido.
  const replay: ClienteApi['replay'] = (id, opciones, manejadores) => {
    let detenido = false
    let parar: (() => void) | undefined
    void cargar().then((cliente) => {
      if (!detenido) parar = cliente.replay(id, opciones, manejadores)
    })
    return () => {
      detenido = true
      parar?.()
    }
  }

  // `flujoDirecto` también es síncrono y devuelve cómo cortar el flujo.
  const flujoDirecto: ClienteApi['flujoDirecto'] = (id, manejadores) => {
    let detenido = false
    let parar: (() => void) | undefined
    void cargar().then((cliente) => {
      if (!detenido) parar = cliente.flujoDirecto(id, manejadores)
    })
    return () => {
      detenido = true
      parar?.()
    }
  }

  // El resto de métodos son asíncronos y se reenvían tal cual. Con un Proxy, un método
  // nuevo de `ClienteApi` no hay que añadirlo aquí a mano (se olvidó con xtZonas).
  return new Proxy({} as ClienteApi, {
    get(_, nombre) {
      if (nombre === 'replay') return replay
      if (nombre === 'flujoDirecto') return flujoDirecto
      return async (...argumentos: unknown[]) => {
        const cliente = (await cargar()) as unknown as Record<
          PropertyKey,
          (...a: unknown[]) => unknown
        >
        return cliente[nombre](...argumentos)
      }
    },
  })
}

// Ternario sobre constantes de build (no `??`): así Rollup descarta la rama de los mocks
// y su `import()` en los modos API y estático, y sus JSON no llegan a `dist/`.
export const api: ClienteApi = modoDemo
  ? (demo as ClienteApi)
  : base
    ? clienteHttp(base)
    : clienteMockPerezoso()

/** Solo en la demo: ¿hay respuesta guardada para esta pregunta? `id` `null` es el torneo. */
export const tieneRespuesta = (id: number | null, pregunta: string): Promise<boolean> =>
  demo ? demo.tieneRespuesta(id, pregunta) : Promise.resolve(true)

export type * from './tipos'
