import { Pause, Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type FilaRanking, type Fuente, type Goleador } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import { nombreVisible } from '../../estilos/nombres'
import { nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import { useTorneo } from '../../useTorneo'
import estilos from './DatoTorneo.module.css'

/** Lo que tarda cada dato en dejar paso al siguiente. */
export const MS_ROTACION = 6000

export interface Dato {
  id: string
  etiqueta: string
  seleccion: string
  /** Quién o qué: el jugador o la selección. */
  titular: string
  cifra: string
  detalle: string
  enlace: string
  fuente: Fuente
}

const numero = (valor: number, decimales: number) =>
  valor.toLocaleString('es-ES', { minimumFractionDigits: decimales, maximumFractionDigits: decimales })

/** La fila con el valor más alto de `clave` (la primera si empatan); ignora los `null`. */
function maximo(filas: FilaRanking[], clave: 'goles' | 'xg_por_partido' | 'acierto_pase') {
  let mejor: FilaRanking | undefined
  for (const fila of filas) {
    const valor = fila[clave]
    if (valor === null) continue
    if (mejor === undefined || valor > (mejor[clave] as number)) mejor = fila
  }
  return mejor
}

/** Los cuatro datos del torneo, de lo que ya devuelven `/torneo/ranking` y `/torneo/goleadores`. */
export function montarDatos(
  filas: FilaRanking[],
  fuenteRanking: Fuente,
  goleadores: Goleador[],
  fuenteGoleadores: Fuente,
): Dato[] {
  const datos: Dato[] = []
  const goleador = goleadores[0]
  if (goleador) {
    // En la Euro real hubo seis empatados a 3: elegir a uno solo sería falso.
    const empatados = goleadores.filter((g) => g.goles === goleador.goles).length
    datos.push({
      id: 'goleador',
      etiqueta: empatados > 1 ? 'Máximos goleadores' : 'Máximo goleador',
      seleccion: goleador.seleccion,
      titular:
        empatados > 1 ? `${nombreVisible(goleador)} y ${empatados - 1} más` : nombreVisible(goleador),
      cifra: `${goleador.goles} ${goleador.goles === 1 ? 'gol' : 'goles'}`,
      detalle: `${nombreSeleccion(goleador.seleccion)} · xG ${numero(goleador.xg, 2)}`,
      // La página de jugador cuelga de un partido y aquí no hay ninguno: se enlaza a la tabla del torneo.
      enlace: '/torneo',
      fuente: fuenteGoleadores,
    })
  }
  const goles = maximo(filas, 'goles')
  if (goles) {
    datos.push({
      id: 'goles',
      etiqueta: 'Selección con más goles',
      seleccion: goles.seleccion,
      titular: nombreSeleccion(goles.seleccion),
      cifra: `${goles.goles} ${goles.goles === 1 ? 'gol' : 'goles'}`,
      detalle: `En ${goles.partidos} ${goles.partidos === 1 ? 'partido' : 'partidos'}`,
      enlace: `/seleccion/${encodeURIComponent(goles.seleccion)}`,
      fuente: fuenteRanking,
    })
  }
  const xg = maximo(filas, 'xg_por_partido')
  if (xg) {
    datos.push({
      id: 'xg',
      etiqueta: 'Más xG por partido',
      seleccion: xg.seleccion,
      titular: nombreSeleccion(xg.seleccion),
      cifra: `${numero(xg.xg_por_partido ?? 0, 2)} xG`,
      detalle: 'De media en cada partido',
      enlace: `/seleccion/${encodeURIComponent(xg.seleccion)}`,
      fuente: fuenteRanking,
    })
  }
  const pase = maximo(filas, 'acierto_pase')
  if (pase) {
    datos.push({
      id: 'pase',
      etiqueta: 'Mejor acierto de pase',
      seleccion: pase.seleccion,
      titular: nombreSeleccion(pase.seleccion),
      cifra: `${numero(pase.acierto_pase ?? 0, 1)} %`,
      detalle: 'De sus pases llegan a un compañero',
      enlace: `/seleccion/${encodeURIComponent(pase.seleccion)}`,
      fuente: fuenteRanking,
    })
  }
  return datos
}

const sinMovimiento = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * Franja de Inicio con cuatro datos del torneo que rotan cada 6 s. Se puede pausar y,
 * con `prefers-reduced-motion`, no rota sola: se cambia de dato con los puntos.
 */
export default function DatoTorneo() {
  const { torneo, enlace } = useTorneo()
  const ranking = useConsulta(() => api.rankingTorneo(torneo.origen), `torneo-ranking:${torneo.origen}`)
  const goleadores = useConsulta(
    () => api.goleadoresTorneo(torneo.origen),
    `torneo-goleadores:${torneo.origen}`,
  )
  const [quieto] = useState(sinMovimiento)
  const [pausado, setPausado] = useState(false)
  // Con el ratón encima o el foco dentro no rota: si no, el dato cambiaba bajo el puntero
  // y el foco se perdía al volver a montarse el enlace.
  const [encima, setEncima] = useState(false)
  const [actual, setActual] = useState(0)

  const datos =
    ranking.datos && goleadores.datos
      ? montarDatos(ranking.datos.datos, ranking.datos.fuente, goleadores.datos.datos, goleadores.datos.fuente)
      : []
  const total = datos.length
  const rota = !quieto && !pausado && !encima && total > 1

  useEffect(() => {
    if (!rota) return
    const reloj = setTimeout(() => setActual((i) => (i + 1) % total), MS_ROTACION)
    return () => clearTimeout(reloj)
  }, [rota, total, actual])

  // Sin datos (cargando, error o torneo vacío) la franja no aparece: el resto de Inicio no depende de ella.
  // Mientras carga se reserva el alto de la franja para que la final y el cuadro no bajen al llegar los datos (CLS).
  if (total === 0) {
    const cargando = !ranking.error && !goleadores.error && (!ranking.datos || !goleadores.datos)
    return cargando ? <div className={`${estilos.franja} ${estilos.reserva}`} aria-hidden="true" /> : null
  }
  const dato = datos[actual % total]!

  return (
    <section
      className={`panel ${estilos.franja}`}
      aria-label="Dato del torneo"
      data-dato-torneo
      onMouseEnter={() => setEncima(true)}
      onMouseLeave={() => setEncima(false)}
      onFocus={() => setEncima(true)}
      onBlur={(evento) => {
        if (!evento.currentTarget.contains(evento.relatedTarget)) setEncima(false)
      }}
    >
      <div className={estilos.cuerpo} aria-live={rota ? 'off' : 'polite'}>
        <Link to={enlace(dato.enlace)} className={estilos.dato}>
          <span key={dato.id} className={`${estilos.contenido} ${estilos.entra}`}>
          <span className={estilos.etiqueta}>{dato.etiqueta}</span>
          <span className={estilos.titular}>
            <Bandera seleccion={dato.seleccion} />
            {dato.titular}
          </span>
          <span className={estilos.cifra}>{dato.cifra}</span>
          <small>{dato.detalle}</small>
          </span>
        </Link>
        <ChipFuente fuente={dato.fuente} />
      </div>
      <div className={estilos.mando}>
        {!quieto && total > 1 && (
          <button
            type="button"
            className={estilos.pausa}
            onClick={() => setPausado((p) => !p)}
            aria-label={pausado ? 'Reanudar la rotación de datos' : 'Pausar la rotación de datos'}
          >
            {pausado ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
          </button>
        )}
        <div className={estilos.puntos}>
          {datos.map((d, i) => (
            <button
              key={d.id}
              type="button"
              className={i === actual % total ? `${estilos.punto} ${estilos.activo}` : estilos.punto}
              onClick={() => setActual(i)}
              aria-label={`Ver: ${d.etiqueta}`}
              aria-current={i === actual % total}
            />
          ))}
        </div>
      </div>
    </section>
  )
}
