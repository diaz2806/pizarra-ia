import { Link } from 'react-router-dom'

import { datosSeleccion, nombreSeleccion, seleccionesDe } from '../../estilos/selecciones'
import { enDatos } from '../../torneos'
import { useTorneo } from '../../useTorneo'
import estilos from './Seleccion.module.css'

/** Aparte de Seleccion.tsx para que Inicio no arrastre el informe (react-markdown) a su bundle. */
export function Punto({ seleccion }: { seleccion: string }) {
  return (
    <i
      className={estilos.punto}
      style={{ background: datosSeleccion(seleccion)?.color }}
      aria-hidden="true"
    />
  )
}

/** Las selecciones del torneo elegido (24 de la Euro, 16 de la Copa América), por orden alfabético en español: la puerta de entrada a estas pantallas. */
export default function ListaSelecciones() {
  const { torneo, enlace } = useTorneo()
  const nombres = [...(torneo.selecciones ?? seleccionesDe(torneo.origen))].sort((a, b) =>
    nombreSeleccion(a).localeCompare(nombreSeleccion(b), 'es'),
  )
  return (
    <section className={`panel ${estilos.lista}`} aria-label="Selecciones">
      <h2>Selecciones</h2>
      <p className="sub">Informe, estilo de juego y ficha para preparar al rival.</p>
      <p className={estilos.accesos}>
        <Link to={enlace('/torneo')} className={estilos.enlace}>
          {enDatos(torneo)}
        </Link>
        <Link to={enlace('/rival')} className={estilos.enlace}>
          Preparar rival
        </Link>
      </p>
      <ul>
        {nombres.map((nombre) => (
          <li key={nombre}>
            <Link to={enlace(`/seleccion/${encodeURIComponent(nombre)}`)} className={estilos.enlace}>
              <Punto seleccion={nombre} />
              {nombreSeleccion(nombre)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
