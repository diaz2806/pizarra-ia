import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type FilaRanking, type Goleador } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import CamisetaJugador from '../../componentes/Camiseta/CamisetaJugador'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Volver from '../../componentes/Volver/Volver'
import { datosSeleccion, nombreSeleccion, sigla } from '../../estilos/selecciones'
import SelectorTorneo from '../../componentes/SelectorTorneo/SelectorTorneo'
import { enDatos } from '../../torneos'
import { useConsulta } from '../../useConsulta'
import { useTorneo } from '../../useTorneo'
import { invertir, ordenar, type Direccion } from './ordenar'
import { useTituloPagina } from '../../useTituloPagina'
import estilos from './Torneo.module.css'
import { nombreCorto } from '../../estilos/nombres'

type Clave = Exclude<keyof FilaRanking, 'seleccion_id'>

interface Columna {
  clave: Clave
  titulo: string
  decimales: number
  unidad?: string
  /** Al pulsar por primera vez: lo habitual es ver primero lo más alto, salvo en el PPDA. */
  inicial: Direccion
}

const COLUMNAS: Columna[] = [
  { clave: 'partidos', titulo: 'Partidos', decimales: 0, inicial: 'desc' },
  { clave: 'goles', titulo: 'Goles', decimales: 0, inicial: 'desc' },
  { clave: 'xg_por_partido', titulo: 'xG/partido', decimales: 2, inicial: 'desc' },
  { clave: 'tiros_por_partido', titulo: 'Tiros/partido', decimales: 1, inicial: 'desc' },
  // Cuanto menos PPDA, más presiona: el primer clic enseña a quien más presiona.
  { clave: 'ppda', titulo: 'PPDA', decimales: 2, inicial: 'asc' },
  { clave: 'field_tilt', titulo: 'Field tilt', decimales: 1, unidad: ' %', inicial: 'desc' },
  { clave: 'acierto_pase', titulo: 'Acierto de pase', decimales: 1, unidad: ' %', inicial: 'desc' },
]

const cifra = (valor: number | null, { decimales, unidad = '' }: Columna) =>
  valor === null
    ? '–'
    : valor.toLocaleString('es-ES', { minimumFractionDigits: decimales, maximumFractionDigits: decimales }) +
      unidad

const numero = (valor: number, decimales: number) =>
  valor.toLocaleString('es-ES', { minimumFractionDigits: decimales, maximumFractionDigits: decimales })

type Orden = { clave: Clave; direccion: Direccion }

const nombreDe = (fila: FilaRanking) => nombreSeleccion(fila.seleccion)

function Icono({ activa, direccion }: { activa: boolean; direccion: Direccion }) {
  if (!activa) return <ChevronsUpDown size={14} aria-hidden="true" />
  return direccion === 'asc' ? (
    <ArrowUp size={14} aria-hidden="true" />
  ) : (
    <ArrowDown size={14} aria-hidden="true" />
  )
}

function Ranking() {
  const { torneo, enlace } = useTorneo()
  const { datos, error, reintentar } = useConsulta(
    () => api.rankingTorneo(torneo.origen),
    `torneo-ranking:${torneo.origen}`,
  )
  const [orden, setOrden] = useState<Orden>({ clave: 'goles', direccion: 'desc' })

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar el ranking de selecciones. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (datos === undefined) return <Hueco forma="filas" texto="Cargando el ranking de selecciones…" />
  if (datos.datos.length === 0)
    return <Hueco estado="vacio" texto="Todavía no hay selecciones con partidos cargados." />

  const columnaActiva = orden.clave === 'seleccion' ? undefined : COLUMNAS.find((c) => c.clave === orden.clave)
  const filas = ordenar(
    datos.datos,
    (fila) => (orden.clave === 'seleccion' ? nombreDe(fila) : fila[orden.clave]),
    orden.direccion,
    nombreDe,
  )

  const ordenarPor = (clave: Clave, inicial: Direccion) =>
    setOrden((actual) =>
      actual.clave === clave ? { clave, direccion: invertir(actual.direccion) } : { clave, direccion: inicial },
    )
  const ariaSort = (clave: Clave) =>
    orden.clave !== clave ? 'none' : orden.direccion === 'asc' ? 'ascending' : 'descending'
  const titulo = columnaActiva?.titulo ?? 'Selección'

  return (
    <>
      <div
        className={estilos.desplazable}
        role="region"
        aria-label="Tabla de selecciones, con desplazamiento horizontal"
        tabIndex={0}
      >
        <table className={estilos.tabla}>
          <caption className="solo-lectores">
            Cifras de cada selección en todo el torneo. Pulsa un encabezado para ordenar.
          </caption>
          <thead>
            <tr>
              <th scope="col" aria-sort={ariaSort('seleccion')} className={estilos.primera}>
                <button type="button" onClick={() => ordenarPor('seleccion', 'asc')}>
                  Selección
                  <Icono activa={orden.clave === 'seleccion'} direccion={orden.direccion} />
                </button>
              </th>
              {COLUMNAS.map((columna) => (
                <th key={columna.clave} scope="col" aria-sort={ariaSort(columna.clave)} className={estilos.numero}>
                  <button type="button" onClick={() => ordenarPor(columna.clave, columna.inicial)}>
                    {columna.titulo}
                    <Icono activa={orden.clave === columna.clave} direccion={orden.direccion} />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((fila) => (
              <tr key={fila.seleccion_id}>
                <th scope="row" className={estilos.primera}>
                  <Link to={enlace(`/seleccion/${encodeURIComponent(fila.seleccion)}`)} className={estilos.enlace}>
                    <Bandera seleccion={fila.seleccion} />
                    <span className={estilos.sigla}>{sigla(fila.seleccion)}</span>
                    <span className={estilos.nombre}>{nombreDe(fila)}</span>
                  </Link>
                </th>
                {COLUMNAS.map((columna) => (
                  <td key={columna.clave} className={estilos.numero}>
                    {cifra(fila[columna.clave] as number | null, columna)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="solo-lectores" role="status">
        Ordenado por {titulo.toLowerCase()}, de {orden.direccion === 'asc' ? 'menor a mayor' : 'mayor a menor'}.
      </p>
      <p className={estilos.leyenda}>
        PPDA: pases del rival por cada acción defensiva; cuanto menos, más presiona. Field tilt: % de los pases
        al último tercio de un partido que hace la selección frente a su rival. Las medias son de los partidos de cada selección.
      </p>
      <div className={estilos.fuente}>
        <ChipFuente fuente={datos.fuente} />
      </div>
    </>
  )
}

function Goleadores() {
  const { torneo } = useTorneo()
  const { datos, error, reintentar } = useConsulta(
    () => api.goleadoresTorneo(torneo.origen),
    `torneo-goleadores:${torneo.origen}`,
  )

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se han podido cargar los goleadores. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (datos === undefined) return <Hueco forma="filas" texto="Cargando los goleadores…" />
  const lista: Goleador[] = datos.datos
  if (lista.length === 0) return <Hueco estado="vacio" texto="Todavía no hay goles en el torneo." />

  // Solo el ancho de las barras: la misma escala para todos, para poder compararlos.
  const escala = Math.max(...lista.map((g) => Math.max(g.goles, g.xg)), 1)

  return (
    <>
      <ol className={estilos.goleadores}>
        {lista.map((g) => {
          const color = datosSeleccion(g.seleccion)?.color ?? 'var(--cal-tenue)'
          const nombre = nombreCorto(g)
          return (
            <li key={g.jugador_id}>
              <CamisetaJugador dorsal={g.dorsal} color={color} tamano={36} />
              <div className={estilos.quien}>
                <span className={estilos.jugador}>{nombre}</span>
                <span className={estilos.equipo}>
                  <Bandera seleccion={g.seleccion} />
                  {nombreSeleccion(g.seleccion)}
                </span>
                <span
                  className={estilos.barras}
                  role="img"
                  aria-label={`${g.goles} ${g.goles === 1 ? 'gol' : 'goles'} frente a ${numero(g.xg, 2)} de xG`}
                >
                  <i className={estilos.golesBarra} style={{ width: `${(100 * g.goles) / escala}%` }} />
                  <i className={estilos.xgBarra} style={{ width: `${(100 * g.xg) / escala}%` }} />
                </span>
              </div>
              <div className={estilos.cifras}>
                <strong>{g.goles}</strong>
                <small>xG {numero(g.xg, 2)}</small>
              </div>
            </li>
          )
        })}
      </ol>
      <p className={estilos.leyenda}>
        <i className={`${estilos.clave} ${estilos.golesBarra}`} aria-hidden="true" /> Goles{' '}
        <i className={`${estilos.clave} ${estilos.xgBarra}`} aria-hidden="true" /> xG de sus tiros: si la barra
        de goles es más larga, marcó más de lo esperado. Sin la tanda de penaltis ni los goles en propia puerta.
      </p>
      <div className={estilos.fuente}>
        <ChipFuente fuente={datos.fuente} />
      </div>
    </>
  )
}

/** «La Euro en datos» o «La Copa América en datos»: las selecciones del torneo en una tabla y sus máximos goleadores. */
export default function Torneo() {
  useTituloPagina('Torneo')
  const { torneo, enlace } = useTorneo()
  return (
    <main className={estilos.pagina}>
      <Volver a={enlace('/')}>Volver al inicio</Volver>
      <h1>{enDatos(torneo)}</h1>
      <SelectorTorneo />
      <p className="sub">Cada selección en todo el torneo, y quién marcó más de lo esperado.</p>

      <div className={estilos.rejilla}>
        <section className={`panel ${estilos.ranking}`} aria-labelledby="ranking-titulo">
          <h2 id="ranking-titulo">Selecciones</h2>
          <Ranking />
        </section>
        <section className={`panel ${estilos.goleadoresPanel}`} aria-labelledby="goleadores-titulo">
          <h2 id="goleadores-titulo">Goleadores</h2>
          <Goleadores />
        </section>
      </div>
    </main>
  )
}
