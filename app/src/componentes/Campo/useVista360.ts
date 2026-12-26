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
  /** El evento actual no tiene foto: `foto` es la última, con menos opacidad. */
  sinImagen: boolean
}

const VACIO: Estado = { foto: null, anterior: null, sinImagen: false }

/**
 * La foto 360 del evento `eventoId`, con la última que hubo si el evento no tiene.
 * `eventoId` `undefined` es «aún no hay evento actual»; `null`, un evento sin id (sin foto).
 */
export function useFoto360(
  partidoId: number,
  eventoId: string | null | undefined,
  activo: boolean,
): Estado {
  const cache = useRef(new Map<string, Consulta<Foto360> | null>())
  const [estado, setEstado] = useState<Estado>(VACIO)

  useEffect(() => {
    cache.current.clear()
    setEstado(VACIO)
  }, [partidoId])

  useEffect(() => {
    if (!activo || eventoId === undefined) return
    let vigente = true
    const aplicar = (consulta: Consulta<Foto360> | null) => {
      if (!vigente) return
      setEstado((antes) => {
        const nueva = consulta?.datos ?? null
        if (!nueva) return { ...antes, anterior: null, sinImagen: true }
        if (antes.foto?.evento_id === nueva.evento_id) return { ...antes, sinImagen: false }
        return { foto: nueva, anterior: antes.foto, sinImagen: false }
      })
    }
    if (eventoId === null) {
      aplicar(null)
      return () => {
        vigente = false
      }
    }
    const guardada = cache.current.get(eventoId)
    if (guardada !== undefined) {
      aplicar(guardada)
      return () => {
        vigente = false
      }
    }
    const espera = window.setTimeout(() => {
      api.foto360(partidoId, eventoId).then(
        (consulta) => {
          cache.current.set(eventoId, consulta)
          aplicar(consulta)
        },
        // Un fallo de red no se guarda: se trata como «sin imagen» y se reintenta al volver.
        () => aplicar(null),
      )
    }, ESPERA_FOTO)
    return () => {
      vigente = false
      window.clearTimeout(espera)
    }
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
