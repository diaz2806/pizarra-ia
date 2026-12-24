import { Pause, Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import { nombreVisible } from '../../estilos/nombres'
import { nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import { datosDelTorneo } from './datosTorneo'
import estilos from './DatoTorneo.module.css'

/** Cada cuántos ms pasa al siguiente dato. */
const CADA = 6000

const pocoMovimiento = () =>
  typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

const NOMBRES = { seleccion: nombreSeleccion, jugador: nombreVisible }

/**
 * «Dato del torneo»: una franja que rota cada 6 s por cuatro datos de `/torneo`. Se puede
 * pausar y, con `prefers-reduced-motion`, no rota sola (los puntos permiten elegir). Si los
 * datos del torneo no llegan, no se pinta: Inicio sigue siendo útil sin ella.
 */
export default function DatoTorneo() {
  const ranking = useConsulta(() => api.rankingTorneo(), 'torneo-ranking')
  const goleadores = useConsulta(() => api.goleadoresTorneo(), 'torneo-goleadores')
  const [indice, setIndice] = useState(0)
  const [pausado, setPausado] = useState(pocoMovimiento)

  const datos = datosDelTorneo(ranking.datos, goleadores.datos, NOMBRES)
  const total = datos.length

  useEffect(() => {
    if (pausado || total < 2) return
    const id = window.setInterval(() => setIndice((i) => (i + 1) % total), CADA)
    return () => window.clearInterval(id)
  }, [pausado, total, indice])

  if (total === 0) return null
  const dato = datos[indice % total]!

  return (
    <section className={`panel ${estilos.franja}`} aria-label="Dato del torneo" data-dato-torneo>
      <div className={estilos.cuerpo} aria-live={pausado ? 'polite' : 'off'}>
        <p className={estilos.titulo}>{dato.titulo}</p>
        <Link to={dato.enlace} className={estilos.dato} key={dato.clave}>
          <Bandera seleccion={dato.seleccion} />
          <strong className={estilos.quien}>{dato.quien}</strong>
          <span className={estilos.cifra}>{dato.cifra}</span>
        </Link>
      </div>
      <div className={estilos.mandos}>
        <ChipFuente fuente={dato.fuente} />
        {total > 1 && (
          <>
            <ol className={estilos.puntos} aria-label="Datos del torneo">
              {datos.map((d, i) => (
                <li key={d.clave}>
                  <button
                    type="button"
                    className={i === indice % total ? estilos.activo : undefined}
                    aria-label={d.titulo}
                    aria-current={i === indice % total}
                    onClick={() => setIndice(i)}
                  />
                </li>
              ))}
            </ol>
            <button
              type="button"
              className={estilos.pausa}
              aria-pressed={pausado}
              aria-label={pausado ? 'Reanudar los datos del torneo' : 'Pausar los datos del torneo'}
              onClick={() => setPausado((p) => !p)}
            >
              {pausado ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
            </button>
          </>
        )}
      </div>
    </section>
  )
}
