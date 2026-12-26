import { useParams } from 'react-router-dom'

import { api, type Consulta, type Fuente, type JugadorEnPartido } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import ComparaCon from '../../componentes/ComparaCon/ComparaCon'
import Contador from '../../componentes/Contador/Contador'
import Hueco from '../../componentes/Hueco/Hueco'
import { Cabecera, coma, Mapa } from '../../componentes/JugadorMapa/JugadorMapa'
import Volver from '../../componentes/Volver/Volver'
import NoEncontrada from '../NoEncontrada/NoEncontrada'
import SinConexion from '../SinConexion/SinConexion'
import { nombreCorto } from '../../estilos/nombres'
import { coloresPartido, nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import estilos from './Jugador.module.css'

export default function Jugador() {
  const { id, jid } = useParams()
  const partidoId = Number(id)
  const jugadorId = Number(jid)
  const { datos, error, noEncontrado, sinConexion, reintentar } = useConsulta(async () => {
    const [partido, jugador] = await Promise.all([
      api.partido(partidoId),
      api.jugador(partidoId, jugadorId),
    ])
    return { partido: partido.datos, jugador }
  }, `${id}/${jid}`)
  const volver = <Volver a={`/partido/${partidoId}`}>Volver al partido</Volver>
  useTituloPagina(datos ? `${nombreCorto(datos.jugador.datos)} · ${nombreSeleccion(datos.jugador.datos.seleccion)}` : 'Jugador')

  if (noEncontrado) {
    return <NoEncontrada detalle="Ese jugador no está en los datos de este partido." />
  }
  if (error && sinConexion) return <SinConexion alReintentar={reintentar}>{volver}</SinConexion>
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
      <main className={estilos.pagina}>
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
  nombre,
  valor,
  nota,
  fuente,
}: {
  nombre: string
  valor: string
  nota?: string
  fuente: Fuente
}) {
  return (
    <li className={estilos.tarjeta}>
      <div className="con-fuente">
        <h3>{nombre}</h3>
        <ChipFuente fuente={fuente} />
      </div>
      <p className={estilos.valor}>
        <Contador valor={valor} />
      </p>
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
      <ul className={estilos.tarjetas} data-tarjetas>
        <Tarjeta
          nombre="Minutos"
          valor={`${minutos}'`}
          nota={titular ? 'Salió en el once' : 'Entró desde el banquillo'}
          fuente={{ tabla: 'gold.alineacion, gold.evento', filtros }}
        />
        <Tarjeta
          nombre="Pases"
          valor={`${e.pases_completados} de ${e.pases}`}
          nota={`${e.pases_ultimo_tercio} en el último tercio`}
          fuente={evento}
        />
        <Tarjeta
          nombre="Tiros"
          valor={String(e.tiros)}
          nota={`${plural(e.goles, 'gol', 'goles')}, ${e.tiros_a_puerta} a puerta`}
          fuente={evento}
        />
        <Tarjeta
          nombre="xG"
          valor={e.xg === null ? '—' : coma(e.xg)}
          nota={e.xg === null ? 'Sin xG en los datos de origen' : undefined}
          fuente={evento}
        />
        <Tarjeta
          nombre="xT"
          valor={xt ? coma(xt.xt) : '—'}
          nota={xt ? plural(xt.acciones, 'acción', 'acciones') : 'Sin acciones con xT'}
          fuente={{ tabla: 'gold.xt_jugador', filtros }}
        />
        <Tarjeta
          nombre="Recuperaciones"
          valor={String(e.recuperaciones)}
          nota={plural(e.intercepciones, 'intercepción', 'intercepciones')}
          fuente={evento}
        />
        <Tarjeta nombre="Presiones" valor={String(e.presiones)} fuente={evento} />
        <Tarjeta
          nombre="Faltas"
          valor={String(e.faltas_cometidas)}
          nota={`${e.faltas_recibidas} recibidas`}
          fuente={evento}
        />
      </ul>
    </section>
  )
}
