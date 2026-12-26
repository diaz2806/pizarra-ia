import { useId, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import type { AccionDeJugador, Fuente, JugadorEnPartido, TipoAccion } from '../../api'
import { minutoDeJuego } from '../../replay/juego'
import { nombreSeleccion, textoSobre } from '../../estilos/selecciones'
import Bandera from '../Bandera/Bandera'
import { SILUETA } from '../Camiseta/silueta'
import Cesped from '../Campo/Cesped'
import campo from '../Campo/Campo.module.css'
import ChipFuente from '../ChipFuente/ChipFuente'
import Hueco from '../Hueco/Hueco'
import estilos from './JugadorMapa.module.css'
import { ALTO_CAMPO, ANCHO_CAMPO, densidad } from './densidad'
import { nombreVisible } from '../../estilos/nombres'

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

export const coma = (n: number, decimales = 2) => n.toFixed(decimales).replace('.', ',')

/** Área proporcional al xG, como en el mapa de tiros del partido. Sin xG, tamaño fijo
 * (y trazo discontinuo en `Simbolo`): no se inventa un tamaño que parezca un xG. */
const radioTiro = (xg: number | null) => Math.max(0.9, 5.2 * Math.sqrt(xg ?? 0.1))

/**
 * Camiseta, nombre, selección y minutos de un jugador. En su página el nombre es el `h1`;
 * en la comparación es un `h2` con enlace a su página.
 */
export function Cabecera({
  jugador,
  color,
  nivel = 1,
  enlace,
}: {
  jugador: JugadorEnPartido
  color: string
  nivel?: 1 | 2
  enlace?: string
}) {
  const { jugador: completo, dorsal, seleccion, titular, minutos } = jugador
  // El apodo como título («Nico Williams»); el nombre completo, debajo en pequeño.
  const nombre = nombreVisible(jugador)
  const Titulo = nivel === 1 ? 'h1' : 'h2'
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
        <path className={estilos.tela} d={SILUETA} fill={color} stroke="var(--estadio)" strokeWidth={0.8} />
        {dorsal !== null && (
          <text className={estilos.dorsal} x="24" y="35" fill={textoSobre(color)}>
            {dorsal}
          </text>
        )}
      </svg>
      <div>
        <Titulo>{enlace ? <Link to={enlace}>{nombre}</Link> : nombre}</Titulo>
        {nombre !== completo && <p className={estilos.completo}>{completo}</p>}
        <p className={estilos.subtitulo}>
          <Bandera seleccion={seleccion} />
          {nombreSeleccion(seleccion)} · {titular ? 'Titular' : 'Suplente'} · {minutos}{' '}
          {minutos === 1 ? 'minuto' : 'minutos'}
        </p>
      </div>
    </header>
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
      // Sin xG, trazo discontinuo (como en Tiro.tsx): el tamaño no significa nada.
      const discontinuo = accion?.xg === null ? '1 0.7' : undefined
      return gol ? (
        <circle
          r={r}
          fill="var(--amarilla)"
          stroke="var(--estadio)"
          strokeWidth={0.3}
          strokeDasharray={discontinuo}
        />
      ) : (
        <circle r={r} fill="transparent" stroke={color} strokeWidth={0.7} strokeDasharray={discontinuo} />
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

/** El mapa de acciones de un jugador, con filtros por tipo y el chip de su fuente. */
export function Mapa({
  jugador,
  color,
  fuente,
  titulo = 'Dónde actuó',
  escalaPropia = false,
}: {
  jugador: JugadorEnPartido
  color: string
  fuente: Fuente
  titulo?: string
  /** En Comparar cada mapa de calor se normaliza a su propio máximo: la leyenda lo dice. */
  escalaPropia?: boolean
}) {
  const idTitulo = useId()
  const { acciones, acciones_por_tipo: porTipo } = jugador
  const hay = TIPOS.filter(({ tipo }) => porTipo[tipo] > 0)
  const [ocultos, setOcultos] = useState<ReadonlySet<TipoAccion>>(new Set())
  const alternar = (tipo: TipoAccion) =>
    setOcultos((antes) => {
      const ahora = new Set(antes)
      if (!ahora.delete(tipo)) ahora.add(tipo)
      return ahora
    })
  const visibles = useMemo(
    () => acciones.filter((accion) => !ocultos.has(accion.tipo)),
    [acciones, ocultos],
  )
  const [vista, setVista] = useState<'acciones' | 'calor'>('acciones')
  const idFiltro = useId()
  // Mismas acciones y filtros de tipo que el mapa de acciones.
  const calor = useMemo(() => densidad(visibles), [visibles])
  const celda = ANCHO_CAMPO / calor.columnas
  // Sin ningún tipo activo no hay nada que pintar: ni mapa ni leyenda, solo el aviso.
  const sinFiltros = visibles.length === 0
  const nombres = Object.fromEntries(TIPOS.map(({ tipo, nombre }) => [tipo, nombre]))
  const resumen =
    `Mapa de acciones de ${jugador.jugador}: ` +
    (hay.map(({ tipo, nombre }) => `${porTipo[tipo]} ${nombre.toLowerCase()}`).join(', ') ||
      'sin acciones') +
    '. Ataca hacia la derecha.'

  return (
    <section aria-labelledby={idTitulo} className={`panel ${estilos.mapa}`}>
      <div className="con-fuente">
        <h2 id={idTitulo}>{titulo}</h2>
        <ChipFuente fuente={{ tabla: 'gold.evento', filtros: fuente.filtros }} />
      </div>
      {acciones.length === 0 ? (
        <Hueco estado="vacio" texto="Este jugador no tiene acciones con posición en el partido." />
      ) : (
        <>
          {sinFiltros ? (
            <Hueco estado="vacio" texto="Activa algún tipo de acción" />
          ) : (
          <div className={campo.marco}>
            <svg viewBox="0 0 120 80" role="img" aria-label={resumen}>
              <Cesped apagado={vista === 'calor'} />
              <text className={campo.sentido} x={117} y={77} textAnchor="end">
                Ataca →
              </text>
              {vista === 'calor' ? (
                <g data-calor aria-hidden="true">
                  <defs>
                    <filter id={idFiltro} x="0" y="0" width="100%" height="100%">
                      <feGaussianBlur stdDeviation={1.6} />
                    </filter>
                  </defs>
                  <g filter={`url(#${idFiltro})`}>
                    {calor.valores.map((v, i) =>
                      v < 0.02 ? null : (
                        <rect
                          key={i}
                          x={(i % calor.columnas) * celda}
                          y={Math.floor(i / calor.columnas) * (ALTO_CAMPO / calor.filas)}
                          width={celda}
                          height={ALTO_CAMPO / calor.filas}
                          fill="var(--amarilla)"
                          fillOpacity={v}
                        />
                      ),
                    )}
                  </g>
                </g>
              ) : (
                visibles.map((accion, i) => {
                  const radio = accion.tipo === 'tiro' ? radioTiro(accion.xg) : 1.3
                  return (
                    <g key={i} transform={`translate(${accion.x} ${accion.y})`}>
                      <title>{descripcion(accion, nombres[accion.tipo]!)}</title>
                      <Simbolo tipo={accion.tipo} r={radio} color={color} accion={accion} />
                    </g>
                  )
                })
              )}
            </svg>
          </div>
          )}
          <div className={estilos.vistas} role="group" aria-label="Vista del mapa">
            {(['acciones', 'calor'] as const).map((v) => (
              <button key={v} type="button" aria-pressed={vista === v} onClick={() => setVista(v)}>
                {v === 'acciones' ? 'Acciones' : 'Calor'}
              </button>
            ))}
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
          <div className={campo.leyenda} hidden={sinFiltros}>
            {vista === 'calor' ? (
              <span className={estilos.escala}>
                menos
                <i className={estilos.degradado} />
                más acciones
                {escalaPropia && ' · escala propia de cada jugador'}
              </span>
            ) : (
              <>
                <span>Pase fallado = círculo hueco</span>
                <span>
                  <i className={campo.punto} style={{ background: 'var(--amarilla)' }} />
                  Gol
                </span>
                <span>Tamaño del tiro = xG</span>
                {visibles.some((a) => a.tipo === 'tiro' && a.xg === null) && (
                  <span>Trazo discontinuo y tamaño fijo = tiro sin xG</span>
                )}
              </>
            )}
          </div>
        </>
      )}
    </section>
  )
}
