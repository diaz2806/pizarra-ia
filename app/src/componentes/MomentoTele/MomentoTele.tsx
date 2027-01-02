import type { CSSProperties } from 'react'

import { nombreCorto } from '../../estilos/nombres'
import { nombreSeleccion, sigla } from '../../estilos/selecciones'
import { minutoDeJuego } from '../../replay/juego'
import type { Momento } from '../../replay/momentos'
import Bandera from '../Bandera/Bandera'
import estilos from './MomentoTele.module.css'

const NOMBRE_TARJETA = { amarilla: 'Amarilla', segunda: 'Segunda amarilla', roja: 'Roja directa' } as const

const corto = (jugador: string) => nombreCorto({ jugador })

/**
 * El rótulo de la tele para una tarjeta o un cambio, encima de El campo: la tarjeta sale
 * del bolsillo del árbitro y gira hacia la cámara; el cartel luminoso del cuarto árbitro
 * sube con quién entra y quién sale. Se va solo (lo retira la cola de `useMomentos`).
 */
export default function MomentoTele({ momento, color }: { momento: Momento; color: string }) {
  const { jugada } = momento
  const estilo = { '--color-equipo': color } as CSSProperties
  if (momento.clase === 'tarjeta') {
    const quien = jugada.jugador ? corto(jugada.jugador) : nombreSeleccion(jugada.seleccion)
    return (
      <div
        key={momento.n}
        className={estilos.tarjeta}
        data-tarjeta={momento.tarjeta}
        data-momento="tarjeta"
        style={estilo}
        role="status"
      >
        <div className={estilos.cartas} aria-hidden="true">
          {momento.tarjeta === 'segunda' && <span className={estilos.carta} data-color="amarilla" />}
          <span className={estilos.carta} data-color={momento.tarjeta === 'amarilla' ? 'amarilla' : 'roja'} />
        </div>
        <div className={estilos.rotulo}>
          <Bandera seleccion={jugada.seleccion} />
          <span className={estilos.quien}>{quien}</span>
          <span className={estilos.que}>
            {NOMBRE_TARJETA[momento.tarjeta]} · {minutoDeJuego(jugada)}
          </span>
        </div>
      </div>
    )
  }
  return (
    <div key={momento.n} className={estilos.cambio} data-momento="cambio" style={estilo} role="status">
      <div className={estilos.cartel}>
        <div className={estilos.cabecera}>
          <Bandera seleccion={jugada.seleccion} />
          <span>{sigla(jugada.seleccion)}</span>
          <span className={estilos.minuto}>{minutoDeJuego(jugada)}</span>
        </div>
        <ul aria-label={`Cambio de ${nombreSeleccion(jugada.seleccion)}`}>
          {momento.cambios.map((cambio, i) => (
            <li key={cambio.sale} style={{ animationDelay: `${300 + i * 140}ms` }}>
              {cambio.entra && (
                <span className={estilos.entra}>
                  <span className={estilos.flecha} aria-hidden="true">
                    ▲
                  </span>
                  <span className="solo-lectores">Entra </span>
                  {corto(cambio.entra)}
                </span>
              )}
              <span className={estilos.sale}>
                <span className={estilos.flecha} aria-hidden="true">
                  ▼
                </span>
                <span className="solo-lectores">Sale </span>
                {corto(cambio.sale)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
