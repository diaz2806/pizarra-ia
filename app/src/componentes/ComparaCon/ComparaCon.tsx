import { GitCompare } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../api'
import { agruparCandidatos, rutaComparar } from '../../paginas/Comparar/lectura'
import { nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import Bandera from '../Bandera/Bandera'
import Hueco from '../Hueco/Hueco'
import estilos from './ComparaCon.module.css'

interface Props {
  partidoId: number
  jugadorId: number
  local: string
  visitante: string
}

/**
 * «Comparar con…»: un botón que abre un diálogo con los jugadores del partido agrupados por
 * selección. Cada uno enlaza a la comparación. Es un `<dialog>` modal: el foco se queda
 * dentro, Esc lo cierra y el foco vuelve al botón.
 */
export default function ComparaCon({ partidoId, jugadorId, local, visitante }: Props) {
  const [abierto, setAbierto] = useState(false)
  const dialogo = useRef<HTMLDialogElement>(null)
  const boton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const el = dialogo.current
    if (!el) return
    if (abierto && !el.open) el.showModal()
    if (!abierto && el.open) el.close()
  }, [abierto])

  const cerrar = () => {
    setAbierto(false)
    boton.current?.focus()
  }

  return (
    <>
      <button
        ref={boton}
        type="button"
        className={estilos.abrir}
        aria-haspopup="dialog"
        onClick={() => setAbierto(true)}
      >
        <GitCompare size={16} aria-hidden="true" />
        Comparar con…
      </button>
      <dialog
        ref={dialogo}
        className={estilos.dialogo}
        aria-labelledby="comparar-titulo"
        onClose={cerrar}
        onClick={(e) => e.target === e.currentTarget && cerrar()}
      >
        <div className={estilos.contenido}>
          <div className={estilos.encabezado}>
            <h2 id="comparar-titulo">Comparar con…</h2>
            <button type="button" className={estilos.cerrar} onClick={cerrar}>
              Cerrar
            </button>
          </div>
          {abierto && (
            <Lista partidoId={partidoId} jugadorId={jugadorId} local={local} visitante={visitante} />
          )}
        </div>
      </dialog>
    </>
  )
}

function Lista({ partidoId, jugadorId, local, visitante }: Props) {
  const { datos, error, reintentar } = useConsulta(async () => {
    const [redLocal, redVisitante, xt] = await Promise.all([
      api.redPases(partidoId, local),
      api.redPases(partidoId, visitante),
      api.xtJugadores(partidoId),
    ])
    return agruparCandidatos(
      { local, visitante },
      { [local]: redLocal.datos.nodos, [visitante]: redVisitante.datos.nodos },
      xt.datos,
      jugadorId,
    )
  }, `${partidoId}/${jugadorId}`)

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar la lista de jugadores. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (!datos) return <Hueco forma="filas" texto="Cargando jugadores…" />

  return (
    <div className={estilos.grupos}>
      {datos.map(({ seleccion, jugadores }) => (
        <section key={seleccion} aria-labelledby={`grupo-${seleccion}`}>
          <h3 id={`grupo-${seleccion}`} className={estilos.seleccion}>
            <Bandera seleccion={seleccion} />
            {nombreSeleccion(seleccion)}
          </h3>
          {jugadores.length === 0 ? (
            <p className={estilos.vacio}>Sin jugadores en los datos.</p>
          ) : (
            <ul>
              {jugadores.map((j) => (
                <li key={j.jugador_id}>
                  <Link to={rutaComparar(partidoId, jugadorId, j.jugador_id)}>
                    <span className={estilos.dorsal}>{j.dorsal ?? '·'}</span>
                    {j.jugador}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </div>
  )
}
