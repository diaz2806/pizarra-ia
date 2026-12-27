import { TORNEOS } from '../../torneos'
import { useTorneo } from '../../useTorneo'
import estilos from './SelectorTorneo.module.css'

/**
 * Control segmentado «Euro 2024 | Copa América 2024» (ADR 0016). El torneo vive en la URL
 * (`?torneo=`): recargar o compartir el enlace conserva la elección.
 */
export default function SelectorTorneo() {
  const { torneo, elegir } = useTorneo()
  return (
    <div className={estilos.selector} role="group" aria-label="Torneo" data-selector-torneo>
      {TORNEOS.map(({ origen, nombre }) => (
        <button
          key={origen}
          type="button"
          className={origen === torneo.origen ? `${estilos.opcion} ${estilos.activa}` : estilos.opcion}
          aria-pressed={origen === torneo.origen}
          onClick={() => elegir(origen)}
        >
          {nombre}
        </button>
      ))}
    </div>
  )
}
