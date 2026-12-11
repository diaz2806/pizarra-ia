import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api, type Consulta, type Partido as DatosPartido } from '../../api'
import Campo from '../../componentes/Campo/Campo'
import Hueco from '../../componentes/Hueco/Hueco'
import Controles from '../../componentes/Marcador/Controles'
import Marcador from '../../componentes/Marcador/Marcador'
import { useReplay } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import estilos from './Partido.module.css'

// En móvil se ve una cada vez; en pantallas mayores, todas.
const PESTANAS = ['Directo', 'Vestuario', 'Datos', 'Pregunta'] as const
type Pestana = (typeof PESTANAS)[number]

export default function Partido() {
  const id = Number(useParams().id)
  const { datos: partido, error } = useConsulta(() => api.partido(id), id)

  if (error)
    return (
      <main className="aviso">
        <p>No se ha podido cargar el partido. {error}.</p>
        <Link to="/">Elegir otro partido</Link>
      </main>
    )
  if (!partido) return <main className="aviso">Cargando el partido…</main>

  // La clave reinicia el replay al cambiar de partido.
  return <Centro key={id} partido={partido} />
}

function Centro({ partido }: { partido: Consulta<DatosPartido> }) {
  const [pestana, setPestana] = useState<Pestana>('Directo')
  const replay = useReplay(partido.datos.id)

  const zona = (nombre: string, de: Pestana) =>
    `panel ${nombre} ${pestana === de ? '' : estilos.oculta}`

  return (
    <>
      <Marcador partido={partido} replay={replay} />
      <Controles replay={replay} />

      <main className={estilos.rejilla}>
        <section className={zona(estilos.campo!, 'Directo')}>
          <Campo partido={partido.datos} replay={replay} />
        </section>
        <section className={zona(estilos.momentum!, 'Directo')}>
          <h2>Quién mandó en cada tramo</h2>
          <Hueco texto="Aquí irá el dominio territorial por tramo, con las marcas de alerta." />
        </section>
        <aside className={zona(estilos.vestuario!, 'Vestuario')}>
          <h2>Vestuario</h2>
          <Hueco
            texto="Aquí irán las alertas, la explicación del Analista y la revisión del Crítico."
            clase={estilos.feed}
          />
        </aside>
        <section className={zona(estilos.caraACara!, 'Datos')}>
          <h2>Cara a cara</h2>
          <Hueco texto="Aquí irán xG, tiros, pases, acierto y dominio de las dos selecciones." />
        </section>
        <section className={zona(estilos.pregunta!, 'Pregunta')}>
          <h2>Pregunta al Analista</h2>
          <Hueco texto="Aquí irá el chat, con las fuentes de cada respuesta." />
        </section>
      </main>

      <nav className={estilos.pestanas} aria-label="Secciones">
        {PESTANAS.map((nombre) => (
          <button
            key={nombre}
            type="button"
            aria-current={pestana === nombre ? 'true' : undefined}
            onClick={() => setPestana(nombre)}
          >
            {nombre}
          </button>
        ))}
      </nav>
    </>
  )
}
