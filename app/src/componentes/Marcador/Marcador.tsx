import type { Consulta, Partido } from '../../api'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { FASES, fechaLarga } from '../../fechas'
import { minutoDeJuego } from '../../replay/juego'
import type { Jugada, Replay } from '../../replay/useReplay'
import Bandera from '../Bandera/Bandera'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Marcador.module.css'
import { nombreCorto } from '../../estilos/nombres'

/** Rótulo de televisión: el resultado final y, con el replay en marcha, el del momento. */
export default function Marcador({
  partido,
  replay,
  tele = false,
}: {
  partido: Consulta<Partido>
  replay: Replay
  /** Modo televisión (T1003): el mismo rótulo, más grande y sin pegarse al borde. */
  tele?: boolean
}) {
  const { id, local, visitante, fase, fecha } = partido.datos
  const [colorLocal, colorVisitante] = coloresPartido(local, visitante)
  // Si el replay no ha llegado a empezar por un error, no se enseña un 0–0 falso.
  const enReplay = replay.estado !== 'sin-empezar' && !(replay.cortado && !replay.reloj)
  // La cifra y el goleador esperan a la secuencia del gol (~0,9 s): el campo dibuja antes.
  const golesDe = (seleccion: string) =>
    replay.golesVisibles.filter((gol) => gol.seleccion === seleccion)
  const autor = enReplay ? replay.secuencia.ultimo : undefined
  const golesLocal = enReplay ? golesDe(local).length : partido.datos.goles_local
  const golesVisitante = enReplay ? golesDe(visitante).length : partido.datos.goles_visitante

  // La tanda es lo último del partido: se enseña con el resultado final y al acabar el replay,
  // no mientras corren los minutos. No suma al resultado.
  const { penaltis_local: penaltisLocal, penaltis_visitante: penaltisVisitante } = partido.datos
  const tanda =
    penaltisLocal != null &&
    penaltisVisitante != null &&
    (!enReplay || replay.estado === 'terminado')
      ? { local: penaltisLocal, visitante: penaltisVisitante }
      : undefined
  const pasa = tanda && (tanda.local > tanda.visitante ? local : visitante)

  const goleadores = (goles: Jugada[]) =>
    goles.length > 0 && (
      <ul className={estilos.goleadores}>
        {goles.map((gol) => (
          <li key={gol.n}>
            {gol.tipo === 'Own Goal For' ? 'En propia puerta' : nombreCorto({ jugador: gol.jugador ?? '' })}{' '}
            {minutoDeJuego(gol)}
          </li>
        ))}
      </ul>
    )

  return (
    <section className={`${estilos.marcador} ${tele ? estilos.tele : ''}`} aria-label="Marcador">
      <h1 className="solo-lectores">
        {nombreSeleccion(local)} {golesLocal}, {nombreSeleccion(visitante)} {golesVisitante}
        {tanda && `. Pasa ${nombreSeleccion(pasa ?? '')} en los penaltis, ${tanda.local} a ${tanda.visitante}`}
      </h1>
      <div className={estilos.equipo} style={{ borderLeftColor: colorLocal }}>
        <Bandera seleccion={local} />
        <div>
          <span className={estilos.sigla}>{sigla(local)}</span>
          <span className={estilos.nombre}>{nombreSeleccion(local)}</span>
          {goleadores(golesDe(local))}
        </div>
      </div>
      <div className={estilos.centro}>
        <div className={estilos.resultado} aria-hidden="true">
          {/* La clave hace que la cifra gire cuando cambia. */}
          <span key={`l${golesLocal}`} className={enReplay ? estilos.giro : undefined}>
            {golesLocal}
          </span>
          <span className={estilos.guion}>–</span>
          <span key={`v${golesVisitante}`} className={enReplay ? estilos.giro : undefined}>
            {golesVisitante}
          </span>
        </div>
        {tanda && (
          <p className={estilos.penaltis} aria-hidden="true">
            ({tanda.local}–{tanda.visitante} pen.)
          </p>
        )}
        <p className={estilos.reloj}>
          {replay.estado === 'reproduciendo' && <span className={estilos.vivo} />}
          {!enReplay
            ? 'Resultado final'
            : replay.estado === 'terminado'
              ? 'Final del partido'
              : replay.reloj
                ? minutoDeJuego(replay.reloj)
                : (
                    <span className={estilos.relojCarga} role="status">
                      <span className="solo-lectores">Cargando el reloj…</span>
                    </span>
                  )}
        </p>
        {/* Debajo del reloj, siempre con su hueco para que la página no salte: el goleador
            entra con un fundido a los 0,9 s de la secuencia y se retira solo. */}
        <p key={autor?.n} className={estilos.autor} aria-hidden="true">
          {autor &&
            `Gol: ${autor.tipo === 'Own Goal For' ? 'en propia puerta' : nombreCorto({ jugador: autor.jugador ?? '' })} ${minutoDeJuego(autor)}`}
        </p>
        <div className={estilos.pie}>
          <p className={estilos.contexto}>
            {FASES[fase] ?? fase}, {fechaLarga(fecha)}
          </p>
          <ChipFuente
            fuente={
              enReplay ? { tabla: 'gold.evento', filtros: { partido_id: id } } : partido.fuente
            }
          />
        </div>
      </div>
      <div
        className={`${estilos.equipo} ${estilos.visitante}`}
        style={{ borderRightColor: colorVisitante }}
      >
        <Bandera seleccion={visitante} />
        <div>
          <span className={estilos.sigla}>{sigla(visitante)}</span>
          <span className={estilos.nombre}>{nombreSeleccion(visitante)}</span>
          {goleadores(golesDe(visitante))}
        </div>
      </div>
    </section>
  )
}
