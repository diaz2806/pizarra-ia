import Markdown from 'react-markdown'
import { Link, NavLink, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'

import { api, type EstiloJuego } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import Hueco from '../../componentes/Hueco/Hueco'
import { datosSeleccion, nombreSeleccion, SELECCIONES, sigla } from '../../estilos/selecciones'
import { FASES, fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import informe from '../Informe/Informe.module.css'
import Radar from './Radar'
import estilos from './Seleccion.module.css'

type Vista = 'informe' | 'rival'

const TEXTOS: Record<Vista, { carga: string; vacio: string; recurso: string }> = {
  informe: {
    carga: 'Preparando el informe de la selección…',
    vacio: 'Esta selección todavía no tiene informe.',
    recurso: 'el informe',
  },
  rival: {
    carga: 'Preparando la ficha del rival…',
    vacio: 'Todavía no hay ficha para preparar este rival.',
    recurso: 'la ficha del rival',
  },
}

const mayuscula = (texto: string) => texto.charAt(0).toUpperCase() + texto.slice(1)

function Punto({ seleccion }: { seleccion: string }) {
  return (
    <i
      className={estilos.punto}
      style={{ background: datosSeleccion(seleccion)?.color }}
      aria-hidden="true"
    />
  )
}

/** Las 24 selecciones, por orden alfabético en español: la puerta de entrada a estas pantallas. */
export function ListaSelecciones() {
  const nombres = Object.keys(SELECCIONES).sort((a, b) =>
    nombreSeleccion(a).localeCompare(nombreSeleccion(b), 'es'),
  )
  return (
    <section className={`panel ${estilos.lista}`} aria-label="Selecciones">
      <h2>Selecciones</h2>
      <p className="sub">Informe, estilo de juego y ficha para preparar al rival.</p>
      <p>
        <Link to="/rival" className={estilos.enlace}>
          Preparar rival
        </Link>
      </p>
      <ul>
        {nombres.map((nombre) => (
          <li key={nombre}>
            <Link to={`/seleccion/${encodeURIComponent(nombre)}`} className={estilos.enlace}>
              <Punto seleccion={nombre} />
              {nombreSeleccion(nombre)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Estilo({ seleccion }: { seleccion: string }) {
  const { datos, error, reintentar } = useConsulta(() => api.estilo(seleccion), seleccion)

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar el estilo de juego. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (datos === undefined) return <Hueco forma="filas" texto="Cargando el estilo de juego…" />
  if (datos === null)
    return <Hueco estado="vacio" texto="Aún no hay estilos de juego calculados para esta selección." />

  const estilo: EstiloJuego = datos.datos
  return (
    <div>
      <p className={estilos.etiqueta}>{mayuscula(estilo.etiqueta)}.</p>
      <Radar
        seleccion={nombreSeleccion(seleccion)}
        color={datosSeleccion(seleccion)?.color ?? 'var(--amarilla)'}
        valores={estilo}
        media={estilo.media_torneo}
        rango={estilo.rango_torneo}
        fuente={datos.fuente}
      />
      <p className={estilos.nota}>Medias de {estilo.partidos} partidos.</p>
      {estilo.similares.length > 0 && (
        <div className={estilos.similares}>
          <h3>Juegan parecido</h3>
          <ul>
            {estilo.similares.map((nombre) => (
              <li key={nombre}>
                <Link to={`/seleccion/${encodeURIComponent(nombre)}`} className={estilos.enlace}>
                  <Punto seleccion={nombre} />
                  {nombreSeleccion(nombre)}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

/** Sus partidos en la Euro, por fecha: del grupo a las eliminatorias. */
function CaminoEuro({ seleccion }: { seleccion: string }) {
  const { datos, error, reintentar } = useConsulta(() => api.partidos(), 'partidos')

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar su camino en la Euro. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (datos === undefined) return <Hueco forma="tarjetas" texto="Cargando su camino en la Euro…" />
  const suyos = datos.datos
    .filter((p) => p.local === seleccion || p.visitante === seleccion)
    .sort((a, b) => a.fecha.localeCompare(b.fecha) || a.id - b.id)
  if (suyos.length === 0)
    return <Hueco estado="vacio" texto="Esta selección no tiene partidos cargados." />

  return (
    <ol className={estilos.camino}>
      {suyos.map((p) => {
        const local = p.local === seleccion
        const rival = local ? p.visitante : p.local
        const [propios, ajenos] = local
          ? [p.goles_local, p.goles_visitante]
          : [p.goles_visitante, p.goles_local]
        const resultado = propios > ajenos ? 'Victoria' : propios < ajenos ? 'Derrota' : 'Empate'
        return (
          <li key={p.id}>
            <Link
              to={`/partido/${p.id}`}
              className={estilos.hito}
              aria-label={`${FASES[p.fase] ?? p.fase}: ${nombreSeleccion(seleccion)} ${propios}, ${nombreSeleccion(rival)} ${ajenos}. ${resultado}. ${fechaCorta(p.fecha)}`}
            >
              <small>{FASES[p.fase] ?? p.fase}</small>
              <Bandera seleccion={rival} />
              <span>{sigla(rival)}</span>
              <strong>
                {propios}–{ajenos}
              </strong>
              <small>{fechaCorta(p.fecha)}</small>
            </Link>
          </li>
        )
      })}
    </ol>
  )
}

function Texto({ seleccion, vista }: { seleccion: string; vista: Vista }) {
  const textos = TEXTOS[vista]
  const { datos: markdown, error, reintentar } = useConsulta(
    () => (vista === 'informe' ? api.informeSeleccion(seleccion) : api.prepararRival(seleccion)),
    `${vista}:${seleccion}`,
  )

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar ${textos.recurso}. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (markdown === undefined)
    return (
      <Hueco
        texto={textos.carga}
        detalle="Con el modelo local puede tardar varios minutos. Puedes dejar esta pestaña abierta."
      />
    )
  if (markdown.trim() === '') return <Hueco estado="vacio" texto={textos.vacio} />

  return (
    <article className={`panel ${informe.informe}`}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          // El título de la pantalla ya es el nombre de la selección.
          h1: () => null,
          table: ({ children }) => (
            <div className={informe.tabla}>
              <table>{children}</table>
            </div>
          ),
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {markdown}
      </Markdown>
    </article>
  )
}

/** Una selección: su estilo de juego y, debajo, el informe o la ficha «Preparar rival». */
export default function Seleccion({ vista }: { vista: Vista }) {
  const seleccion = useParams().nombre ?? ''

  return (
    <main className={estilos.pagina}>
      <Link to="/" className={estilos.volver}>
        Volver al inicio
      </Link>
      <h1 className={estilos.titulo}>
        <Punto seleccion={seleccion} />
        {nombreSeleccion(seleccion)}
      </h1>
      <nav className={estilos.vistas} aria-label="Vistas de la selección">
        <NavLink to={`/seleccion/${encodeURIComponent(seleccion)}`} end>
          Informe
        </NavLink>
        <NavLink to={`/seleccion/${encodeURIComponent(seleccion)}/rival`}>Preparar rival</NavLink>
      </nav>

      <section className={`panel ${estilos.estilo}`} aria-labelledby="estilo-titulo">
        <h2 id="estilo-titulo">Estilo de juego</h2>
        <Estilo seleccion={seleccion} />
      </section>

      <section className={`panel ${estilos.estilo}`} aria-labelledby="camino-titulo">
        <h2 id="camino-titulo">Camino en la Euro</h2>
        <CaminoEuro seleccion={seleccion} />
      </section>

      <Texto seleccion={seleccion} vista={vista} />
    </main>
  )
}
