import { api, type Consulta, type Partido } from '../../api'
import { goleadores as goleadoresDe } from '../../paginas/Inicio/cuadro'
import { useConsulta } from '../../useConsulta'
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
  abreEnReplay = false,
}: {
  /** La URL trae `?minuto=`: se pinta como en replay (0–0, esqueleto del reloj) desde el primer pintado. */
  abreEnReplay?: boolean
  partido: Consulta<Partido>
  replay: Replay
  /** Modo televisión (T1003): el mismo rótulo, más grande y sin pegarse al borde. */
  tele?: boolean
}) {
  const { id, local, visitante, fase, fecha } = partido.datos
  const [colorLocal, colorVisitante] = coloresPartido(local, visitante)
  // Si el replay no ha llegado a empezar por un error, no se enseña un 0–0 falso.
  const enReplay =
    (replay.estado !== 'sin-empezar' || abreEnReplay) && !(replay.cortado && !replay.reloj)
  const tiros = useConsulta(() => api.tiros(id), `marcador-tiros:${id}`)
  const golesFinales = tiros.datos ? goleadoresDe(tiros.datos.datos) : []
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

  const lista = (lineas: { clave: number | string; texto: string }[]) =>
    lineas.length > 0 && (
      <ul className={estilos.goleadores}>
        {lineas.map(({ clave, texto }) => (
          <li key={clave}>{texto}</li>
        ))}
      </ul>
    )
  const goleadores = (goles: Jugada[]) =>
    lista(
      goles.map((gol) => ({
        clave: gol.n,
        texto: `${gol.tipo === 'Own Goal For' ? 'En propia puerta' : nombreCorto({ jugador: gol.jugador ?? '' })} ${minutoDeJuego(gol)}`,
      })),
    )
  // Sin replay, los goleadores salen de los tiros; un gol en propia puerta no es un tiro y
  // se deduce de la diferencia con el resultado.
  const goleadoresFinales = (seleccion: string, total: number) => {
    const suyos = golesFinales.filter((gol) => gol.seleccion === seleccion)
    const propia = total - suyos.length
    return lista([
      ...suyos.map((gol, i) => ({
        clave: `${i}-${gol.minuto}`,
        texto: `${nombreCorto(gol)} ${minutoDeJuego({ ...gol, segundo: 0 })}`,
      })),
      ...(tiros.datos && propia > 0
        ? [{ clave: 'propia', texto: propia === 1 ? 'En propia puerta' : `${propia} en propia puerta` }]
        : []),
    ])
  }

  return (
    <section className={`${estilos.marcador} ${tele ? estilos.tele : ''}`} aria-label="Marcador">
      <h1 className="solo-lectores">
        {nombreSeleccion(local)} {golesLocal}, {nombreSeleccion(visitante)} {golesVisitante}
        {tanda && `. Pasa ${nombreSeleccion(pasa ?? '')} en los penaltis, ${tanda.local} a ${tanda.visitante}`}
      </h1>
      {/* Cada gol del replay cruza el rótulo con un destello, como en la tele. */}
      {enReplay && golesLocal + golesVisitante > 0 && (
        <span key={`b${golesLocal + golesVisitante}`} className={estilos.brillo} aria-hidden="true" />
      )}
      <div className={estilos.equipo} style={{ borderLeftColor: colorLocal }}>
        <Bandera seleccion={local} />
        <div>
          <span className={estilos.sigla}>{sigla(local)}</span>
          <span className={estilos.nombre}>{nombreSeleccion(local)}</span>
          {enReplay ? goleadores(golesDe(local)) : goleadoresFinales(local, partido.datos.goles_local)}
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
          {enReplay
            ? goleadores(golesDe(visitante))
            : goleadoresFinales(visitante, partido.datos.goles_visitante)}
        </div>
      </div>
    </section>
  )
}
