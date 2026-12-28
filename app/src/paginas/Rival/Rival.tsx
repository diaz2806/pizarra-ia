import Markdown from 'react-markdown'
import { useSearchParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'

import { api, type EstiloJuego } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Volver from '../../componentes/Volver/Volver'
import { datosSeleccion, nombreSeleccion, SELECCIONES } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import informe from '../Informe/Informe.module.css'
import { useTituloPagina } from '../../useTituloPagina'
import { useTorneo } from '../../useTorneo'
import estilos from './Rival.module.css'

const nombres = Object.keys(SELECCIONES).sort((a, b) =>
  nombreSeleccion(a).localeCompare(nombreSeleccion(b), 'es'),
)

const cifra = (valor: number | null | undefined, decimales = 1, unidad = '') =>
  valor == null
    ? 'Sin dato'
    : `${valor.toLocaleString('es-ES', { maximumFractionDigits: decimales })}${unidad}`

const FILAS: { nombre: string; valor: (e: EstiloJuego) => string }[] = [
  { nombre: 'PPDA', valor: (e) => cifra(e.ppda) },
  { nombre: 'Altura de recuperación', valor: (e) => cifra(e.altura_recuperacion) },
  { nombre: 'Dominio territorial (field tilt)', valor: (e) => cifra(e.field_tilt, 1, ' %') },
  { nombre: 'Pases completados por partido', valor: (e) => cifra(e.pases, 0) },
]

/** Estilo de las dos selecciones, una al lado de la otra. Si falta una, se dice cuál. */
function Comparativa({ propia, rival }: { propia: string; rival: string }) {
  const { datos, error, reintentar } = useConsulta(
    () =>
      Promise.all([
        api.estilo(propia, datosSeleccion(propia)?.torneo),
        api.estilo(rival, datosSeleccion(rival)?.torneo),
      ]),
    `estilo:${propia}:${rival}`,
  )

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar el estilo de juego. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (datos === undefined) return <Hueco forma="filas" texto="Comparando los estilos de juego…" />
  const [mio, suyo] = datos
  if (!mio || !suyo)
    return (
      <Hueco
        estado="vacio"
        texto={`Aún no hay estilos de juego calculados para ${nombreSeleccion(mio ? rival : propia)}.`}
      />
    )

  return (
    <div>
      <p className={estilos.etiqueta}>
        <strong>{nombreSeleccion(rival)}:</strong> {suyo.datos.etiqueta}.
      </p>
      <div className={estilos.tabla} tabIndex={0}>
        <table>
          <caption className={estilos.oculto}>Estilo de juego de las dos selecciones</caption>
          <thead>
            <tr>
              <th scope="col">Rasgo</th>
              <th scope="col">{nombreSeleccion(propia)}</th>
              <th scope="col">{nombreSeleccion(rival)}</th>
            </tr>
          </thead>
          <tbody>
            {FILAS.map(({ nombre, valor }) => (
              <tr key={nombre}>
                <th scope="row">{nombre}</th>
                <td>{valor(mio.datos)}</td>
                <td>{valor(suyo.datos)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ChipFuente fuente={suyo.fuente} />
    </div>
  )
}

/** La ficha del rival: lo que genera el Analista, con la cita de StatsBomb al final. */
function Ficha({ rival }: { rival: string }) {
  const { datos: markdown, error, reintentar } = useConsulta(
    () => api.prepararRival(rival, datosSeleccion(rival)?.torneo),
    `rival:${rival}`,
  )

  if (error)
    return (
      <Hueco
        estado="error"
        texto={`No se ha podido cargar la ficha del rival. ${error}.`}
        alReintentar={reintentar}
      />
    )
  if (markdown === undefined)
    return (
      <Hueco
        texto="Preparando la ficha del rival…"
        detalle="Con el modelo local puede tardar varios minutos. Puedes dejar esta pestaña abierta."
      />
    )
  if (markdown.trim() === '')
    return <Hueco estado="vacio" texto="Todavía no hay ficha para preparar este rival." />

  return (
    <article className={`panel ${informe.informe} ${estilos.texto}`}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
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

function Selector({
  id,
  etiqueta,
  valor,
  excluida,
  alCambiar,
}: {
  id: string
  etiqueta: string
  valor: string
  excluida: string
  alCambiar: (valor: string) => void
}) {
  return (
    <div className={estilos.campo}>
      <label htmlFor={id}>{etiqueta}</label>
      <select id={id} value={valor} onChange={(e) => alCambiar(e.target.value)}>
        <option value="">Elige una selección</option>
        {nombres.map((nombre) => (
          <option key={nombre} value={nombre} disabled={nombre === excluida}>
            {nombreSeleccion(nombre)}
          </option>
        ))}
      </select>
    </div>
  )
}

/**
 * Preparar rival: el usuario elige su selección y el rival (`?propia=Spain&rival=England`,
 * así el enlace se puede compartir). Se enseñan los dos estilos y la ficha del rival.
 */
export default function Rival() {
  useTituloPagina('Preparar rival')
  const { enlace } = useTorneo()
  const [params, fijarParams] = useSearchParams()
  const pedida = (nombre: string) => {
    const valor = params.get(nombre) ?? ''
    return valor in SELECCIONES ? valor : ''
  }
  const propia = pedida('propia')
  const rival = pedida('rival')

  const cambiar = (clave: 'propia' | 'rival', valor: string) => {
    const nuevos = new URLSearchParams(params)
    if (valor) nuevos.set(clave, valor)
    else nuevos.delete(clave)
    fijarParams(nuevos, { replace: true })
  }

  return (
    <main className={estilos.pagina}>
      <Volver a={enlace('/')}>Volver al inicio</Volver>
      <h1 className={estilos.titulo}>Preparar rival</h1>
      <p className="sub">Elige tu selección y la que vas a enfrentar.</p>

      <form className={`panel ${estilos.selectores}`} onSubmit={(e) => e.preventDefault()}>
        <Selector
          id="propia"
          etiqueta="Mi selección"
          valor={propia}
          excluida={rival}
          alCambiar={(v) => cambiar('propia', v)}
        />
        <Selector
          id="rival"
          etiqueta="Rival"
          valor={rival}
          excluida={propia}
          alCambiar={(v) => cambiar('rival', v)}
        />
      </form>

      {!propia || !rival ? (
        <Hueco
          estado="vacio"
          texto="Elige tu selección y el rival para ver cómo prepararlo."
        />
      ) : (
        <>
          <section className={`panel ${estilos.comparativa}`} aria-labelledby="comparativa-titulo">
            <h2 id="comparativa-titulo">Cómo juegan</h2>
            <Comparativa propia={propia} rival={rival} />
          </section>
          <Ficha rival={rival} />
        </>
      )}
    </main>
  )
}
