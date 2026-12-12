import type { ReactNode } from 'react'

import estilos from './Hueco.module.css'

type Props = {
  /** `cargando` (por defecto), `vacio` o `error`. */
  estado?: 'cargando' | 'vacio' | 'error'
  texto: string
  /** Explicación secundaria, p. ej. «puede tardar unos minutos». */
  detalle?: string
  /** En `error`, enseña el botón «Reintentar». */
  alReintentar?: () => void
  /** Enlaces u otras acciones tras el texto. */
  children?: ReactNode
  clase?: string
}

/**
 * Sitio reservado para lo que aún no está: cargando (`role=status`, con esqueleto),
 * vacío (`role=status`) o error (`role=alert`, con «Reintentar»).
 */
export default function Hueco({ estado = 'cargando', texto, detalle, alReintentar, children, clase }: Props) {
  const clases = [estilos.hueco, estilos[estado], clase].filter(Boolean).join(' ')
  return (
    <div className={clases} role={estado === 'error' ? 'alert' : 'status'}>
      {estado === 'cargando' && <span className={estilos.esqueleto} aria-hidden="true" />}
      <p className={estilos.texto}>{texto}</p>
      {detalle && <p className={estilos.detalle}>{detalle}</p>}
      {estado === 'error' && alReintentar && (
        <button type="button" className={estilos.reintentar} onClick={alReintentar}>
          Reintentar
        </button>
      )}
      {children}
    </div>
  )
}
