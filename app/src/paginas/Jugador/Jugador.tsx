import type { CSSProperties } from 'react'
import { useParams } from 'react-router-dom'

import { api, type Consulta, type Fuente, type JugadorEnPartido } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import ComparaCon from '../../componentes/ComparaCon/ComparaCon'
import Contador from '../../componentes/Contador/Contador'
import Hueco from '../../componentes/Hueco/Hueco'
import { Cabecera, coma, Mapa } from '../../componentes/JugadorMapa/JugadorMapa'
import Volver from '../../componentes/Volver/Volver'
import { coloresPartido } from '../../estilos/selecciones'
import { hayMovimiento } from '../../movimiento'
import { useConsulta } from '../../useConsulta'
import estilos from './Jugador.module.css'

export default function Jugador() {
  const { id, jid } = useParams()
  const partidoId = Number(id)
  const jugadorId = Number(jid)
  const { datos, error, reintentar } = useConsulta(async () => {
    const [partido, jugador] = await Promise.all([
      api.partido(partidoId),
      api.jugador(partidoId, jugadorId),
    ])
    return { partido: partido.datos, jugador }
  }, `${id}/${jid}`)
  const volver = <Volver a={`/partido/${partidoId}`}>Volver al partido</Volver>

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Jugador en el partido</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar al jugador. ${error}.`}
          alReintentar={reintentar}
        >
          {volver}
        </Hueco>
      </main>
    )
  if (!datos)
    return (
      <main>
        <h1 className="solo-lectores">Jugador en el partido</h1>
        <Hueco forma="campo" texto="Cargando al jugador…" />
      </main>
    )

  const { partido, jugador } = datos
  const colores = coloresPartido(partido.local, partido.visitante)
  const color = jugador.datos.seleccion === partido.visitante ? colores[1] : colores[0]
  return (
    <main className={estilos.pagina}>
      <div className={estilos.acciones}>
        <Volver a={`/partido/${partidoId}`}>Volver al partido</Volver>
        <ComparaCon
          partidoId={partidoId}
          jugadorId={jugadorId}
          local={partido.local}
          visitante={partido.visitante}
        />
      </div>
      <Cabecera jugador={jugador.datos} color={color} />
      <Cifras jugador={jugador} />
      <Mapa jugador={jugador.datos} color={color} fuente={jugador.fuente} />
    </main>
  )
}

function Tarjeta({
  indice,
  nombre,
  valor,
  nota,
  fuente,
}: {
  /** Posición en la fila: escalona la entrada (40 ms entre tarjetas). */
  indice: number
  nombre: string
  valor: string
  nota?: string
  fuente: Fuente
}) {
  return (
    <li
      className={hayMovimiento() ? `${estilos.tarjeta} entra` : estilos.tarjeta}
      style={{ '--i': indice } as CSSProperties}
    >
      <div className="con-fuente">
        <h3>{nombre}</h3>
        <ChipFuente fuente={fuente} />
      </div>
      <Contador className={estilos.valor} texto={valor} />
      {nota && <p className={estilos.nota}>{nota}</p>}
    </li>
  )
}

/** Las cifras llegan calculadas por la API: aquí solo se escriben. */
function Cifras({ jugador }: { jugador: Consulta<JugadorEnPartido> }) {
  const { estadisticas: e, xt, minutos, titular } = jugador.datos
  const { filtros } = jugador.fuente
  const evento: Fuente = { tabla: 'gold.evento', filtros }
  const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

  return (
    <section aria-labelledby="cifras">
      <h2 id="cifras" className="solo-lectores">
        Cifras del partido
      </h2>
      <ul className={estilos.tarjetas}>
        <Tarjeta
          indice={0}
          nombre="Minutos"
          valor={`${minutos}'`}
          nota={titular ? 'Salió en el once' : 'Entró desde el banquillo'}
          fuente={{ tabla: 'gold.alineacion, gold.evento', filtros }}
        />
        <Tarjeta
          indice={1}
          nombre="Pases"
          valor={`${e.pases_completados} de ${e.pases}`}
          nota={`${e.pases_ultimo_tercio} en el último tercio`}
          fuente={evento}
        />
        <Tarjeta
          indice={2}
          nombre="Tiros"
          valor={String(e.tiros)}
          nota={`${plural(e.goles, 'gol', 'goles')}, ${e.tiros_a_puerta} a puerta`}
          fuente={evento}
        />
        <Tarjeta indice={3} nombre="xG" valor={coma(e.xg)} fuente={evento} />
        <Tarjeta
          indice={4}
          nombre="xT"
          valor={xt ? coma(xt.xt) : '—'}
          nota={xt ? plural(xt.acciones, 'acción', 'acciones') : 'Sin acciones con xT'}
          fuente={{ tabla: 'gold.xt_jugador', filtros }}
        />
        <Tarjeta
          indice={5}
          nombre="Recuperaciones"
          valor={String(e.recuperaciones)}
          nota={plural(e.intercepciones, 'intercepción', 'intercepciones')}
          fuente={evento}
        />
        <Tarjeta indice={6} nombre="Presiones" valor={String(e.presiones)} fuente={evento} />
        <Tarjeta
          indice={7}
          nombre="Faltas"
          valor={String(e.faltas_cometidas)}
          nota={`${e.faltas_recibidas} recibidas`}
          fuente={evento}
        />
      </ul>
    </section>
  )
}
