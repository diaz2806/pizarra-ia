import { useParams } from 'react-router-dom'

import {
  api,
  type Consulta,
  type Fuente,
  type JugadorEnPartido,
  type Partido as DatosPartido,
} from '../../api'
import ComparaCon from '../../componentes/ComparaCon/ComparaCon'
import TarjetaCifra from '../../componentes/TarjetaCifra/TarjetaCifra'
import Hueco from '../../componentes/Hueco/Hueco'
import { Cabecera, coma, Mapa } from '../../componentes/JugadorMapa/JugadorMapa'
import Volver from '../../componentes/Volver/Volver'
import NoEncontrada from '../NoEncontrada/NoEncontrada'
import SinConexion from '../SinConexion/SinConexion'
import { nombreCorto } from '../../estilos/nombres'
import { coloresPartido, nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import { useFijarTorneo } from '../../useTorneo'
import estilos from './Jugador.module.css'
import PorDondeAnduvo from './PorDondeAnduvo'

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
  useFijarTorneo(datos?.partido.origen)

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
      <Cifras360 partido={partido} jugadorId={jugadorId} />
      <PorDondeAnduvo partido={partido} jugadorId={jugadorId} color={color} />
      <Mapa jugador={jugador.datos} color={color} fuente={jugador.fuente} />
    </main>
  )
}

const Tarjeta = TarjetaCifra

/**
 * Las cifras 360 (ADR 0018): rivales superados por pase y presión al recibir. Son opcionales:
 * en un partido sin datos 360 (subido) o si la API falla, la sección no sale y el resto de la
 * página sigue igual. Solo cuentan lo que se ve en cámara.
 */
function Cifras360({ partido, jugadorId }: { partido: DatosPartido; jugadorId: number }) {
  const subido = partido.origen === 'subido'
  const { datos } = useConsulta(
    async () => {
      if (subido) return null
      const [rivales, presion] = await Promise.all([
        api.rivalesSuperados(partido.id),
        api.presionAlRecibir(partido.id),
      ])
      return { rivales, presion }
    },
    subido ? '' : `360/${partido.id}`,
  )
  if (!datos?.rivales || !datos.presion || datos.rivales.aviso || datos.presion.aviso) return null
  if (datos.rivales.datos.selecciones.length === 0) return null

  const rivales = datos.rivales.datos.jugadores.find((j) => j.jugador_id === jugadorId)
  const presion = datos.presion.datos.jugadores.find((j) => j.jugador_id === jugadorId)
  const filtros = { partido_id: partido.id, jugador_id: jugadorId }
  const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`
  return (
    <section aria-labelledby="cifras-360">
      <h2 id="cifras-360" className="solo-lectores">
        Cifras con datos 360
      </h2>
      <ul className={estilos.tarjetas360} data-tarjetas data-tarjetas-360>
        <Tarjeta
          nombre="Rivales superados por pase"
          valor={rivales?.por_pase != null ? coma(rivales.por_pase) : '—'}
          nota={
            rivales
              ? `${plural(rivales.rivales_superados, 'rival', 'rivales')} en ${plural(rivales.pases, 'pase medible', 'pases medibles')}`
              : 'Sin pases medibles en cámara'
          }
          fuente={{ ...datos.rivales.fuente, filtros }}
        />
        <Tarjeta
          nombre="Presión al recibir"
          valor={presion ? coma(presion.presion_media) : '—'}
          nota={
            presion
              ? `Rivales a menos de 5 m, en ${plural(presion.recepciones, 'recepción', 'recepciones')}`
              : 'Sin recepciones medibles en cámara'
          }
          fuente={{ ...datos.presion.fuente, filtros }}
        />
      </ul>
      <p className={estilos.aviso360}>Solo cuenta lo que se ve en la cámara de la tele.</p>
    </section>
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
          nota={
            e.xg === null
              ? 'Sin xG en los datos de origen'
              : e.fuente_xg === 'propio'
                ? 'xG propio (modelo de TacticFox)'
                : undefined
          }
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
