import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api } from '../../api'
import Hueco from '../../componentes/Hueco/Hueco'
import Marcador from '../../componentes/Marcador/Marcador'
import { useConsulta } from '../../useConsulta'
import estilos from './Partido.module.css'

// En móvil se ve una cada vez; en pantallas mayores, todas.
const PESTANAS = ['Directo', 'Vestuario', 'Datos', 'Pregunta'] as const
type Pestana = (typeof PESTANAS)[number]

export default function Partido() {
  const id = Number(useParams().id)
  const { datos: partido, error } = useConsulta(() => api.partido(id), id)
  const [pestana, setPestana] = useState<Pestana>('Directo')

  if (error)
    return (
      <main className="aviso">
        <p>No se ha podido cargar el partido. {error}.</p>
        <Link to="/">Elegir otro partido</Link>
      </main>
    )
  if (!partido) return <main className="aviso">Cargando el partido…</main>

  const zona = (nombre: string, de: Pestana) =>
    `panel ${nombre} ${pestana === de ? '' : estilos.oculta}`

  return (
    <>
      <Marcador partido={partido} />
      <Hueco texto="Aquí irán los controles del replay." clase={estilos.controles} />

      <main className={estilos.rejilla}>
        <section className={zona(estilos.campo!, 'Directo')}>
          <h2>El campo</h2>
          <Hueco
            texto="Aquí irá el campo, con las capas Jugadas, Tiros y Red de pases."
            clase={estilos.cesped}
          />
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
