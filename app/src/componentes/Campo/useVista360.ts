/** Datos de la «Vista 360» (ADR 0018): si el partido los tiene y la foto del evento actual. */
import { useEffect, useRef, useState } from 'react'

import { api, type Consulta, type Foto360, type Partido } from '../../api'
import { useConsulta } from '../../useConsulta'

/** Espera antes de pedir una foto: a ×30 los eventos pasan en milisegundos y no se piden todos. */
export const ESPERA_FOTO = 120
/** Lo que dura la foto anterior mientras se desvanece. */
export const DURA_TRANSICION = 280

/**
 * ¿Tiene el partido datos 360? Los partidos subidos (y los que Gold no cargó) no: sin ellos
 * el interruptor no aparece. Se mira si hay cifras de rivales superados, que salen de las fotos.
 */
export function useTiene360(partido: Pick<Partido, 'id' | 'origen'>): boolean {
  const subido = partido.origen === 'subido'
  const consulta = useConsulta(
    async () => (subido ? null : api.rivalesSuperados(partido.id)),
    subido ? '' : `360/${partido.id}`,
  )
  const datos = consulta.datos
  return !subido && !!datos && !datos.aviso && datos.datos.selecciones.length > 0
}

interface Estado {
  /** La última foto que se tuvo: la del evento actual o, si no la hay, la anterior. */
  foto: Foto360 | null
  /** La foto que acaba de ser sustituida: se desvanece mientras entra la nueva. */
  anterior: Foto360 | null
  /** El evento actual no tiene foto (comprobado): `foto` es la última, con menos opacidad. */
  sinImagen: boolean
  /**
   * `foto` no es la del evento actual: aún no ha llegado la suya (en el replay a ×10 o ×30
   * los eventos pasan más rápido que las fotos). Se pinta atenuada, sin aviso.
   */
  desfasada: boolean
}

const VACIO: Estado = { foto: null, anterior: null, sinImagen: false, desfasada: false }

/**
 * La foto 360 del evento `eventoId`, con la última que hubo si el evento no tiene.
 * `eventoId` `undefined` es «aún no hay evento actual»; `null`, un evento sin id (sin foto).
 *
 * Las fotos se piden como mucho una cada `ESPERA_FOTO` ms y siempre la del evento más
 * reciente (no se cancela la espera en cada evento: si no, reproduciendo no llegaría ninguna).
 */
export function useFoto360(
  partidoId: number,
  eventoId: string | null | undefined,
  activo: boolean,
): Estado {
  const cache = useRef(new Map<string, Consulta<Foto360> | null>())
  const [estado, setEstado] = useState<Estado>(VACIO)
  const actual = useRef(eventoId)
  const pendiente = useRef<string | null>(null)
  const temporizador = useRef<number | null>(null)
  actual.current = eventoId

  // Pone en el estado la consulta de `id`: si ya no es el evento actual, la foto queda
  // desfasada (atenuada); si no tiene foto y es el actual, «sin imagen».
  const aplicar = useRef((id: string | null, consulta: Consulta<Foto360> | null) => {
    setEstado((antes) => {
      const esActual = id === actual.current
      const nueva = consulta?.datos ?? null
      if (!nueva) return esActual ? { ...antes, anterior: null, sinImagen: true, desfasada: false } : antes
      if (antes.foto?.evento_id === nueva.evento_id) {
        return { ...antes, sinImagen: false, desfasada: !esActual }
      }
      return { foto: nueva, anterior: antes.foto, sinImagen: false, desfasada: !esActual }
    })
  })

  useEffect(() => {
    cache.current.clear()
    pendiente.current = null
    setEstado(VACIO)
  }, [partidoId])

  // Apagada, se olvida la última foto: al volver a encenderla no se ve una de otro minuto.
  useEffect(() => {
    if (!activo) setEstado(VACIO)
  }, [activo])

  useEffect(
    () => () => {
      if (temporizador.current !== null) window.clearTimeout(temporizador.current)
    },
    [],
  )

  useEffect(() => {
    if (!activo || eventoId === undefined) return
    if (eventoId === null) {
      aplicar.current(null, null)
      return
    }
    const guardada = cache.current.get(eventoId)
    if (guardada !== undefined) {
      aplicar.current(eventoId, guardada)
      return
    }
    // Mientras llega la suya, la foto que hay es de otro evento.
    setEstado((antes) =>
      antes.foto && antes.foto.evento_id !== eventoId ? { ...antes, desfasada: true } : antes,
    )
    pendiente.current = eventoId
    if (temporizador.current !== null) return
    temporizador.current = window.setTimeout(() => {
      temporizador.current = null
      const id = pendiente.current
      pendiente.current = null
      if (!id) return
      api.foto360(partidoId, id).then(
        (consulta) => {
          cache.current.set(id, consulta)
          aplicar.current(id, consulta)
        },
        // Un fallo de red no se guarda: se trata como «sin imagen» y se reintenta al volver.
        () => aplicar.current(id, null),
      )
    }, ESPERA_FOTO)
  }, [partidoId, eventoId, activo])

  // La foto anterior solo vive lo que dura el fundido.
  const idAnterior = estado.anterior?.evento_id
  useEffect(() => {
    if (idAnterior === undefined) return
    const espera = window.setTimeout(
      () => setEstado((antes) => (antes.anterior ? { ...antes, anterior: null } : antes)),
      DURA_TRANSICION,
    )
    return () => window.clearTimeout(espera)
  }, [idAnterior])

  return estado
}
