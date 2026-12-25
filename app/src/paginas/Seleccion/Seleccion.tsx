import Markdown from 'react-markdown'
import { Link, NavLink, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'

import { api, type EstiloJuego } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import Hueco from '../../componentes/Hueco/Hueco'
import Volver from '../../componentes/Volver/Volver'
import { datosSeleccion, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { FASES, fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import informe from '../Informe/Informe.module.css'
import { Punto } from './ListaSelecciones'
import Radar from './Radar'
import { useTituloPagina } from '../../useTituloPagina'
import estilos from './Seleccion.module.css'
import { montarCuadro } from '../Inicio/cuadro'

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

/** Etiqueta corta de la fase para la tarjeta (el texto completo va para lectores). */
const FASE_CORTA: Record<string, string> = {
  'Group Stage': 'Grupos',
  'Round of 16': 'Octavos',
  'Quarter-finals': 'Cuartos',
  'Semi-finals': 'Semifinal',
  Final: 'Final',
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

  // Quien pasó una eliminatoria empatada (penaltis) se sabe por la ronda siguiente.
  const pasa = new Map(montarCuadro(datos.datos).flat().map((c) => [c.partido.id, c.ganadora]))

  return (
    <ol className={estilos.camino}>
      {suyos.map((p) => {
        const local = p.local === seleccion
        const rival = local ? p.visitante : p.local
        const [propios, ajenos] = local
          ? [p.goles_local, p.goles_visitante]
          : [p.goles_visitante, p.goles_local]
        const ganadora = propios === ajenos ? pasa.get(p.id) : undefined
        const resultado =
          propios > ajenos
            ? 'Victoria'
            : propios < ajenos
              ? 'Derrota'
              : ganadora === seleccion
                ? 'Pasa en los penaltis'
                : ganadora
                  ? 'Eliminada en los penaltis'
                  : 'Empate'
        return (
          <li key={p.id}>
            <Link
              to={`/partido/${p.id}`}
              className={estilos.hito}
              title={ganadora ? resultado : undefined}
            >
              <span className="solo-lectores">
                {`${FASES[p.fase] ?? p.fase}: ${nombreSeleccion(seleccion)} ${propios}, ${nombreSeleccion(rival)} ${ajenos}. ${resultado}. ${fechaCorta(p.fecha)}`}
              </span>
              <small aria-hidden="true">{FASE_CORTA[p.fase] ?? FASES[p.fase] ?? p.fase}</small>
              <Bandera seleccion={rival} />
              <span aria-hidden="true">{sigla(rival)}</span>
              <strong aria-hidden="true">
                {propios}–{ajenos}
              </strong>
              <small aria-hidden="true">{fechaCorta(p.fecha)}</small>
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
    <article className={`panel ${informe.informe} ${estilos.texto}`}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          // El título de la pantalla ya es el nombre de la selección.
          h1: () => null,
          table: ({ children }) => (
            <div className={estilos.tabla} tabIndex={0}>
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
  useTituloPagina(`${vista === 'rival' ? 'Preparar rival' : 'Selección'} · ${nombreSeleccion(seleccion)}`)

  return (
    <main className={estilos.pagina}>
      <Volver a="/">Volver al inicio</Volver>
      <h1 className={estilos.titulo}>
        {/* La bandera da la identidad de un vistazo, como en el marcador y el cuadro. */}
        <span className={estilos.banderaTitulo}>
          <Bandera seleccion={seleccion} />
        </span>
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
