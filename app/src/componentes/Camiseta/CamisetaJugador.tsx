// La camiseta pequeña de un jugador: la misma silueta que la de los agentes, con el color de
// su selección y su dorsal. Es decorativa: el nombre y el dorsal ya van en el texto de la fila.
import type { CSSProperties } from 'react'

import { textoSobre } from '../../estilos/selecciones'
import estilos from './Camiseta.module.css'
import { SILUETA } from './silueta'

interface Props {
  /** `null` si no fue titular, `0` si el origen no lo da (Wyscout): la camiseta va sin número. */
  dorsal: number | null
  color: string
  /** Lado en píxeles. */
  tamano?: number
}

export default function CamisetaJugador({ dorsal, color, tamano = 32 }: Props) {
  const estilo = { '--tela': color, '--rotulo': textoSobre(color) } as CSSProperties
  return (
    <svg
      className={estilos.camiseta}
      style={estilo}
      width={tamano}
      height={tamano}
      viewBox="0 0 48 48"
      aria-hidden="true"
    >
      <path className={`${estilos.tela} ${estilos.borde}`} d={SILUETA} />
      {!!dorsal && (
        <text className={estilos.dorsal} x="24" y="35">
          {dorsal}
        </text>
      )}
    </svg>
  )
}
