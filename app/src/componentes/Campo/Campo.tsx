import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { minutoDeJuego } from '../../replay/juego'
import type { Replay } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Campo.module.css'
import Cesped from './Cesped'
import Jugadas from './Jugadas'
import { lados } from './lados'
import Red, { MINIMO_ENLACE } from './Red'
import Tiro from './Tiro'

const CAPAS = ['Jugadas', 'Tiros', 'Red de pases'] as const
type Capa = (typeof CAPAS)[number]

export default function Campo({ partido, replay }: { partido: Partido; replay: Replay }) {
  const { id, local, visitante } = partido
  const [capa, setCapa] = useState<Capa>('Jugadas')
  const [deRed, setDeRed] = useState(local)
  const colores = coloresPartido(local, visitante)
  const campo = lados(local, visitante, colores)
  const enRed = capa === 'Red de pases'
  // La red no depende del replay: se pide al abrir su capa.
  const red = useConsulta(
    async () => (enRed ? api.redPases(id, deRed) : null),
    enRed ? `${id}/${deRed}` : '',
  )

  const aviso = enRed
    ? red.error
      ? `No se ha podido cargar la red de pases. ${red.error}.`
      : !red.datos && 'Cargando la red de pases…'
    : replay.estado === 'sin-empezar' && 'Pulsa Reproducir para empezar el partido.'
  const ultimoGol = replay.goles[replay.goles.length - 1]

  // Resumen para lectores de pantalla: minuto, marcador y capa activa.
  const golesDe = (seleccion: string) =>
    replay.goles.filter((gol) => gol.seleccion === seleccion).length
  const estado =
    replay.estado !== 'sin-empezar' && replay.reloj
      ? `minuto ${minutoDeJuego(replay.reloj)}, marcador ${nombreSeleccion(local)} ${golesDe(local)}, ${nombreSeleccion(visitante)} ${golesDe(visitante)}`
      : 'el partido aún no ha empezado'
  const resumen = `El campo, capa ${capa}: ${estado}.`

  return (
    <>
      <div className={estilos.cabecera}>
        <h2>El campo</h2>
        <Opciones nombre="Capa">
          {CAPAS.map((nombre) => (
            <button
              key={nombre}
              type="button"
              aria-pressed={capa === nombre}
              onClick={() => setCapa(nombre)}
            >
              {nombre}
            </button>
          ))}
        </Opciones>
      </div>

      <div className={estilos.marco}>
        <svg viewBox="0 0 120 80" role="group" aria-label={resumen}>
          <Cesped />
          <text className={estilos.sentido} x={117} y={77} textAnchor="end">
            {sigla(local)} ataca →
          </text>
          <text className={estilos.sentido} x={3} y={77}>
            ← {sigla(visitante)} ataca
          </text>
          {capa === 'Jugadas' && <Jugadas replay={replay} lados={campo} />}
          {capa === 'Tiros' &&
            replay.tiros.map((tiro) => <Tiro key={tiro.n} tiro={tiro} lados={campo} />)}
          {enRed && red.datos && (
            <Red red={red.datos.datos} partidoId={id} seleccion={deRed} lados={campo} />
          )}
          {/* El destello del gol: solo cuando acaba de marcarse. */}
          {ultimoGol && replay.t - ultimoGol.t <= replay.ventana && (
            <rect key={ultimoGol.n} className={estilos.destello} width={120} height={80} />
          )}
        </svg>
        {aviso && <p className={estilos.aviso}>{aviso}</p>}
      </div>

      <div className={estilos.leyenda}>
        {enRed ? (
          <>
            <Opciones nombre="Selección de la red">
              {[local, visitante].map((seleccion) => (
                <button
                  key={seleccion}
                  type="button"
                  aria-pressed={deRed === seleccion}
                  onClick={() => setDeRed(seleccion)}
                >
                  <i className={estilos.punto} style={{ background: campo.colorDe(seleccion) }} />
                  {nombreSeleccion(seleccion)}
                </button>
              ))}
            </Opciones>
            <span>Número = dorsal</span>
            <span>Grosor = pases entre los dos ({MINIMO_ENLACE} o más)</span>
            <span>Hasta su primer cambio</span>
            {red.datos && <ChipFuente fuente={red.datos.fuente} />}
          </>
        ) : (
          <>
            {[local, visitante].map((seleccion) => (
              <span key={seleccion}>
                <i
                  className={estilos.punto}
                  style={
                    capa === 'Tiros'
                      ? { border: `1.5px solid ${campo.colorDe(seleccion)}` }
                      : { background: campo.colorDe(seleccion) }
                  }
                />
                {nombreSeleccion(seleccion)}
              </span>
            ))}
            <span>
              <i className={estilos.punto} style={{ background: 'var(--amarilla)' }} />
              Gol
            </span>
            <span>Tamaño = xG</span>
            {capa === 'Tiros' && <span>Círculo vacío = tiro sin gol</span>}
            {capa === 'Jugadas' && (
              <>
                <span>Flecha amarilla: tiro o pase previo</span>
                <span>Discontinua: pase fallado</span>
              </>
            )}
            <ChipFuente fuente={{ tabla: 'gold.evento', filtros: { partido_id: id } }} />
          </>
        )}
      </div>

      {enRed && red.datos && (
        <ul className={estilos.jugadores} aria-label={`Jugadores de ${nombreSeleccion(deRed)}`}>
          {red.datos.datos.nodos.map((nodo) => (
            <li key={nodo.jugador_id}>
              <Link
                to={`/partido/${id}/jugador/${nodo.jugador_id}`}
                aria-label={`Ver a ${nodo.jugador} en el partido`}
              >
                <b>{nodo.dorsal}</b>
                {nodo.jugador}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

function Opciones({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <div className={estilos.opciones} role="group" aria-label={nombre}>
      {children}
    </div>
  )
}
