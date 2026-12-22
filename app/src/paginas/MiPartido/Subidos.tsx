import { Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import Hueco from '../../componentes/Hueco/Hueco'
import { FASES, fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import estilos from './MiPartido.module.css'

/** «Partidos que has subido»: cada uno con su enlace y un botón de borrar con confirmación. */
export default function Subidos({ version }: { version: number }) {
  const { datos, error, reintentar } = useConsulta(() => api.listarSubidos(), `subidos:${version}`)
  const [aBorrar, setABorrar] = useState<Partido | null>(null)
  const [fallo, setFallo] = useState<string | null>(null)

  return (
    <section className={`panel ${estilos.subidos}`} aria-labelledby="subidos-titulo">
      <h2 id="subidos-titulo">Partidos que has subido</h2>
      {fallo && (
        <p className={estilos.errorBorrar} role="alert">
          {fallo}
        </p>
      )}
      {error ? (
        <Hueco
          estado="error"
          texto={`No se ha podido cargar la lista de partidos subidos. ${error}.`}
          alReintentar={reintentar}
        />
      ) : !datos ? (
        <Hueco forma="filas" texto="Cargando tus partidos…" />
      ) : datos.datos.length === 0 ? (
        <Hueco estado="vacio" texto="Aún no has subido ningún partido." />
      ) : (
        <ul className={estilos.listaSubidos}>
          {datos.datos.map((partido) => (
            <li key={partido.id}>
              <Link to={`/partido/${partido.id}`} className={estilos.enlaceSubido}>
                <strong>
                  {partido.local} {partido.goles_local}-{partido.goles_visitante} {partido.visitante}
                </strong>
                <span>
                  {fechaCorta(partido.fecha)} {partido.fecha.slice(0, 4)} · {FASES[partido.fase] ?? partido.fase}
                </span>
              </Link>
              <button
                type="button"
                className={estilos.borrar}
                aria-label={`Borrar ${partido.local} - ${partido.visitante}`}
                onClick={() => {
                  setFallo(null)
                  setABorrar(partido)
                }}
              >
                <Trash2 size={18} aria-hidden="true" />
                Borrar
              </button>
            </li>
          ))}
        </ul>
      )}
      <ConfirmarBorrado
        partido={aBorrar}
        alCancelar={() => setABorrar(null)}
        alBorrar={async (partido) => {
          try {
            await api.borrarSubido(partido.id)
            setABorrar(null)
            reintentar()
          } catch (e) {
            setABorrar(null)
            setFallo(`No se ha podido borrar el partido. ${e instanceof Error ? e.message : ''}`.trim())
          }
        }}
      />
    </section>
  )
}

/**
 * Diálogo propio (nunca `confirm()`): un `<dialog>` modal con el foco dentro, Esc que
 * cancela y el foco de vuelta en la página al cerrarse. Se abre cuando hay un `partido`.
 */
function ConfirmarBorrado({
  partido,
  alCancelar,
  alBorrar,
}: {
  partido: Partido | null
  alCancelar: () => void
  alBorrar: (partido: Partido) => Promise<void>
}) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const [borrando, setBorrando] = useState(false)

  useEffect(() => {
    const el = dialogo.current
    if (!el) return
    if (partido && !el.open) el.showModal()
    if (!partido && el.open) el.close()
  }, [partido])

  return (
    <dialog
      ref={dialogo}
      className={estilos.dialogo}
      aria-labelledby="borrar-titulo"
      aria-describedby="borrar-texto"
      onCancel={(e) => {
        e.preventDefault()
        if (!borrando) alCancelar()
      }}
      onClick={(e) => e.target === e.currentTarget && !borrando && alCancelar()}
    >
      <div className={estilos.dialogoContenido}>
        <h2 id="borrar-titulo">¿Borrar este partido?</h2>
        <p id="borrar-texto">
          {partido ? `${partido.local} - ${partido.visitante}` : ''} dejará de estar en TacticFox,
          con sus métricas y alertas. Tus ficheros originales no se tocan.
        </p>
        <div className={estilos.dialogoAcciones}>
          <button type="button" className={estilos.boton} onClick={alCancelar} disabled={borrando} autoFocus>
            Cancelar
          </button>
          <button
            type="button"
            className={`${estilos.boton} ${estilos.peligro}`}
            disabled={borrando || !partido}
            onClick={async () => {
              if (!partido) return
              setBorrando(true)
              await alBorrar(partido)
              setBorrando(false)
            }}
          >
            {borrando ? 'Borrando…' : 'Sí, borrar'}
          </button>
        </div>
      </div>
    </dialog>
  )
}
