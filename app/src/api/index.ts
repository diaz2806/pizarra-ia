import { clienteMock } from '../mocks/cliente'
import { clienteEstatico } from './estatico'
import { clienteHttp } from './http'
import type { ClienteApi } from './tipos'

const base: string | undefined = import.meta.env.VITE_API_URL

/** Demo estática (GitHub Pages): datos precalculados, sin servidor ni modelo. */
export const modoDemo: boolean = import.meta.env.VITE_MODO === 'estatico'

const demo = modoDemo ? clienteEstatico(import.meta.env.VITE_DATOS_URL ?? './demo') : undefined

/** Sin `VITE_API_URL` (ni demo) la app funciona con los datos de ejemplo. */
export const usaMocks = !modoDemo && !base

export const api: ClienteApi = demo ?? (base ? clienteHttp(base) : clienteMock)

/** Solo en la demo: ¿hay respuesta guardada para esta pregunta? `id` `null` es el torneo. */
export const tieneRespuesta = (id: number | null, pregunta: string): Promise<boolean> =>
  demo ? demo.tieneRespuesta(id, pregunta) : Promise.resolve(true)

export type * from './tipos'
