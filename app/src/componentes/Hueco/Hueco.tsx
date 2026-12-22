import type { ReactNode } from 'react'

import estilos from './Hueco.module.css'

/** Forma del esqueleto de carga: la de lo que va a llegar. */
export type Forma = 'linea' | 'campo' | 'barras' | 'filas' | 'tarjetas' | 'reloj'

type Props = {
  /** `cargando` (por defecto), `vacio` o `error`. */
  estado?: 'cargando' | 'vacio' | 'error'
  texto: string
  /** Explicación secundaria, p. ej. «puede tardar unos minutos». */
  detalle?: string
  /** Forma del esqueleto mientras carga; `linea` (una barra) por defecto. */
  forma?: Forma
  /** En `error`, enseña el botón «Reintentar». */
  alReintentar?: () => void
  /** Enlaces u otras acciones tras el texto. */
  children?: ReactNode
  clase?: string
}

/** Qué hacer ante un error si la pantalla no da otra indicación. */
const DETALLE_ERROR = 'Comprueba la conexión y vuelve a intentarlo.'

const ALTURAS_BARRAS = [40, 62, 30, 78, 55, 90, 48, 70, 35, 64, 82, 44]

function Esqueleto({ forma }: { forma: Forma }) {
  switch (forma) {
    case 'campo':
      return (
        <svg className={`${estilos.forma} ${estilos.campo}`} viewBox="0 0 120 80" aria-hidden="true">
          <rect className={estilos.fondo} x="0" y="0" width="120" height="80" />
          <g className={estilos.lineas}>
            <rect x="2" y="2" width="116" height="76" />
            <line x1="60" y1="2" x2="60" y2="78" />
            <circle cx="60" cy="40" r="9" />
            <rect x="2" y="22" width="16" height="36" />
            <rect x="102" y="22" width="16" height="36" />
          </g>
        </svg>
      )
    case 'barras':
      return (
        <span className={`${estilos.forma} ${estilos.barras}`} aria-hidden="true">
          {ALTURAS_BARRAS.map((alto, i) => (
            <i key={i} className={estilos.bloque} style={{ height: `${alto}%` }} />
          ))}
        </span>
      )
    case 'filas':
      return (
        <span className={`${estilos.forma} ${estilos.filas}`} aria-hidden="true">
          {[0, 1, 2, 3, 4].map((i) => (
            <span key={i} className={estilos.fila}>
              <i className={`${estilos.bloque} ${estilos.etiqueta}`} />
              <i className={`${estilos.bloque} ${estilos.valor}`} />
            </span>
          ))}
        </span>
      )
    case 'tarjetas':
      return (
        <span className={`${estilos.forma} ${estilos.tarjetas}`} aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <span key={i} className={estilos.tarjeta}>
              <i className={`${estilos.bloque} ${estilos.cabeza}`} />
              <i className={`${estilos.bloque} ${estilos.cuerpo}`} />
            </span>
          ))}
        </span>
      )
    case 'reloj':
      return <i className={`${estilos.bloque} ${estilos.reloj}`} aria-hidden="true" />
    default:
      return <span className={estilos.esqueleto} aria-hidden="true" />
  }
}

/**
 * Sitio reservado para lo que aún no está: cargando (`role=status`, con esqueleto de la
 * `forma` de lo que llega), vacío (`role=status`) o error (`role=alert`, con «Reintentar»).
 * Con una forma distinta de `linea` el texto queda solo para lectores de pantalla.
 */
export default function Hueco({
  estado = 'cargando',
  texto,
  detalle,
  forma = 'linea',
  alReintentar,
  children,
  clase,
}: Props) {
  const conForma = estado === 'cargando' && forma !== 'linea'
  const clases = [estilos.hueco, estilos[estado], conForma && estilos.sinMarco, clase]
    .filter(Boolean)
    .join(' ')
  return (
    <div
      className={clases}
      role={estado === 'error' ? 'alert' : 'status'}
      data-forma={conForma ? forma : undefined}
    >
      {estado === 'cargando' && <Esqueleto forma={forma} />}
      <p className={conForma ? 'solo-lectores' : estilos.texto}>{texto}</p>
      {(detalle ?? (estado === 'error' && alReintentar ? DETALLE_ERROR : undefined)) && (
        <p className={estilos.detalle}>{detalle ?? DETALLE_ERROR}</p>
      )}
      {estado === 'error' && alReintentar && (
        <button type="button" className={estilos.reintentar} onClick={alReintentar}>
          Reintentar
        </button>
      )}
      {children}
    </div>
  )
}
