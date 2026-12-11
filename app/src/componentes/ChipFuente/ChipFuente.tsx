import type { Fuente } from '../../api'
import estilos from './ChipFuente.module.css'

/** La fuente de una cifra, a un clic. */
export default function ChipFuente({ fuente }: { fuente: Fuente }) {
  const filtros = Object.entries(fuente.filtros)

  return (
    <details className={estilos.chip}>
      <summary>Fuente: {fuente.tabla}</summary>
      <p>
        {filtros.length
          ? filtros.map(([clave, valor]) => `${clave} = ${valor}`).join(', ')
          : 'Sin filtros: toda la tabla.'}
      </p>
    </details>
  )
}
