import { useEffect, useState } from 'react'
import { api, type Partido, type TiroDePartido } from '../../api'
import { coloresPartido, nombreSeleccion } from '../../estilos/selecciones'
import type { Jugada } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import ChipFuente from '../ChipFuente/ChipFuente'
import Cesped from '../Campo/Cesped'
import { lados, type Lados } from '../Campo/lados'
import Tiro from '../Campo/Tiro'
import Hueco from '../Hueco/Hueco'
import estilos from '../Campo/Campo.module.css'

/** `Tiro` pinta jugadas del replay: un tiro del partido se presenta como una de ellas. */
const comoJugada = (tiro: TiroDePartido, n: number): Jugada => ({
  ...tiro,
  tipo: 'Shot',
  fin_x: null,
  fin_y: null,
  n,
  t: 0,
})

const CONSULTA_MOVIL = '(max-width: 480px)'

/** `true` con la pantalla de 480 px o menos (sigue los cambios de tamaño). */
function useEstrecho() {
  const [estrecho, setEstrecho] = useState(
    () => typeof window.matchMedia === 'function' && window.matchMedia(CONSULTA_MOVIL).matches,
  )
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const medios = window.matchMedia(CONSULTA_MOVIL)
    const alCambiar = () => setEstrecho(medios.matches)
    medios.addEventListener('change', alCambiar)
    return () => medios.removeEventListener('change', alCambiar)
  }, [])
  return estrecho
}

/** Todos los tiros del partido sobre el campo, con el área proporcional al xG. */
export default function MapaTiros({ partido }: { partido: Partido }) {
  const { id, local, visitante } = partido
  const { datos, error, reintentar } = useConsulta(() => api.tiros(id), id)
  const colores = coloresPartido(local, visitante)
  const campo = lados(local, visitante, colores)
  const estrecho = useEstrecho()
  const [elegido, setElegido] = useState<'statsbomb' | 'propio'>('statsbomb')
  // En móvil cada selección se dibuja en su propio medio campo, atacando hacia x = 120: sin invertir.
  const mismaMitad: Lados = { ...campo, punto: (_seleccion, x, y) => [x, y] }

  const titulo = (
    <div className="con-fuente">
      <h2>
        Mapa de tiros<span className="sub">todo el partido</span>
      </h2>
      {datos && <ChipFuente fuente={datos.fuente} />}
    </div>
  )

  if (error)
    return (
      <>
        {titulo}
        <Hueco
          estado="error"
          texto={`No se han podido cargar los tiros. ${error}.`}
          alReintentar={reintentar}
        />
      </>
    )
  if (!datos)
    return (
      <>
        {titulo}
        <Hueco forma="campo" texto="Cargando los tiros…" />
      </>
    )
  if (datos.datos.length === 0)
    return (
      <>
        {titulo}
        <Hueco estado="vacio" texto="Este partido no tiene tiros registrados." />
      </>
    )

  // xG de cada tiro (ADR 0017): el de StatsBomb; sin él (Wyscout), el propio. En la final de
  // la Euro, que tiene los dos, un interruptor elige cuál se dibuja.
  const hayPropio = datos.datos.some((tiro) => tiro.xg_propio != null)
  const sinStatsBomb = datos.datos.every((tiro) => tiro.xg === null)
  const conInterruptor = hayPropio && !sinStatsBomb && partido.fase === 'Final' && partido.origen !== 'subido'
  const usaPropio = conInterruptor && elegido === 'propio'
  // Con el interruptor en «xG propio», todos el propio; si no, cada tiro el de StatsBomb y,
  // sin él, el propio (como `fuente_xg` en la API): un partido mixto no pierde ningún xG.
  const tiros = datos.datos.map((tiro) => ({
    ...tiro,
    xg: usaPropio ? (tiro.xg_propio ?? null) : (tiro.xg ?? tiro.xg_propio ?? null),
  }))
  const goles = tiros.filter((tiro) => tiro.es_gol).length
  const resumen = `Mapa de tiros: ${tiros.length} tiros y ${goles} goles. Cada selección ataca hacia la portería rival.`

  return (
    <>
      {titulo}
      {conInterruptor && (
        <div role="group" aria-label="Modelo de xG" className={estilos.opciones}>
          {(['statsbomb', 'propio'] as const).map((opcion) => (
            <button
              key={opcion}
              type="button"
              aria-pressed={elegido === opcion}
              onClick={() => setElegido(opcion)}
            >
              {opcion === 'statsbomb' ? 'xG StatsBomb' : 'xG propio'}
            </button>
          ))}
        </div>
      )}
      <div className={estilos.marco}>
        {estrecho ? (
          // Móvil: solo la mitad que ataca cada selección, una encima de otra (local arriba).
          <svg
            viewBox="60 0 60 160"
            style={{ aspectRatio: '60 / 160' }}
            role="img"
            aria-label={resumen}
          >
            {[local, visitante].map((seleccion, fila) => (
              <g key={seleccion} transform={`translate(0 ${fila * 80})`}>
                <Cesped />
                {tiros.map((tiro, i) =>
                  tiro.seleccion === seleccion ? (
                    <Tiro key={i} tiro={comoJugada(tiro, i)} lados={mismaMitad} legible />
                  ) : null,
                )}
              </g>
            ))}
          </svg>
        ) : (
          <svg viewBox="0 0 120 80" role="img" aria-label={resumen}>
            <Cesped />
            {tiros.map((tiro, i) => (
              <Tiro key={i} tiro={comoJugada(tiro, i)} lados={campo} />
            ))}
          </svg>
        )}
      </div>
      <div className={estilos.leyenda}>
        {[local, visitante].map((seleccion) => (
          <span key={seleccion}>
            <i
              className={estilos.punto}
              style={{ border: `1.5px solid ${campo.colorDe(seleccion)}` }}
            />
            {nombreSeleccion(seleccion)}
          </span>
        ))}
        <span>
          <i className={estilos.punto} style={{ background: 'var(--amarilla)' }} />
          Gol
        </span>
        <span>Tamaño = {usaPropio || (sinStatsBomb && hayPropio) ? 'xG propio (modelo de TacticFox)' : 'xG'}</span>
        {tiros.some((tiro) => tiro.xg === null) && <span>Trazo discontinuo = sin xG (tamaño fijo)</span>}
        <span>Círculo vacío = tiro sin gol</span>
      </div>
    </>
  )
}
