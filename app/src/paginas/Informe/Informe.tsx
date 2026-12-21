import type { CSSProperties } from 'react'
import Markdown from 'react-markdown'
import { Link, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'

import { api } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import Hueco from '../../componentes/Hueco/Hueco'
import { SELECCIONES } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import estilos from './Informe.module.css'

/** El informe llega con los nombres de Gold (inglés): se muestran en español, como en el resto de la app. */
function enEspanol(markdown: string): string {
  return Object.entries(SELECCIONES).reduce(
    (texto, [ingles, { nombre }]) => texto.replace(new RegExp(`\\b${ingles}\\b`, 'g'), nombre),
    markdown,
  )
}

/** El informe del partido: el Markdown que genera la API, con el estilo de la app. */
export default function Informe() {
  const id = Number(useParams().id)
  const { datos: markdown, error, reintentar } = useConsulta(() => api.informe(id), id)

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar el informe. ${error}.`}
          alReintentar={reintentar}
        >
          <Link to={`/partido/${id}`}>Volver al partido</Link>
        </Hueco>
      </main>
    )
  if (markdown === undefined)
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco
          texto="Preparando el informe del partido…"
          detalle="Con el modelo local puede tardar varios minutos. Puedes dejar esta pestaña abierta."
        />
      </main>
    )
  if (markdown.trim() === '')
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco estado="vacio" texto="Este partido todavía no tiene informe.">
          <Link to={`/partido/${id}`}>Volver al partido</Link>
        </Hueco>
      </main>
    )

  return (
    <main className={`panel ${estilos.informe}`}>
      <Link to={`/partido/${id}`} className={estilos.volver}>
        Volver al partido
      </Link>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          // La tabla se desplaza sola en pantallas estrechas, sin ensanchar la página.
          table: ({ children }) => (
            <div className={estilos.tabla}>
              <table>{children}</table>
            </div>
          ),
          // Una celda que es solo el nombre de una selección lleva su bandera y su color.
          td: ({ children }) => {
            const texto = typeof children === 'string' ? children.trim() : ''
            const clave = Object.keys(SELECCIONES).find((k) => SELECCIONES[k]!.nombre === texto)
            if (!clave) return <td>{children}</td>
            return (
              <td>
                <span
                  className={estilos.seleccion}
                  style={{ '--color-seleccion': SELECCIONES[clave]!.color } as CSSProperties}
                >
                  <Bandera seleccion={clave} />
                  {texto}
                </span>
              </td>
            )
          },
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {enEspanol(markdown)}
      </Markdown>
    </main>
  )
}
