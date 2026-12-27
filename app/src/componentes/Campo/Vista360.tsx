import type { Foto360 } from '../../api'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/**
 * La «Vista 360» (ADR 0018): todos los jugadores que se ven en cámara en el evento actual.
 * Los compañeros llevan el color de la selección del evento, los rivales el de la otra; el
 * portero, un borde claro; quien hace el evento, un aro amarillo. Lo que la cámara no abarca
 * queda apagado: fuera del área visible no hay datos, no «no hay jugadores».
 */
export default function Vista360({
  foto,
  anterior,
  sinImagen,
  lados,
}: {
  foto: Foto360 | null
  anterior: Foto360 | null
  /** El evento actual no tiene foto: se deja la última con menos opacidad. */
  sinImagen: boolean
  lados: Lados
}) {
  return (
    <g data-vista360 pointerEvents="none" aria-hidden="true">
      {anterior && <Foto key={anterior.evento_id} foto={anterior} lados={lados} clase={estilos.fotoSale} />}
      {foto && (
        <Foto
          key={foto.evento_id}
          foto={foto}
          lados={lados}
          clase={sinImagen ? estilos.fotoAtenuada : estilos.fotoEntra}
          atenuada={sinImagen}
        />
      )}
    </g>
  )
}

function Foto({
  foto,
  lados,
  clase,
  atenuada = false,
}: {
  foto: Foto360
  lados: Lados
  clase?: string
  atenuada?: boolean
}) {
  const proyectar = (x: number, y: number) => lados.punto(foto.seleccion, x, y)
  const rival = foto.seleccion === lados.local ? lados.visitante : lados.local
  const area = foto.area_visible?.map(([x, y]) => proyectar(x, y).join(' ')).join('L')
  return (
    <g className={clase} data-foto-360={foto.evento_id} data-atenuada={atenuada || undefined}>
      {area && (
        <>
          {/* Lo de fuera de cámara, apagado: el campo entero menos el polígono. */}
          <path className={estilos.fueraDeCamara} d={`M0 0H120V80H0Z M${area}Z`} fillRule="evenodd" />
          <path className={estilos.dentroDeCamara} d={`M${area}Z`} />
        </>
      )}
      {foto.jugadores.map((jugador, i) => {
        const [x, y] = proyectar(jugador.x, jugador.y)
        const color = lados.colorDe(jugador.companero ? foto.seleccion : rival)
        return (
          <g key={i} transform={`translate(${x.toFixed(2)} ${y.toFixed(2)})`} data-lado={jugador.companero ? 'companero' : 'rival'}>
            {jugador.actor && <circle className={estilos.actor360} />}
            <circle
              className={`${estilos.jugador360} ${jugador.portero ? estilos.portero360 : ''}`}
              fill={color}
            />
          </g>
        )
      })}
    </g>
  )
}
