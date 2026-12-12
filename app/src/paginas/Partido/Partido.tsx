import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api, type Consulta, type Partido as DatosPartido } from '../../api'
import Campo from '../../componentes/Campo/Campo'
import CaraACara from '../../componentes/CaraACara/CaraACara'
import Hueco from '../../componentes/Hueco/Hueco'
import Controles from '../../componentes/Marcador/Controles'
import Marcador from '../../componentes/Marcador/Marcador'
import Momentum from '../../componentes/Momentum/Momentum'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import Vestuario from '../../componentes/Vestuario/Vestuario'
import { useReplay } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import estilos from './Partido.module.css'

// En móvil se ve una cada vez; en pantallas mayores, todas.
const PESTANAS = ['Directo', 'Vestuario', 'Datos', 'Pregunta'] as const
type Pestana = (typeof PESTANAS)[number]

export default function Partido() {
  const id = Number(useParams().id)
  const { datos: partido, error, reintentar } = useConsulta(() => api.partido(id), id)

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Partido</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar el partido. ${error}.`}
          alReintentar={reintentar}
        >
          <Link to="/">Elegir otro partido</Link>
        </Hueco>
      </main>
    )
  if (!partido)
    return (
      <main>
        <h1 className="solo-lectores">Partido</h1>
        <Hueco texto="Cargando el partido…" />
      </main>
    )

  // La clave reinicia el replay al cambiar de partido.
  return <Centro key={id} partido={partido} />
}

function Centro({ partido }: { partido: Consulta<DatosPartido> }) {
  const [pestana, setPestana] = useState<Pestana>('Directo')
  const replay = useReplay(partido.datos.id)
  const {
    datos: metricas,
    error: errorMetricas,
    reintentar,
  } = useConsulta(() => api.metricas(partido.datos.id), partido.datos.id)
  const huecoMetricas = errorMetricas ? (
    <Hueco
      estado="error"
      texto={`No se han podido cargar las métricas. ${errorMetricas}.`}
      alReintentar={reintentar}
    />
  ) : (
    <Hueco texto="Cargando las métricas…" />
  )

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
          {metricas ? (
            <Momentum partido={partido.datos} tramos={metricas.tramos} replay={replay} />
          ) : (
            <>
              <h2>Quién mandó en cada tramo</h2>
              {huecoMetricas}
            </>
          )}
        </section>
        <Vestuario
          partidoId={partido.datos.id}
          replay={replay}
          className={zona(estilos.vestuario!, 'Vestuario')}
        />
        <section className={zona(estilos.caraACara!, 'Datos')}>
          {metricas ? (
            <CaraACara partido={partido.datos} metricas={metricas} />
          ) : (
            <>
              <h2>Cara a cara</h2>
              {huecoMetricas}
            </>
          )}
          <Link to={`/partido/${partido.datos.id}/informe`} className={estilos.informe}>
            Leer el informe del partido
          </Link>
        </section>
        <section className={zona(estilos.pregunta!, 'Pregunta')}>
          <Pregunta partido={partido.datos} />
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
