import { Link } from 'react-router-dom'

import { datosSeleccion, nombreSeleccion, SELECCIONES } from '../../estilos/selecciones'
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

/** Las 24 selecciones, por orden alfabético en español: la puerta de entrada a estas pantallas. */
export default function ListaSelecciones() {
  const nombres = Object.keys(SELECCIONES).sort((a, b) =>
    nombreSeleccion(a).localeCompare(nombreSeleccion(b), 'es'),
  )
  return (
    <section className={`panel ${estilos.lista}`} aria-label="Selecciones">
      <h2>Selecciones</h2>
      <p className="sub">Informe, estilo de juego y ficha para preparar al rival.</p>
      <p className={estilos.accesos}>
        <Link to="/torneo" className={estilos.enlace}>
          La Euro en datos
        </Link>
        <Link to="/rival" className={estilos.enlace}>
          Preparar rival
        </Link>
      </p>
      <ul>
        {nombres.map((nombre) => (
          <li key={nombre}>
            <Link to={`/seleccion/${encodeURIComponent(nombre)}`} className={estilos.enlace}>
              <Punto seleccion={nombre} />
              {nombreSeleccion(nombre)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
