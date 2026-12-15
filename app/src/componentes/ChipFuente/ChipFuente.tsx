import { Info } from 'lucide-react'

import type { Fuente } from '../../api'
import { useRegistrarFuente } from '../FuentesVista/FuentesVista'
import estilos from './ChipFuente.module.css'

/** Los filtros de una fuente en una frase. */
export function describirFiltros(fuente: Fuente): string {
  const filtros = Object.entries(fuente.filtros)
  return filtros.length
    ? filtros.map(([clave, valor]) => `${clave} = ${valor}`).join(', ')
    : 'Sin filtros: toda la tabla.'
}

/**
 * La fuente de una cifra, a un clic: un icono ⓘ que despliega la tabla de Gold y sus
 * filtros. Además la apunta en «Fuentes de esta vista», al pie de la página.
 */
export default function ChipFuente({ fuente }: { fuente: Fuente }) {
  useRegistrarFuente(fuente)

  return (
    <details className={estilos.fuente}>
      <summary aria-label={`Fuente: ${fuente.tabla}`} title={`Fuente: ${fuente.tabla}`}>
        <Info size={15} aria-hidden="true" />
      </summary>
      <div className={estilos.detalle}>
        <p className={estilos.tabla}>{fuente.tabla}</p>
        <p>{describirFiltros(fuente)}</p>
      </div>
    </details>
  )
}
