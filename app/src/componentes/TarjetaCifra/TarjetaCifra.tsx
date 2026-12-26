import type { Fuente } from '../../api'
import ChipFuente from '../ChipFuente/ChipFuente'
import Contador from '../Contador/Contador'
import estilos from './TarjetaCifra.module.css'

/** La tarjeta de cifra de Jugador y Selección: nombre y ⓘ arriba, cifra con contador, nota debajo.
 *  Va dentro de una lista `<ul className={estilosTarjetas} data-tarjetas>` para la entrada escalonada. */
export default function TarjetaCifra({
  nombre,
  valor,
  nota,
  fuente,
}: {
  nombre: string
  valor: string
  nota?: string
  fuente: Fuente
}) {
  return (
    <li className={estilos.tarjeta}>
      <div className="con-fuente">
        <h3>{nombre}</h3>
        <ChipFuente fuente={fuente} />
      </div>
      <p className={estilos.valor}>
        <Contador valor={valor} />
      </p>
      {nota && <p className={estilos.nota}>{nota}</p>}
    </li>
  )
}
