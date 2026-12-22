import type { Respuesta } from '../../api'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Vestuario.module.css'

/** Motivo por el que el Crítico no da por buena una respuesta. */
function motivo({ veredicto }: Respuesta): string {
  const { cifras_sin_respaldo: sinRespaldo } = veredicto
  return sinRespaldo.length
    ? `No hay datos que respalden: ${sinRespaldo.join(', ')}.`
    : 'No se ha podido comprobar la respuesta con los datos.'
}

/** El sello VAR del Crítico: verificado con sus fuentes, o sin verificar con el motivo. */
export default function Sello({
  respuesta,
  sinFuentes = false,
}: {
  respuesta: Respuesta
  /** Rótulo del modo televisión (T1003): solo el sello, sin los chips de fuente pulsables. */
  sinFuentes?: boolean
}) {
  const verificada = respuesta.verificada
  return (
    <div className={estilos.var}>
      <span className={`${estilos.sello} ${verificada ? estilos.ok : estilos.no}`}>
        <svg viewBox="0 0 18 18" aria-hidden="true">
          <rect x="1.5" y="3" width="15" height="10" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path
            d={verificada ? 'M5.5 8l2.2 2.2L12.5 5.5' : 'M6 5.5l6 5M12 5.5l-6 5'}
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
          />
          <path d="M7 15.5h4" stroke="currentColor" strokeWidth="1.5" />
        </svg>
        Revisado: {verificada ? 'verificado' : 'sin verificar'}
      </span>
      {verificada ? (
        !sinFuentes &&
        respuesta.fuentes.map((fuente, i) => <ChipFuente key={i} fuente={fuente} />)
      ) : (
        <span className="sub">{motivo(respuesta)}</span>
      )}
    </div>
  )
}
