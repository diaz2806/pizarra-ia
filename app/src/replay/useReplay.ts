/**
 * El replay de un partido. El SSE se descarga a la máxima velocidad y la app marca el
 * ritmo con su propio reloj: así pausar, cambiar de velocidad o saltar es inmediato
 * y los tirones de la red no se ven.
 */
import { useEffect, useRef, useState } from 'react'

import { api, type Alerta, type EventoReplay, type Respuesta } from '../api'
import { claveDeAlerta, explicacionDe } from './clave'
import { useSecuenciaGol } from './gol'
import { anotar, type Momento } from './momentos'
import { useMomentos } from './useMomentos'
import { esGol, esTiro, TANDA } from './juego'

export const VELOCIDADES = [1, 10, 30] as const
export type Velocidad = (typeof VELOCIDADES)[number]

export type EstadoReplay = 'sin-empezar' | 'reproduciendo' | 'pausa' | 'terminado'

export interface Jugada extends EventoReplay {
  /** Orden de llegada. */
  n: number
  /** Segundos de juego desde el inicio, sin descansos (como espera `ReplaySource`). */
  t: number
}

export interface AlertaDelReplay extends Alerta {
  /** Segundos de juego en que salta, como en `Jugada`. */
  t: number
  /** Periodo del evento que la provoca: la alerta no lo trae y el minuto solo no lo dice. */
  periodo: number
}

/** La máxima que admite la API. */
const DESCARGA = 1000
/** Cada cuánto se repinta, en milisegundos. */
const FOTOGRAMA = 50

/** Segundos de juego que un pase sigue a la vista: ~8, y 1,5 s reales si va rápido. */
const ventanaDe = (velocidad: number) => Math.max(8, velocidad * 1.5)
/** Los goles se quedan este múltiplo de la ventana. */
export const DURA_GOL = 3

function flujoVacio() {
  return {
    jugadas: [] as Jugada[],
    tiros: [] as Jugada[],
    /** Tarjetas y cambios (los cambios seguidos de una selección, en un solo cartel). */
    momentos: [] as Momento[],
    alertas: [] as AlertaDelReplay[],
    /** Explicaciones que el Analista ha hecho solo, por `claveDeAlerta`. */
    explicaciones: {} as Record<string, Respuesta>,
    desfase: 0,
    completo: false,
    cortado: false,
  }
}

/** Identifica una alerta como la API (`AlertaPedida`): minuto, segundo, tipo y selección. */
interface Apertura {
  minuto: number
  periodo?: number
}

/**
 * Si `evento` ya es del momento pedido o posterior. Con la parte, una parte posterior
 * siempre llega y una anterior nunca: el 48' de la primera (45+3') no abre en la segunda.
 */
function llega(evento: { minuto: number; periodo: number }, pedida: Apertura): boolean {
  if (pedida.periodo === undefined) return evento.minuto >= pedida.minuto
  if (evento.periodo !== pedida.periodo) return evento.periodo > pedida.periodo
  return evento.minuto >= pedida.minuto
}

export { claveDeAlerta, explicacionDe }

/** El reloj que lee el balón (`Balon.tsx`) en cada fotograma, sin pasar por React. */
export interface RelojVivo {
  /** Segundo de juego en la última `marca`. */
  t: number
  /** `performance.now()` de la última vez que se fijó `t`. */
  marca: number
  velocidad: number
  reproduciendo: boolean
  /** Lo descargado hasta ahora, ordenado por `t`. */
  jugadas: () => Jugada[]
}

/** Como el reloj de `useReplay`: nunca más de 250 ms sin avisar y nunca más allá de lo descargado. */
export function tiempoVivo(reloj: RelojVivo, ahora = performance.now()): number {
  if (!reloj.reproduciendo) return reloj.t
  const jugadas = reloj.jugadas()
  const tope = jugadas[jugadas.length - 1]?.t ?? 0
  const paso = (Math.min(ahora - reloj.marca, 250) / 1000) * reloj.velocidad
  return Math.max(reloj.t, Math.min(reloj.t + paso, tope))
}

/** Cuántos elementos, ordenados por `t`, han ocurrido ya. */
function hasta(lista: { t: number }[], t: number): number {
  let [bajo, alto] = [0, lista.length]
  while (bajo < alto) {
    const medio = (bajo + alto) >> 1
    if (lista[medio]!.t <= t) bajo = medio + 1
    else alto = medio
  }
  return bajo
}

export function useReplay(id: number) {
  const flujo = useRef(flujoVacio())
  const parar = useRef<() => void>()
  const reloj = useRef(0)
  const [t, setT] = useState(0)
  const [estado, setEstado] = useState<EstadoReplay>('sin-empezar')
  const [velocidad, setVelocidad] = useState<Velocidad>(30)
  // Cambia cuando se corta o se completa la descarga, para repintar.
  const [, setCierre] = useState(0)
  // Cuenta los saltos del usuario: tras uno, la cola de goles se vacía (T802).
  const [salto, setSalto] = useState(0)
  // Minuto (y parte, si se sabe) pedido por `abrirEn` (T903) que aún espera al flujo.
  const apertura = useRef<Apertura | null>(null)

  // El reloj del balón (T803): React solo repinta cada 50 ms, así que el balón se extrapola
  // desde la última marca con su propio `requestAnimationFrame`, sin renderizar.
  const vivo = useRef<RelojVivo>({
    t: 0,
    marca: 0,
    velocidad: 30,
    reproduciendo: false,
    jugadas: () => flujo.current.jugadas,
  })

  function mover(nuevo: number) {
    reloj.current = nuevo
    vivo.current.t = nuevo
    vivo.current.marca = performance.now()
    setT(nuevo)
  }

  /** Deja el reloj en `destino` como un salto del usuario y en pausa (o al final). */
  function cerrarApertura(destino: number, final: boolean) {
    apertura.current = null
    mover(destino)
    setSalto((veces) => veces + 1)
    setEstado(final ? 'terminado' : 'pausa')
  }

  function descargar() {
    parar.current?.()
    const datos = (flujo.current = flujoVacio())
    const ultimo = () => datos.jugadas[datos.jugadas.length - 1]
    parar.current = api.replay(
      id,
      { velocidad: DESCARGA },
      {
        alEvento(evento) {
          const anterior = ultimo()
          // El primer evento del minuto pedido o posterior: el reloj queda en el anterior.
          if (apertura.current !== null && llega(evento, apertura.current))
            cerrarApertura(anterior?.t ?? 0, false)
          const segundo = evento.minuto * 60 + evento.segundo
          if (anterior && evento.periodo !== anterior.periodo) datos.desfase = anterior.t - segundo
          const jugada = {
            ...evento,
            n: datos.jugadas.length,
            t: Math.max(anterior?.t ?? 0, datos.desfase + segundo),
          }
          datos.jugadas.push(jugada)
          if (esTiro(jugada)) datos.tiros.push(jugada)
          anotar(datos.momentos, jugada)
        },
        alAlerta: (alerta) =>
          datos.alertas.push({ ...alerta, t: ultimo()?.t ?? 0, periodo: ultimo()?.periodo ?? 1 }),
        alExplicacion({ alerta, respuesta }) {
          datos.explicaciones[claveDeAlerta(alerta)] = respuesta
          // Puede llegar con el replay en pausa o terminado: hay que repintar.
          setCierre((veces) => veces + 1)
        },
        alCerrar(completo) {
          datos.completo = completo
          datos.cortado = !completo
          // Si se ha saltado más allá de lo que había, el reloj vuelve al último evento.
          const fin = ultimo()?.t
          // El minuto pedido supera el final de lo recibido: se abre al final.
          if (apertura.current !== null) {
            cerrarApertura(fin ?? 0, completo)
            setCierre((veces) => veces + 1)
            return
          }
          if (fin !== undefined && reloj.current >= fin) {
            mover(fin)
            if (completo) setEstado('terminado')
          }
          setCierre((veces) => veces + 1)
        },
      },
    )
  }

  useEffect(
    () => () => {
      parar.current?.()
      parar.current = undefined
    },
    [],
  )

  useEffect(() => {
    const reloj = vivo.current
    reloj.marca = performance.now()
    reloj.velocidad = velocidad
    reloj.reproduciendo = estado === 'reproduciendo'
    // Al cambiar de velocidad o de estado, el reloj vivo conserva donde estaba.
    return () => {
      reloj.t = tiempoVivo(reloj)
      reloj.marca = performance.now()
      reloj.reproduciendo = false
    }
  }, [estado, velocidad])

  useEffect(() => {
    if (estado !== 'reproduciendo') return
    let anterior = performance.now()
    let fotograma = requestAnimationFrame(function avanzar(ahora) {
      fotograma = requestAnimationFrame(avanzar)
      if (ahora - anterior < FOTOGRAMA) return
      // Con la pestaña oculta no hay fotogramas: al volver no se salta lo no visto.
      const paso = (Math.min(ahora - anterior, 250) / 1000) * velocidad
      anterior = ahora
      const { jugadas, completo, cortado } = flujo.current
      const tope = jugadas[jugadas.length - 1]?.t ?? 0
      // Si el reloj alcanza a la descarga, espera.
      if (reloj.current < tope) mover(Math.min(reloj.current + paso, tope))
      else if (completo) setEstado('terminado')
      else if (cortado) setEstado('pausa')
    })
    return () => cancelAnimationFrame(fotograma)
  }, [estado, velocidad])

  /** Reproducir o pausar. Al terminar, vuelve a empezar. */
  function alternar() {
    if (estado === 'reproduciendo') return setEstado('pausa')
    if (!parar.current || flujo.current.cortado) descargar()
    if (estado === 'terminado') mover(0)
    setEstado('reproduciendo')
  }

  /** Adelanta o retrocede `segundos` de juego. */
  function saltar(segundos: number) {
    if (!parar.current) descargar()
    const { jugadas, completo } = flujo.current
    const tope = completo ? jugadas[jugadas.length - 1]!.t : Infinity
    const destino = Math.min(Math.max(reloj.current + segundos, 0), tope)
    mover(destino)
    setSalto((veces) => veces + 1)
    if (destino === tope) setEstado('terminado')
    else if (estado === 'sin-empezar' || estado === 'terminado') setEstado('pausa')
  }

  /** Salta al segundo de juego `destino` (el `t` de una alerta). */
  function saltarA(destino: number) {
    if (!parar.current) descargar()
    saltar(destino - reloj.current)
  }

  /**
   * Abre el replay en pausa en el `minuto` de juego (el que se canta: el 73' incluye hasta
   * el 73:59), con las alertas anteriores ya en el Vestuario. Pasado el final, abre al final.
   */
  function abrirEn(minuto: number, periodo?: number) {
    const pedida = (apertura.current = { minuto, periodo })
    if (!parar.current) return descargar()
    // Ya había una descarga: se resuelve con lo recibido, o espera a lo que falta.
    const { jugadas, completo } = flujo.current
    const i = jugadas.findIndex((jugada) => llega(jugada, pedida))
    if (i >= 0) cerrarApertura(jugadas[i - 1]?.t ?? 0, false)
    else if (completo) cerrarApertura(jugadas[jugadas.length - 1]?.t ?? 0, true)
  }

  const { jugadas, tiros, alertas, completo, cortado } = flujo.current
  const empezado = estado !== 'sin-empezar'
  const jugados = empezado ? hasta(jugadas, t) : 0
  const ventana = ventanaDe(velocidad)
  const tirados = tiros.slice(0, empezado ? hasta(tiros, t) : 0)
  const actual = jugados ? jugadas[jugados - 1] : undefined
  // El reloj sigue corriendo en las interrupciones, aunque no haya eventos.
  const segundos = actual && actual.minuto * 60 + actual.segundo + Math.floor(t - actual.t)
  const goles = tirados.filter((tiro) => tiro.periodo !== TANDA && esGol(tiro))
  const secuencia = useSecuenciaGol(goles, { t, ventana, salto })
  const momentos = flujo.current.momentos
  const momento = useMomentos(momentos.slice(0, empezado ? hasta(momentos, t) : 0), { t, ventana, salto })

  return {
    estado,
    velocidad,
    setVelocidad,
    alternar,
    saltar,
    saltarA,
    abrirEn,
    /** Segundo de juego que marca el reloj. */
    t,
    ventana,
    /** El momento del partido que se está viendo. */
    reloj:
      actual && segundos !== undefined
        ? { periodo: actual.periodo, minuto: Math.floor(segundos / 60), segundo: segundos % 60 }
        : undefined,
    /** El último evento jugado (el «actual» de la Vista 360); `undefined` sin empezar. */
    actual,
    /** Solo lo que aún puede verse: nunca el partido entero. */
    recientes: jugadas.slice(hasta(jugadas, t - ventana * DURA_GOL), jugados),
    /** Todos los tiros hasta ahora, sin la tanda. */
    tiros: tirados.filter((tiro) => tiro.periodo !== TANDA),
    /** Todos los goles hasta ahora. */
    goles,
    /** Los goles que ya cuentan en el marcador: sin los que aún esperan su secuencia. */
    golesVisibles: goles.filter((gol) => !secuencia.pendientes.has(gol.n)),
    /** La secuencia del gol: cuál se orquesta, cuál fue el último y cuáles esperan. */
    secuencia,
    /** La tarjeta o el cambio que El campo canta ahora mismo. */
    momento,
    /** Reloj del balón: se lee en `requestAnimationFrame`, no cambia con cada render. */
    vivo: vivo.current,
    alertas: alertas.slice(0, empezado ? hasta(alertas, t) : 0),
    /** Lo que el Analista ya ha explicado solo, por `claveDeAlerta`. */
    explicaciones: flujo.current.explicaciones,
    descargado: completo,
    cortado,
    /**
     * Si el partido tiene prórroga, por lo descargado (va por delante del reloj): la barra
     * y las marcas se miden sobre 120' desde el principio, no al llegar al 91'.
     */
    prorroga: (jugadas[jugadas.length - 1]?.periodo ?? 0) >= 3,
  }
}

export type Replay = ReturnType<typeof useReplay>
