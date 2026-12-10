import { clienteMock } from '../mocks/cliente'
import { clienteHttp } from './http'
import type { ClienteApi } from './tipos'

const base: string | undefined = import.meta.env.VITE_API_URL

/** Sin `VITE_API_URL` la app funciona con los datos de ejemplo. */
export const usaMocks = !base

export const api: ClienteApi = base ? clienteHttp(base) : clienteMock

export type * from './tipos'
