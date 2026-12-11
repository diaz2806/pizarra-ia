import Markdown from 'react-markdown'
import { Link, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'

import { api } from '../../api'
import { useConsulta } from '../../useConsulta'
import estilos from './Informe.module.css'

/** El informe del partido: el Markdown que genera la API, con el estilo de la app. */
export default function Informe() {
  const id = Number(useParams().id)
  const { datos: markdown, error } = useConsulta(() => api.informe(id), id)

  if (error)
    return (
      <main className="aviso">
        <h1 className="solo-lectores">Informe</h1>
        <p>No se ha podido cargar el informe. {error}.</p>
        <Link to={`/partido/${id}`}>Volver al partido</Link>
      </main>
    )
  if (markdown === undefined) return <main className="aviso">Cargando el informe…</main>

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
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {markdown}
      </Markdown>
    </main>
  )
}
