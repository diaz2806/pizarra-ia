import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { paseDelTiro } from '../../replay/gol'
import { minutoDeJuego } from '../../replay/juego'
import type { Replay } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import ChipFuente from '../ChipFuente/ChipFuente'
import Hueco from '../Hueco/Hueco'
import estilos from './Campo.module.css'
import Amenaza from './Amenaza'
import Balon from './Balon'
import Cesped from './Cesped'
import JugadaGol from './JugadaGol'
import Jugadas from './Jugadas'
import { lados } from './lados'
import Red, { MINIMO_ENLACE } from './Red'
import Tiro from './Tiro'
import { useFoto360, useTiene360 } from './useVista360'
import Vista360 from './Vista360'

const CAPAS = ['Jugadas', 'Tiros', 'Red de pases', 'Amenaza'] as const
type Capa = (typeof CAPAS)[number]

export default function Campo({
  partido,
  replay,
  tele = false,
}: {
  partido: Partido
  replay: Replay
  /** Modo televisión (T1003): el campo ocupa todo el hueco y sin selector ni leyenda. */
  tele?: boolean
}) {
  const { id, local, visitante } = partido
  const [capa, setCapa] = useState<Capa>('Jugadas')
  const [deRed, setDeRed] = useState(local)
  const [deAmenaza, setDeAmenaza] = useState(local)
  const colores = coloresPartido(local, visitante)
  const campo = lados(local, visitante, colores)
  const enRed = capa === 'Red de pases'
  const enAmenaza = capa === 'Amenaza'
  // La red y la amenaza no dependen del replay: se piden al abrir su capa.
  const red = useConsulta(
    async () => (enRed ? api.redPases(id, deRed) : null),
    enRed ? `${id}/${deRed}` : '',
  )
  const amenaza = useConsulta(async () => (enAmenaza ? api.xtZonas(id) : null), enAmenaza ? id : '')
  // Sin rejilla de xT en Gold la API devuelve `selecciones: []`: no hay nada que pintar.
  const sinAmenaza = enAmenaza && amenaza.datos && amenaza.datos.datos.selecciones.length === 0

  // «Vista 360» (T3204, ADR 0018): solo si el partido tiene datos 360 y no en el modo televisión.
  const tiene360 = useTiene360(partido) && !tele
  const [vista360, setVista360] = useState(false)
  const ver360 = tiene360 && vista360 && !enRed && !enAmenaza
  const eventoActual = replay.actual
  const foto = useFoto360(id, eventoActual ? (eventoActual.evento_id ?? null) : undefined, ver360)
  const sinImagen360 = ver360 && eventoActual !== undefined && foto.sinImagen

  // Las capas que piden datos enseñan el esqueleto del campo mientras llegan y, si fallan,
  // un error con «Reintentar». El resto de avisos son solo texto.
  const capaPedida = enRed ? red : enAmenaza ? amenaza : undefined
  const cargandoCapa = capaPedida !== undefined && !capaPedida.datos && !capaPedida.error
  const errorCapa = capaPedida?.error
  const nombreCapa = enRed ? 'la red de pases' : 'la amenaza'
  const aviso = enAmenaza
    ? sinAmenaza && 'Aún no hay xT por zonas: falta entrenar la rejilla de xT en Gold.'
    : !enRed && replay.estado === 'sin-empezar' && 'Pulsa Reproducir para empezar el partido.'
  // La secuencia del gol: el gol y su pase previo los dibuja `JugadaGol`, no `Jugadas`.
  const golActivo = enRed || enAmenaza ? undefined : replay.secuencia.activo
  const iGol = golActivo ? replay.recientes.findIndex((jugada) => jugada.n === golActivo.n) : -1
  const iPase = iGol >= 0 ? paseDelTiro(replay.recientes, iGol) : undefined
  const previo = iPase === undefined ? undefined : replay.recientes[iPase]
  const ocultas = new Set<number>()
  if (golActivo) ocultas.add(golActivo.n)
  if (previo) ocultas.add(previo.n)

  // Resumen para lectores de pantalla: minuto, marcador y capa activa.
  const golesDe = (seleccion: string) =>
    replay.golesVisibles.filter((gol) => gol.seleccion === seleccion).length
  const estado =
    replay.estado !== 'sin-empezar' && replay.reloj
      ? `minuto ${minutoDeJuego(replay.reloj)}, marcador ${nombreSeleccion(local)} ${golesDe(local)}, ${nombreSeleccion(visitante)} ${golesDe(visitante)}`
      : 'el partido aún no ha empezado'
  const resumen = `El campo, capa ${capa}${ver360 ? ' con vista 360' : ''}: ${estado}.`

  return (
    <>
      <div className={`${estilos.cabecera} ${tele ? estilos.teleOculto : ''}`}>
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
        {tiene360 && (
          <Opciones nombre="Vista 360">
            <button type="button" aria-pressed={vista360} onClick={() => setVista360(!vista360)}>
              Vista 360
            </button>
          </Opciones>
        )}
      </div>

      <div className={`${estilos.marco} ${tele ? estilos.tele : ''}`}>
        <svg viewBox="0 0 120 80" role="group" aria-label={resumen}>
          <Cesped apagado={enAmenaza} />
          <text className={estilos.sentido} x={117} y={77} textAnchor="end">
            {sigla(local)} ataca →
          </text>
          <text className={estilos.sentido} x={3} y={77}>
            ← {sigla(visitante)} ataca
          </text>
          {/* Debajo de las jugadas: la estructura de los dos equipos y, encima, el juego. */}
          {ver360 && (
            <Vista360
              foto={eventoActual ? foto.foto : null}
              anterior={eventoActual ? foto.anterior : null}
              sinImagen={sinImagen360 || foto.desfasada}
              lados={campo}
            />
          )}
          {capa === 'Jugadas' && <Jugadas replay={replay} lados={campo} ocultas={ocultas} />}
          {/* El balón (T803) se mueve solo, con su reloj; se aparta mientras dura la jugada del gol. */}
          {capa === 'Jugadas' && (
            <Balon
              vivo={replay.vivo}
              lados={campo}
              oculto={replay.estado === 'sin-empezar' || golActivo !== undefined}
            />
          )}
          {capa === 'Tiros' &&
            replay.tiros.map((tiro) => <Tiro key={tiro.n} tiro={tiro} lados={campo} />)}
          {enRed && red.datos && (
            <Red red={red.datos.datos} partidoId={id} seleccion={deRed} lados={campo} />
          )}
          {enAmenaza && amenaza.datos && !sinAmenaza && (
            <Amenaza datos={amenaza.datos.datos} seleccion={deAmenaza} lados={campo} />
          )}
          {/* La jugada del gol, ~1,2 s: pase, tiro, destello en la portería y red que vibra. */}
          {golActivo && <JugadaGol key={golActivo.n} gol={golActivo} previo={previo} lados={campo} />}
        </svg>
        {cargandoCapa && (
          <div className={estilos.carga}>
            <Hueco forma="campo" texto={`Cargando ${nombreCapa}…`} />
          </div>
        )}
        {errorCapa && capaPedida && (
          <div className={estilos.aviso}>
            <Hueco
              estado="error"
              texto={`No se ha podido cargar ${nombreCapa}. ${errorCapa}.`}
              alReintentar={capaPedida.reintentar}
              clase={estilos.errorCapa}
            />
          </div>
        )}
        {aviso && <p className={estilos.aviso}>{aviso}</p>}
        {/* Siempre montada: un lector de pantalla anuncia el cambio de texto de una región viva. */}
        {ver360 && (
          <p
            className={sinImagen360 ? estilos.nota360 : estilos.nota360Oculta}
            role="status"
            data-sin-360={sinImagen360 || undefined}
          >
            {sinImagen360 ? 'Sin imagen 360 en este momento' : ''}
          </p>
        )}
      </div>

      <div className={`${estilos.leyenda} ${tele ? estilos.teleOculto : ''}`}>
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
        ) : enAmenaza ? (
          <>
            <Opciones nombre="Selección de la amenaza">
              {[local, visitante].map((seleccion) => (
                <button
                  key={seleccion}
                  type="button"
                  aria-pressed={deAmenaza === seleccion}
                  onClick={() => setDeAmenaza(seleccion)}
                >
                  <i className={estilos.punto} style={{ background: campo.colorDe(seleccion) }} />
                  {nombreSeleccion(seleccion)}
                </button>
              ))}
            </Opciones>
            <span>
              <i className={estilos.punto} style={{ background: 'var(--amarilla)' }} />
              Más intenso = más xT generado desde esa zona
            </span>
            {amenaza.datos && <ChipFuente fuente={amenaza.datos.fuente} />}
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
                <span>Balón = quién la tiene</span>
              </>
            )}
            <ChipFuente fuente={{ tabla: 'gold.evento', filtros: { partido_id: id } }} />
            {ver360 && (
              <>
                <span>Aro amarillo = quien hace el evento</span>
                <span>Borde claro = portero</span>
                <span>Zona clara = lo que se ve en cámara</span>
                <ChipFuente
                  fuente={{
                    tabla: 'gold.foto_360, gold.area_visible_360',
                    filtros: foto.foto
                      ? { partido_id: id, evento_id: foto.foto.evento_id }
                      : { partido_id: id },
                  }}
                />
              </>
            )}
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
