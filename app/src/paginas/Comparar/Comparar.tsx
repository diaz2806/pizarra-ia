import { useParams } from 'react-router-dom'

import { api, type JugadorEnPartido } from '../../api'
import barras from '../../componentes/CaraACara/CaraACara.module.css'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import { Cabecera, Mapa } from '../../componentes/JugadorMapa/JugadorMapa'
import Volver from '../../componentes/Volver/Volver'
import { coloresPartido } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import { useFijarTorneo } from '../../useTorneo'
import { escribirCifra, filasComparacion } from './lectura'
import estilos from './Comparar.module.css'
import { nombreCorto } from '../../estilos/nombres'

/** Dos jugadores del mismo partido frente a frente, con las cifras que da el endpoint de jugador. */
export default function Comparar() {
  const { id, a, b } = useParams()
  const partidoId = Number(id)
  const idA = Number(a)
  const idB = Number(b)
  const { datos, error, reintentar } = useConsulta(async () => {
    const [partido, jugadorA, jugadorB] = await Promise.all([
      api.partido(partidoId),
      api.jugador(partidoId, idA),
      api.jugador(partidoId, idB),
    ])
    return { partido: partido.datos, a: jugadorA, b: jugadorB }
  }, `${id}/${a}/${b}`)
  const volver = <Volver a={`/partido/${partidoId}`}>Volver al partido</Volver>
  useFijarTorneo(datos?.partido.origen)
  useTituloPagina(
    datos && idA !== idB
      ? `Comparar · ${nombreCorto(datos.a.datos)} y ${nombreCorto(datos.b.datos)}`
      : 'Comparar jugadores',
  )

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Comparar jugadores</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar la comparación. ${error}.`}
          alReintentar={reintentar}
        >
          {volver}
        </Hueco>
      </main>
    )
  if (!datos)
    return (
      <main>
        <h1 className="solo-lectores">Comparar jugadores</h1>
        <Hueco forma="campo" texto="Cargando a los jugadores…" />
      </main>
    )

  const { partido, a: ja, b: jb } = datos
  const colores = coloresPartido(partido.local, partido.visitante)
  const colorDe = (j: JugadorEnPartido) => (j.seleccion === partido.visitante ? colores[1] : colores[0])
  // De la misma selección, cada uno con uno de los dos colores del partido para distinguirlos.
  const mismaSeleccion = ja.datos.seleccion === jb.datos.seleccion
  const colorA = mismaSeleccion ? colores[0] : colorDe(ja.datos)
  const colorB = mismaSeleccion ? colores[1] : colorDe(jb.datos)

  if (idA === idB)
    return (
      <main>
        <h1 className="solo-lectores">Comparar jugadores</h1>
        <Hueco estado="vacio" texto="Elige a dos jugadores distintos para compararlos.">
          {volver}
        </Hueco>
      </main>
    )

  const filas = filasComparacion(ja.datos, jb.datos)
  const nombreA = nombreCorto(ja.datos)
  const nombreB = nombreCorto(jb.datos)

  return (
    <main className={estilos.pagina}>
      <Volver a={`/partido/${partidoId}`}>Volver al partido</Volver>
      <h1 className="solo-lectores">
        Comparar a {nombreA} y a {nombreB}
      </h1>

      <div className={estilos.cabeceras}>
        <Cabecera
          jugador={ja.datos}
          color={colorA}
          nivel={2}
          enlace={`/partido/${partidoId}/jugador/${idA}`}
        />
        <Cabecera
          jugador={jb.datos}
          color={colorB}
          nivel={2}
          enlace={`/partido/${partidoId}/jugador/${idB}`}
        />
      </div>

      <section aria-labelledby="cara-a-cara" className="panel">
        <div className="con-fuente">
          <h2 id="cara-a-cara">Cara a cara</h2>
          <ChipFuente fuente={ja.fuente} />
          <ChipFuente fuente={jb.fuente} />
        </div>
        <p className={estilos.leyenda}>
          <span>
            <i style={{ background: colorA }} /> {nombreA}
          </span>
          <span>
            <i style={{ background: colorB }} /> {nombreB}
          </span>
        </p>
        <ul className={barras.filas}>
          {filas.map(({ nombre, a: va, b: vb, decimales }) => {
            const hayDatos = va !== null && vb !== null
            const suma = hayDatos ? va + vb : 0
            const parte = hayDatos && suma > 0 ? (va / suma) * 100 : 50
            const mayor = hayDatos && va !== vb ? (va > vb ? 'local' : 'visitante') : undefined
            const cifra = (valor: number | null, lado: 'local' | 'visitante') => (
              <span
                className={`${barras.cifra} ${barras[lado]} ${mayor === lado || (hayDatos && !mayor) ? barras.mayor : ''}`}
              >
                {escribirCifra(valor, decimales)}
              </span>
            )
            return (
              <li key={nombre} className={barras.fila}>
                <span className={barras.nombre}>{nombre}</span>
                {cifra(va, 'local')}
                <div
                  className={barras.barra}
                  role="img"
                  aria-label={`${nombre}: ${nombreA} ${escribirCifra(va, decimales)}, ${nombreB} ${escribirCifra(vb, decimales)}`}
                >
                  <span
                    className={barras.lado}
                    style={{ width: `calc(${parte}% - 1px)`, background: hayDatos ? colorA : undefined }}
                  />
                  <span
                    className={barras.lado}
                    style={{ width: `calc(${100 - parte}% - 1px)`, background: hayDatos ? colorB : undefined }}
                  />
                </div>
                {cifra(vb, 'visitante')}
              </li>
            )
          })}
        </ul>
      </section>

      <div className={estilos.mapas}>
        <Mapa
          jugador={ja.datos}
          color={colorA}
          fuente={ja.fuente}
          titulo={`Dónde actuó ${nombreA}`}
          escalaPropia
        />
        <Mapa
          jugador={jb.datos}
          color={colorB}
          fuente={jb.fuente}
          titulo={`Dónde actuó ${nombreB}`}
          escalaPropia
        />
      </div>
    </main>
  )
}
