import { BANDERAS } from '../../estilos/banderas'
import estilos from './Bandera.module.css'

/** Adorna a las siglas: quien la usa ya rotula el nombre de la selección. */
export default function Bandera({ seleccion }: { seleccion: string }) {
  const trazos = BANDERAS[seleccion]
  if (!trazos) return null

  return (
    <svg className={estilos.bandera} viewBox="0 0 30 20" aria-hidden="true">
      {trazos.map(([d, color], i) => (
        <path key={i} d={d} fill={color} />
      ))}
    </svg>
  )
}
