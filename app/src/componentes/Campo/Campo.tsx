import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { paseDelTiro } from '../../replay/gol'
import { minutoDeJuego, TRAMOS, tramoDe } from '../../replay/juego'
import type { Replay } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import ChipFuente from '../ChipFuente/ChipFuente'
import Hueco from '../Hueco/Hueco'
import estilos from './Campo.module.css'
import Amenaza from './Amenaza'
import Balon from './Balon'
import Cesped from './Cesped'
import Grada from './Grada'
import JugadaGol from './JugadaGol'
import MomentoTele from '../MomentoTele/MomentoTele'
import Jugadas from './Jugadas'
import { lados } from './lados'
import Colocacion from './Colocacion'
import ListaPresiones from './ListaPresiones'
import Los22 from './Los22'
import Red from './Red'
import Tiro from './Tiro'
import { useSeguimiento } from './useSeguimiento'
import { useFoto360, useTiene360 } from './useVista360'
import Vista360 from './Vista360'

// Con seguimiento (ADR 0020), «Colocación» ocupa el sitio de la red de pases.
const CAPAS = ['Jugadas', 'Tiros', 'Red de pases', 'Amenaza'] as const
const CAPAS_SEGUIMIENTO = ['Jugadas', 'Tiros', 'Colocación', 'Amenaza'] as const
type Capa = (typeof CAPAS)[number] | (typeof CAPAS_SEGUIMIENTO)[number]
type Fase = 'con' | 'sin'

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
  const [estadio, setEstadio] = useVistaEstadio()
  const marco = useRef<HTMLDivElement>(null)
  // Si el partido tiene seguimiento (ADR 0020), los 22 se ven siempre en Jugadas y Tiros.
  const seguimiento = useSeguimiento(id)
  const ver22 = seguimiento !== null && (capa === 'Jugadas' || capa === 'Tiros')
  const [conPresion, setConPresion] = useState(true)
  const [conLineas, setConLineas] = useState(false)
  const [conEspacios, setConEspacios] = useState(false)
  const [conEstelas, setConEstelas] = useState(false)
  const capas: readonly Capa[] = seguimiento ? CAPAS_SEGUIMIENTO : CAPAS
  // Si el seguimiento llega con la red de pases abierta, se pasa a su sustituta.
  if (seguimiento && capa === 'Red de pases') setCapa('Colocación')
  // Colocación: la del tramo del replay (o el que se elija), con balón o sin él.
  const enColocacion = capa === 'Colocación' && seguimiento !== null
  const [deColocacion, setDeColocacion] = useState(local)
  const [fase, setFase] = useState<Fase>('sin')
  const [tramoElegido, setTramoElegido] = useState<string>()
  const tramoReplay =
    replay.estado !== 'sin-empezar' && replay.reloj
      ? tramoDe(replay.reloj.periodo, replay.reloj.minuto * 60 + replay.reloj.segundo)
      : undefined
  const tramos = TRAMOS.filter(([, periodo]) => seguimiento?.periodos[String(periodo)])
  const tramo = (replay.estado === 'reproduciendo' ? tramoReplay : (tramoElegido ?? tramoReplay)) ?? tramos[0]?.[0]
  const rango = TRAMOS.find(([etiqueta]) => etiqueta === tramo)
  const colocacion = useConsulta(
    async () => (enColocacion && rango ? api.colocacion(id, rango[1], rango[2], rango[2] + 1200) : null),
    enColocacion && rango ? `${id}/${tramo}` : '',
  )
  const ladoColocacion = deColocacion === local ? 'local' : 'visitante'
  const ver360 = tiene360 && vista360 && !enRed && !enAmenaza && seguimiento === null
  const eventoActual = replay.actual
  const foto = useFoto360(id, eventoActual ? (eventoActual.evento_id ?? null) : undefined, ver360)
  const sinImagen360 = ver360 && eventoActual !== undefined && foto.sinImagen

  // Las capas que piden datos enseñan el esqueleto del campo mientras llegan y, si fallan,
  // un error con «Reintentar». El resto de avisos son solo texto.
  const capaPedida = enRed ? red : enAmenaza ? amenaza : enColocacion ? colocacion : undefined
  const cargandoCapa = capaPedida !== undefined && !capaPedida.datos && !capaPedida.error
  const errorCapa = capaPedida?.error
  const nombreCapa = enRed ? 'la red de pases' : enColocacion ? 'la colocación' : 'la amenaza'
  const aviso = enAmenaza
    ? sinAmenaza && 'Aún no hay xT por zonas: falta entrenar la rejilla de xT en Gold.'
    : !enRed && !ver22 && !enColocacion && replay.estado === 'sin-empezar' && 'Pulsa Reproducir para empezar el partido.'
  // La secuencia del gol: el gol y su pase previo los dibuja `JugadaGol`, no `Jugadas`.
  const golActivo = enRed || enAmenaza || enColocacion ? undefined : replay.secuencia.activo
  const iGol = golActivo ? replay.recientes.findIndex((jugada) => jugada.n === golActivo.n) : -1
  const iPase = iGol >= 0 ? paseDelTiro(replay.recientes, iGol) : undefined
  const previo = iPase === undefined ? undefined : replay.recientes[iPase]
  const colorGol = golActivo ? campo.colorDe(golActivo.seleccion) : undefined
  const momento = replay.estado === 'sin-empezar' ? undefined : replay.momento
  // Con el gol, la cámara tiembla un instante (justo cuando el balón entra).
  useEffect(() => {
    if (!golActivo || !marco.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    marco.current.animate?.(
      [
        { translate: '0 0' },
        { translate: '-5px 3px' },
        { translate: '4px -3px' },
        { translate: '-3px -2px' },
        { translate: '2px 2px' },
        { translate: '0 0' },
      ],
      { duration: 420, delay: 480, easing: 'ease-out' },
    )
  }, [golActivo?.n]) // eslint-disable-line react-hooks/exhaustive-deps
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
          {capas.map((nombre) => (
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
        {/* Un solo grupo para las dos formas de ver el campo: en el móvil ocupan una fila. */}
        <Opciones nombre="Vista">
          <button type="button" aria-pressed={estadio} onClick={() => setEstadio(!estadio)}>
            Estadio
          </button>
          {tiene360 && seguimiento === null && (
            <button type="button" aria-pressed={vista360} onClick={() => setVista360(!vista360)}>
              Vista 360
            </button>
          )}
        </Opciones>
      </div>

      <div
        ref={marco}
        className={`${estilos.marco} ${tele ? estilos.tele : ''} ${estadio ? estilos.estadio : ''}`}
        data-estadio={estadio || undefined}
      >
        <Grada colores={colores} estalla={golActivo !== undefined} colorGol={colorGol} />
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
          {ver22 && (
            <Los22
              vivo={replay.vivo}
              lados={campo}
              seguimiento={seguimiento}
              presion={conPresion}
              lineas={conLineas}
              espacios={conEspacios}
              estelas={conEstelas}
            />
          )}
          {enColocacion && colocacion.datos && (
            <Colocacion
              fase={colocacion.datos.datos[ladoColocacion][fase]}
              seleccion={deColocacion}
              jugadores={colocacion.datos.datos.jugadores[ladoColocacion]}
              lados={campo}
            />
          )}
          {capa === 'Jugadas' && <Jugadas replay={replay} lados={campo} ocultas={ocultas} />}
          {/* El balón (T803) se mueve solo, con su reloj; se aparta mientras dura la jugada del gol. */}
          {capa === 'Jugadas' && (
            <Balon
              vivo={replay.vivo}
              lados={campo}
              oculto={replay.estado === 'sin-empezar' || golActivo !== undefined || ver22}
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
          {/* Dónde se vio la tarjeta: un latido en el sitio de la falta. */}
          {momento?.clase === 'tarjeta' && momento.jugada.x !== null && momento.jugada.y !== null && (
            <g
              key={`t${momento.n}`}
              className={estilos.sitioTarjeta}
              data-tarjeta={momento.tarjeta}
              transform={`translate(${campo.punto(momento.jugada.seleccion, momento.jugada.x, momento.jugada.y).join(' ')})`}
              aria-hidden="true"
            >
              <circle className={estilos.latidoTarjeta} r={2.2} />
              <rect x={-0.9} y={-1.3} width={1.8} height={2.6} rx={0.3} />
            </g>
          )}
        </svg>
        {momento && <MomentoTele momento={momento} color={campo.colorDe(momento.jugada.seleccion)} />}
        {golActivo && (
          <div
            key={golActivo.n}
            className={estilos.brilloGol}
            style={{ '--color-gol': colorGol } as CSSProperties}
            aria-hidden="true"
          />
        )}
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
            {amenaza.datos && <ChipFuente fuente={amenaza.datos.fuente} />}
          </>
        ) : enColocacion ? (
          <>
            <Opciones nombre="Selección de la colocación">
              {[local, visitante].map((seleccion) => (
                <button
                  key={seleccion}
                  type="button"
                  aria-pressed={deColocacion === seleccion}
                  onClick={() => setDeColocacion(seleccion)}
                >
                  <i className={estilos.punto} style={{ background: campo.colorDe(seleccion) }} />
                  {nombreSeleccion(seleccion)}
                </button>
              ))}
            </Opciones>
            <Opciones nombre="Fase">
              {(['sin', 'con'] as const).map((f) => (
                <button key={f} type="button" aria-pressed={fase === f} onClick={() => setFase(f)}>
                  {f === 'sin' ? 'Sin balón' : 'Con balón'}
                </button>
              ))}
            </Opciones>
            <Opciones nombre="Tramo">
              {tramos.map(([etiqueta]) => (
                <button key={etiqueta} type="button" aria-pressed={tramo === etiqueta} onClick={() => setTramoElegido(etiqueta)}>
                  {etiqueta}
                </button>
              ))}
            </Opciones>
            {colocacion.datos?.datos[ladoColocacion][fase].dibujo && (
              <strong className={estilos.dibujo}>{colocacion.datos.datos[ladoColocacion][fase].dibujo}</strong>
            )}
            {colocacion.datos && <ChipFuente fuente={colocacion.datos.fuente} />}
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
            {ver22 && (
              <Opciones nombre="Sobre los jugadores">
                <button type="button" aria-pressed={conPresion} onClick={() => setConPresion(!conPresion)}>
                  Presión
                </button>
                <button type="button" aria-pressed={conLineas} onClick={() => setConLineas(!conLineas)}>
                  Líneas
                </button>
                <button type="button" aria-pressed={conEspacios} onClick={() => setConEspacios(!conEspacios)}>
                  Espacios
                </button>
                <button type="button" aria-pressed={conEstelas} onClick={() => setConEstelas(!conEstelas)}>
                  Estelas
                </button>
              </Opciones>
            )}
            <ChipFuente fuente={{ tabla: 'gold.evento', filtros: { partido_id: id } }} />
            {ver22 && (
              <ChipFuente fuente={{ tabla: 'gold.seguimiento, gold.seguimiento_jugador', filtros: { partido_id: id } }} />
            )}
            {ver360 && (
              <ChipFuente
                fuente={{
                  tabla: 'gold.foto_360, gold.area_visible_360',
                  filtros: foto.foto
                    ? { partido_id: id, evento_id: foto.foto.evento_id }
                    : { partido_id: id },
                }}
              />
            )}
          </>
        )}
      </div>

      {ver22 && !tele && (
        <ListaPresiones partidoId={id} lados={campo} vivo={replay.vivo} saltarA={replay.saltarA} />
      )}

      {enRed && red.datos && (
        <ul className={estilos.jugadores} aria-label={`Jugadores de ${nombreSeleccion(deRed)}`}>
          {red.datos.datos.nodos.map((nodo) => (
            <li key={nodo.jugador_id}>
              <Link
                to={`/partido/${id}/jugador/${nodo.jugador_id}`}
                aria-label={`Ver a ${nodo.jugador} en el partido`}
              >
                {!!nodo.dorsal && <b>{nodo.dorsal}</b>}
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

const CLAVE_ESTADIO = 'pizarra:vista-estadio'

/**
 * La vista estadio, recordada en este navegador. Empieza encendida, salvo en las capturas
 * automáticas (`navigator.webdriver`), que comparan el campo plano.
 */
function useVistaEstadio(): [boolean, (valor: boolean) => void] {
  const [estadio, setEstadio] = useState(() => {
    try {
      const guardado = localStorage.getItem(CLAVE_ESTADIO)
      if (guardado !== null) return guardado === '1'
    } catch {
      // Sin almacenamiento: el valor por defecto.
    }
    return !navigator.webdriver
  })
  const cambiar = (valor: boolean) => {
    setEstadio(valor)
    try {
      localStorage.setItem(CLAVE_ESTADIO, valor ? '1' : '0')
    } catch {
      // Sin almacenamiento, solo dura esta visita.
    }
  }
  return [estadio, cambiar]
}
