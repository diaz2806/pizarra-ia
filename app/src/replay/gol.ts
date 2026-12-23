/**
 * La secuencia del gol (T802): ~1,2 s en los que el campo dibuja la jugada, el marcador gira
 * la cifra y el Vestuario saca la tarjeta. Aquí vive la lógica pura de la cola, para que dos
 * goles seguidos no se apilen, y el hook que la mueve con temporizadores.
 */
import { useEffect, useState } from 'react'

/** Los cuatro tiempos de la secuencia, en milisegundos desde que empieza. */
export const TIEMPOS = {
  /** El pase previo se traza (0–250) y luego el tiro hasta la portería (250–500). */
  tiro: 250,
  /** Destello radial en la portería y temblor de la red (500–900). */
  destello: 500,
  /** El marcador gira la cifra y aparece el goleador. */
  cifra: 900,
  /** Entra la tarjeta del Vestuario y su punto late dos veces. */
  tarjeta: 1000,
  /** Fin de la secuencia: el siguiente gol de la cola puede empezar. */
  total: 1200,
} as const

/** Segundos de juego entre un pase y el tiro al que lleva. */
export const LLEVA_A_TIRO = 10

/**
 * Con esta marca en `sessionStorage` la secuencia se queda quieta (la usa `captura.mjs`).
 * Con el valor `cifra` deja pasar el cambio de la cifra y retiene solo el final: así el
 * marcador ya muestra el 1-0 girando mientras la secuencia sigue activa.
 */
export const MARCA_CONGELAR = 'pizarra:congela-gol'

/** ¿Retiene la marca el temporizador de esa fase? Sin marca, nunca; con `cifra`, solo el final. */
export function retiene(marca: string | null, fase: 'cifra' | 'total'): boolean {
  if (marca === null) return false
  return marca === 'cifra' ? fase === 'total' : true
}

interface Gol {
  n: number
  t: number
}

interface EventoPrevio extends Gol {
  periodo: number
  tipo: string
  seleccion: string
  resultado: string | null
}

export interface EstadoGoles<G extends Gol> {
  /** Cuántos goles de la lista del replay ya se han tratado (encolados o descartados). */
  vistos: number
  /** Goles que esperan a que acabe el que se está viendo. */
  espera: G[]
  /** El gol que se está orquestando ahora; `revelado` cuando ya cambió la cifra. */
  activo?: { gol: G; revelado: boolean }
  /** El último gol cuya cifra ya se ha revelado en directo (para el goleador del marcador). */
  ultimo?: G
  /** Cuántos saltos del usuario se han atendido (los lleva el hook). */
  salto?: number
}

export const sinGoles: EstadoGoles<never> = { vistos: 0, espera: [] }

/**
 * Atiende a la lista de goles del replay. Un gol nuevo y reciente entra en la cola. Si el
 * replay ha saltado (`saltado`) o retrocedido, la cola se vacía y se da por visto todo lo
 * que ya había: no se reproducen goles antiguos. Con `reducido` no hay secuencia ni cola.
 */
export function entrar<G extends Gol>(
  estado: EstadoGoles<G>,
  goles: G[],
  { t, ventana, saltado = false, reducido = false }: { t: number; ventana: number; saltado?: boolean; reducido?: boolean },
): EstadoGoles<G> {
  const activo = estado.activo?.gol
  const retrocede = goles.length < estado.vistos || (activo && !goles.some((g) => g.n === activo.n))
  if (saltado || retrocede) return { vistos: goles.length, espera: [], salto: estado.salto }
  if (goles.length === estado.vistos) return estado
  // Un gol reciente es el que acaba de ocurrir, no uno que se haya dejado atrás.
  const nuevos = reducido ? [] : goles.slice(estado.vistos).filter((g) => t - g.t <= ventana)
  return { ...estado, vistos: goles.length, espera: [...estado.espera, ...nuevos] }
}

/** Si no hay gol activo, empieza el primero de la cola. */
export function activar<G extends Gol>(estado: EstadoGoles<G>): EstadoGoles<G> {
  if (estado.activo || estado.espera.length === 0) return estado
  const [gol, ...espera] = estado.espera
  return { ...estado, espera, activo: { gol: gol!, revelado: false } }
}

/** A los ~0,9 s la cifra del marcador cambia. */
export function revelar<G extends Gol>(estado: EstadoGoles<G>): EstadoGoles<G> {
  if (!estado.activo || estado.activo.revelado) return estado
  return { ...estado, activo: { ...estado.activo, revelado: true }, ultimo: estado.activo.gol }
}

/** A los 1,2 s acaba la secuencia. */
export function terminar<G extends Gol>(estado: EstadoGoles<G>): EstadoGoles<G> {
  return estado.activo ? { ...estado, activo: undefined } : estado
}

/**
 * Los goles cuya cifra y tarjeta aún no deben verse: los que todavía no se han encolado,
 * los que esperan y el activo hasta que se revela la cifra.
 */
export function cifraPendiente<G extends Gol>(
  estado: EstadoGoles<G>,
  goles: G[],
  { t, ventana, reducido = false }: { t: number; ventana: number; reducido?: boolean },
): Set<number> {
  const pendientes = new Set<number>()
  if (reducido) return pendientes
  // Sin esto, el gol nuevo se vería un fotograma antes de entrar en la cola.
  for (const gol of goles.slice(Math.min(estado.vistos, goles.length))) {
    if (t - gol.t <= ventana) pendientes.add(gol.n)
  }
  for (const gol of estado.espera) pendientes.add(gol.n)
  if (estado.activo && !estado.activo.revelado) pendientes.add(estado.activo.gol.n)
  return pendientes
}

/** Los goles que esperan turno: su tarjeta del Vestuario aún no sale. */
export function enCola<G extends Gol>(estado: EstadoGoles<G>, pendientes: Set<number>): Set<number> {
  const cola = new Set(pendientes)
  if (estado.activo) cola.delete(estado.activo.gol.n)
  return cola
}

/**
 * Índice, en `recientes`, del último pase completado de la misma selección antes del tiro
 * `i` (a menos de `LLEVA_A_TIRO` segundos y en el mismo periodo). Es el pase que lleva al tiro.
 */
export function paseDelTiro(recientes: EventoPrevio[], i: number): number | undefined {
  const tiro = recientes[i]
  if (!tiro) return undefined
  for (let j = i - 1; j >= 0; j -= 1) {
    const antes = recientes[j]!
    if (antes.periodo !== tiro.periodo || tiro.t - antes.t > LLEVA_A_TIRO) return undefined
    if (antes.tipo === 'Pass' && antes.seleccion === tiro.seleccion && !antes.resultado) return j
  }
  return undefined
}

const reducidoAhora = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

const congelado = (fase: 'cifra' | 'total') => {
  try {
    return retiene(window.sessionStorage.getItem(MARCA_CONGELAR), fase)
  } catch {
    return false
  }
}

/** Como `setTimeout`, pero espera mientras la secuencia esté congelada. Devuelve cómo cancelarlo. */
function despues(ms: number, fase: 'cifra' | 'total', accion: () => void): () => void {
  let id = setTimeout(function intento() {
    if (congelado(fase)) id = setTimeout(intento, 100)
    else accion()
  }, ms)
  return () => clearTimeout(id)
}

/**
 * La cola de goles del replay. `salto` cambia cada vez que el usuario salta en el replay.
 * Devuelve el gol activo, el último revelado y qué goles aún no deben verse.
 */
export function useSecuenciaGol<G extends Gol>(
  goles: G[],
  { t, ventana, salto }: { t: number; ventana: number; salto: number },
) {
  const [estado, setEstado] = useState<EstadoGoles<G>>({ ...sinGoles, salto })
  // Los cambios que vienen del replay se aplican al renderizar (no en un efecto): con
  // la tecla de salto pulsada seguida, un efecto que cambia el estado en cada pulsación
  // dispara el aviso de React de actualizaciones anidadas.
  const reducido = reducidoAhora()
  const saltado = salto !== estado.salto
  let efectivo = entrar(estado, goles, { t, ventana, saltado, reducido })
  if (saltado) efectivo = { ...efectivo, salto }
  efectivo = activar(efectivo)
  if (efectivo !== estado) setEstado(efectivo)

  const activo = efectivo.activo?.gol.n
  useEffect(() => {
    if (activo === undefined) return
    const cancelar = [
      despues(TIEMPOS.cifra, 'cifra', () => setEstado(revelar)),
      despues(TIEMPOS.total, 'total', () => setEstado(terminar)),
    ]
    return () => cancelar.forEach((c) => c())
  }, [activo])

  const pendientes = cifraPendiente(efectivo, goles, { t, ventana, reducido })
  return {
    /** El gol que se está orquestando (campo, marcador y Vestuario). */
    activo: efectivo.activo?.gol,
    /** El último gol cuya cifra ya se reveló en directo. */
    ultimo: efectivo.ultimo,
    /** Goles cuya cifra aún no debe sumarse al marcador. */
    pendientes,
    /** Goles que esperan turno: su tarjeta aún no entra. */
    enCola: enCola(efectivo, pendientes),
  }
}
