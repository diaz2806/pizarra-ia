// Muestra de las camisetas: cada agente en cada estado y en los tres tamaños.
import Camiseta, { type Agente, type Estado } from '../../componentes/Camiseta/Camiseta'
import { useTituloPagina } from '../../useTituloPagina'
import estilos from './Camisetas.module.css'

const AGENTES: [Agente, string][] = [
  ['observador', 'Observador'],
  ['analista', 'Analista'],
  ['critico', 'Crítico'],
]

const ESTADOS: [Estado, string][] = [
  ['reposo', 'Reposo'],
  ['trabajando', 'Trabajando'],
  ['contento', 'Contento'],
  ['duda', 'Duda'],
]

export default function Camisetas() {
  useTituloPagina('Camisetas')
  return (
    <main className={`panel ${estilos.muestra}`}>
      <h1>Camisetas de los agentes</h1>
      <table className={estilos.tabla}>
        <thead>
          <tr>
            <td />
            {AGENTES.map(([agente, nombre]) => (
              <th key={agente} scope="col">
                {nombre}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ESTADOS.map(([estado, nombreEstado]) => (
            <tr key={estado}>
              <th scope="row">{nombreEstado}</th>
              {AGENTES.map(([agente]) => (
                <td key={agente}>
                  <div className={estilos.caso}>
                    <Camiseta agente={agente} estado={estado} tamano={64} />
                    <div className={estilos.pequenas}>
                      <Camiseta agente={agente} estado={estado} tamano={28} />
                      <Camiseta agente={agente} estado={estado} tamano={20} />
                    </div>
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  )
}
