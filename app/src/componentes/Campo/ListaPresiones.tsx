import { api, type PresionDestacada } from '../../api'
import { useConsulta } from '../../useConsulta'
import { nombreSeleccion } from '../../estilos/selecciones'
import type { RelojVivo } from '../../replay/useReplay'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** El `t` del replay de un segundo de juego de un periodo (la inversa de `momentoDeJuego`). */
export function tDelReplay(vivo: RelojVivo, periodo: number, segundo: number): number {
  const jugadas = vivo.jugadas().filter((j) => j.periodo === periodo)
  let referencia = jugadas[0]
  for (const jugada of jugadas) {
    if (jugada.minuto * 60 + jugada.segundo > segundo) break
    referencia = jugada
  }
  if (!referencia) return segundo
  return referencia.t + (segundo - (referencia.minuto * 60 + referencia.segundo))
}

/** «23'» o «45+2'», como el marcador. */
function minuto(periodo: number, segundo: number): string {
  const fin = { 1: 45, 2: 90, 3: 105, 4: 120 }[periodo] ?? 120
  const m = Math.floor(segundo / 60) + 1
  return m > fin ? `${fin}+${m - fin}'` : `${m}'`
}

/**
 * Las presiones destacadas del partido (3 o más rivales sobre quien lleva el balón), con si
 * recuperaron. Pulsar una lleva el replay a ese momento, unos segundos antes.
 */
export default function ListaPresiones({
  partidoId,
  lados,
  vivo,
  saltarA,
}: {
  partidoId: number
  lados: Lados
  vivo: RelojVivo
  saltarA: (t: number) => void
}) {
  const consulta = useConsulta(() => api.presiones(partidoId), String(partidoId))
  const lista: PresionDestacada[] = consulta.datos?.datos ?? []
  if (!consulta.datos || lista.length === 0) return null
  const nombre = (lado: 'local' | 'visitante') => (lado === 'local' ? lados.local : lados.visitante)
  return (
    <section className={estilos.presiones} aria-label="Presiones del partido">
      <h3>
        Presiones <ChipFuente fuente={consulta.datos.fuente} />
      </h3>
      <ol>
        {lista.map((p) => (
          <li key={`${p.periodo}-${p.desde}`}>
            <button
              type="button"
              onClick={() => saltarA(Math.max(tDelReplay(vivo, p.periodo, p.desde) - 3, 0))}
              title={p.nombres.filter(Boolean).join(', ')}
            >
              <b>{minuto(p.periodo, p.desde)}</b>
              <i className={estilos.punto} style={{ background: lados.colorDe(nombre(p.presiona)) }} />
              {nombreSeleccion(nombre(p.presiona))} · {p.jugadores} encima
              <span className={p.recupera ? estilos.recupera : estilos.noRecupera}>
                {p.recupera ? 'La recupera' : 'Sale'}
              </span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  )
}
