import { BANDERAS } from '../../estilos/banderas'
import estilos from './Bandera.module.css'

/**
 * Adorna a las siglas: quien la usa ya rotula el nombre de la selección.
 * Un equipo sin bandera (un club, una selección que no jugó la Euro) lleva un escudo
 * genérico propio, sin logos reales.
 */
export default function Bandera({ seleccion }: { seleccion: string }) {
  const trazos = BANDERAS[seleccion]
  if (!trazos) {
    return (
      <svg className={estilos.bandera} viewBox="0 0 30 20" aria-hidden="true" data-escudo="generico">
        <path
          d="M15 1.2 23.5 3.4V10.2C23.5 14.4 19.6 17.3 15 18.8 10.4 17.3 6.5 14.4 6.5 10.2V3.4Z"
          fill="var(--grada-alta)"
          stroke="var(--cal-tenue)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M15 1.8V18.2" stroke="var(--cal-tenue)" strokeWidth="0.8" opacity="0.6" />
        <path d="M7 9.6H23" stroke="var(--cal-tenue)" strokeWidth="0.8" opacity="0.6" />
      </svg>
    )
  }

  return (
    <svg className={estilos.bandera} viewBox="0 0 30 20" aria-hidden="true">
      {trazos.map(([d, color], i) => (
        <path key={i} d={d} fill={color} />
      ))}
    </svg>
  )
}
