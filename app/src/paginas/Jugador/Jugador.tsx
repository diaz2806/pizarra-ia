import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import {
  api,
  type AccionDeJugador,
  type Consulta,
  type Fuente,
  type JugadorEnPartido,
  type TipoAccion,
} from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import { SILUETA } from '../../componentes/Camiseta/silueta'
import Cesped from '../../componentes/Campo/Cesped'
import campo from '../../componentes/Campo/Campo.module.css'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import { coloresPartido, nombreSeleccion, textoSobre } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import estilos from './Jugador.module.css'
import { minutoDeJuego } from '../../replay/juego'

/** Nombre en la leyenda y forma en el mapa: la forma distingue sin depender del color. */
const TIPOS: { tipo: TipoAccion; nombre: string }[] = [
  { tipo: 'pase', nombre: 'Pases' },
  { tipo: 'tiro', nombre: 'Tiros' },
  { tipo: 'regate', nombre: 'Regates' },
  { tipo: 'recuperacion', nombre: 'Recuperaciones' },
  { tipo: 'intercepcion', nombre: 'Intercepciones' },
  { tipo: 'presion', nombre: 'Presiones' },
  { tipo: 'falta', nombre: 'Faltas cometidas' },
]

const coma = (n: number, decimales = 2) => n.toFixed(decimales).replace('.', ',')

/** Área proporcional al xG, como en el mapa de tiros del partido. */
const radioTiro = (xg: number | null) => Math.max(0.9, 5.2 * Math.sqrt(xg ?? 0.1))

export default function Jugador() {
  const { id, jid } = useParams()
  const partidoId = Number(id)
  const jugadorId = Number(jid)
  const { datos, error, reintentar } = useConsulta(async () => {
    const [partido, jugador] = await Promise.all([
      api.partido(partidoId),
      api.jugador(partidoId, jugadorId),
    ])
    return { partido: partido.datos, jugador }
  }, `${id}/${jid}`)
  const volver = <Link to={`/partido/${partidoId}`}>Volver al partido</Link>

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Jugador en el partido</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar al jugador. ${error}.`}
          alReintentar={reintentar}
        >
          {volver}
        </Hueco>
      </main>
    )
  if (!datos)
    return (
      <main>
        <h1 className="solo-lectores">Jugador en el partido</h1>
        <Hueco forma="campo" texto="Cargando al jugador…" />
      </main>
    )

  const { partido, jugador } = datos
  const colores = coloresPartido(partido.local, partido.visitante)
  const color = jugador.datos.seleccion === partido.visitante ? colores[1] : colores[0]
  return (
    <main className={estilos.pagina}>
      <Link to={`/partido/${partidoId}`} className={estilos.volver}>
        Volver al partido
      </Link>
      <Cabecera jugador={jugador.datos} color={color} />
      <Cifras jugador={jugador} />
      <Mapa jugador={jugador.datos} color={color} fuente={jugador.fuente} />
    </main>
  )
}

function Cabecera({ jugador, color }: { jugador: JugadorEnPartido; color: string }) {
  const { jugador: nombre, dorsal, seleccion, titular, minutos } = jugador
  return (
    <header className={`panel ${estilos.cabecera}`}>
      <svg
        className={estilos.camiseta}
        width={64}
        height={64}
        viewBox="0 0 48 48"
        role="img"
        aria-label={dorsal === null ? `Camiseta de ${nombre}` : `Camiseta de ${nombre}, dorsal ${dorsal}`}
      >
        <path d={SILUETA} fill={color} stroke="var(--estadio)" strokeWidth={0.8} />
        {dorsal !== null && (
          <text className={estilos.dorsal} x="24" y="35" fill={textoSobre(color)}>
            {dorsal}
          </text>
        )}
      </svg>
      <div>
        <h1>{nombre}</h1>
        <p className={estilos.subtitulo}>
          <Bandera seleccion={seleccion} />
          {nombreSeleccion(seleccion)} · {titular ? 'Titular' : 'Suplente'} · {minutos}{' '}
          {minutos === 1 ? 'minuto' : 'minutos'}
        </p>
      </div>
    </header>
  )
}

function Tarjeta({
  nombre,
  valor,
  nota,
  fuente,
}: {
  nombre: string
  valor: string
  nota?: string
  fuente: Fuente
}) {
  return (
    <li className={estilos.tarjeta}>
      <div className="con-fuente">
        <h3>{nombre}</h3>
        <ChipFuente fuente={fuente} />
      </div>
      <p className={estilos.valor}>{valor}</p>
      {nota && <p className={estilos.nota}>{nota}</p>}
    </li>
  )
}

/** Las cifras llegan calculadas por la API: aquí solo se escriben. */
function Cifras({ jugador }: { jugador: Consulta<JugadorEnPartido> }) {
  const { estadisticas: e, xt, minutos, titular } = jugador.datos
  const { filtros } = jugador.fuente
  const evento: Fuente = { tabla: 'gold.evento', filtros }
  const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

  return (
    <section aria-labelledby="cifras">
      <h2 id="cifras" className="solo-lectores">
        Cifras del partido
      </h2>
      <ul className={estilos.tarjetas}>
        <Tarjeta
          nombre="Minutos"
          valor={`${minutos}'`}
          nota={titular ? 'Salió en el once' : 'Entró desde el banquillo'}
          fuente={{ tabla: 'gold.alineacion, gold.evento', filtros }}
        />
        <Tarjeta
          nombre="Pases"
          valor={`${e.pases_completados} de ${e.pases}`}
          nota={`${e.pases_ultimo_tercio} en el último tercio`}
          fuente={evento}
        />
        <Tarjeta
          nombre="Tiros"
          valor={String(e.tiros)}
          nota={`${plural(e.goles, 'gol', 'goles')}, ${e.tiros_a_puerta} a puerta`}
          fuente={evento}
        />
        <Tarjeta nombre="xG" valor={coma(e.xg)} fuente={evento} />
        <Tarjeta
          nombre="xT"
          valor={xt ? coma(xt.xt) : '—'}
          nota={xt ? plural(xt.acciones, 'acción', 'acciones') : 'Sin acciones con xT'}
          fuente={{ tabla: 'gold.xt_jugador', filtros }}
        />
        <Tarjeta
          nombre="Recuperaciones"
          valor={String(e.recuperaciones)}
          nota={plural(e.intercepciones, 'intercepción', 'intercepciones')}
          fuente={evento}
        />
        <Tarjeta nombre="Presiones" valor={String(e.presiones)} fuente={evento} />
        <Tarjeta
          nombre="Faltas"
          valor={String(e.faltas_cometidas)}
          nota={`${e.faltas_recibidas} recibidas`}
          fuente={evento}
        />
      </ul>
    </section>
  )
}

/** El símbolo de cada tipo de acción, centrado en (0, 0), de radio `r`. */
function Simbolo({
  tipo,
  r,
  color,
  accion,
}: {
  tipo: TipoAccion
  r: number
  color: string
  accion?: AccionDeJugador
}) {
  const relleno = { fill: color, stroke: 'var(--estadio)', strokeWidth: 0.3 }
  const trazo = { fill: 'none', stroke: color, strokeWidth: 0.55, strokeLinecap: 'round' as const }
  switch (tipo) {
    case 'pase': {
      // Un pase fallado se dibuja hueco.
      const fallado = accion ? accion.resultado !== null : false
      return fallado ? (
        <circle r={r} fill="none" stroke={color} strokeWidth={0.5} />
      ) : (
        <circle r={r} {...relleno} />
      )
    }
    case 'tiro': {
      const gol = accion?.resultado === 'Goal'
      return gol ? (
        <circle r={r} fill="var(--amarilla)" stroke="var(--estadio)" strokeWidth={0.3} />
      ) : (
        <circle r={r} fill="transparent" stroke={color} strokeWidth={0.7} />
      )
    }
    case 'regate':
      return <rect x={-r * 0.8} y={-r * 0.8} width={r * 1.6} height={r * 1.6} {...relleno} />
    case 'recuperacion':
      return <path d={`M0 ${-r} L${r * 0.95} ${r * 0.7} L${-r * 0.95} ${r * 0.7} Z`} {...relleno} />
    case 'intercepcion':
      return <path d={`M0 ${-r} L${r} 0 L0 ${r} L${-r} 0 Z`} {...relleno} />
    case 'presion':
      return <path d={`M${-r} ${-r} L${r} ${r} M${-r} ${r} L${r} ${-r}`} {...trazo} />
    case 'falta':
      return <path d={`M0 ${-r} V${r} M${-r} 0 H${r}`} {...trazo} />
  }
}

function descripcion(accion: AccionDeJugador, nombre: string) {
  const resultado =
    accion.tipo === 'pase'
      ? accion.resultado === null
        ? 'completado'
        : 'fallado'
      : accion.tipo === 'tiro' && accion.resultado === 'Goal'
        ? 'gol'
        : null
  const xg = accion.xg === null ? null : `xG ${coma(accion.xg)}`
  return [nombre, `minuto ${minutoDeJuego(accion)}`, resultado, xg].filter(Boolean).join(', ')
}

function Mapa({
  jugador,
  color,
  fuente,
}: {
  jugador: JugadorEnPartido
  color: string
  fuente: Fuente
}) {
  const { acciones, acciones_por_tipo: porTipo } = jugador
  const hay = TIPOS.filter(({ tipo }) => porTipo[tipo] > 0)
  const [ocultos, setOcultos] = useState<ReadonlySet<TipoAccion>>(new Set())
  const alternar = (tipo: TipoAccion) =>
    setOcultos((antes) => {
      const ahora = new Set(antes)
      if (!ahora.delete(tipo)) ahora.add(tipo)
      return ahora
    })
  const visibles = acciones.filter((accion) => !ocultos.has(accion.tipo))
  const nombres = Object.fromEntries(TIPOS.map(({ tipo, nombre }) => [tipo, nombre]))
  const resumen =
    `Mapa de acciones de ${jugador.jugador}: ` +
    (hay.map(({ tipo, nombre }) => `${porTipo[tipo]} ${nombre.toLowerCase()}`).join(', ') ||
      'sin acciones') +
    '. Ataca hacia la derecha.'

  return (
    <section aria-labelledby="mapa" className={`panel ${estilos.mapa}`}>
      <div className="con-fuente">
        <h2 id="mapa">Dónde actuó</h2>
        <ChipFuente fuente={{ tabla: 'gold.evento', filtros: fuente.filtros }} />
      </div>
      {acciones.length === 0 ? (
        <Hueco estado="vacio" texto="Este jugador no tiene acciones con posición en el partido." />
      ) : (
        <>
          <div className={campo.marco}>
            <svg viewBox="0 0 120 80" role="img" aria-label={resumen}>
              <Cesped />
              <text className={campo.sentido} x={117} y={77} textAnchor="end">
                Ataca →
              </text>
              {visibles.map((accion, i) => {
                const radio = accion.tipo === 'tiro' ? radioTiro(accion.xg) : 1.3
                return (
                  <g key={i} transform={`translate(${accion.x} ${accion.y})`}>
                    <title>{descripcion(accion, nombres[accion.tipo]!)}</title>
                    <Simbolo tipo={accion.tipo} r={radio} color={color} accion={accion} />
                  </g>
                )
              })}
            </svg>
          </div>
          <div className={estilos.filtros} role="group" aria-label="Tipos de acción">
            {hay.map(({ tipo, nombre }) => (
              <button
                key={tipo}
                type="button"
                aria-pressed={!ocultos.has(tipo)}
                onClick={() => alternar(tipo)}
              >
                <svg width={16} height={16} viewBox="-2.5 -2.5 5 5" aria-hidden="true">
                  <Simbolo tipo={tipo} r={1.6} color={color} />
                </svg>
                {nombre} {porTipo[tipo]}
              </button>
            ))}
          </div>
          <div className={campo.leyenda}>
            <span>Pase fallado = círculo hueco</span>
            <span>
              <i className={campo.punto} style={{ background: 'var(--amarilla)' }} />
              Gol
            </span>
            <span>Tamaño del tiro = xG</span>
          </div>
        </>
      )}
    </section>
  )
}
