import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

import type { Fuente } from '../../api'
import { describirFiltros, describirTablas } from '../ChipFuente/ChipFuente'
import estilos from './FuentesVista.module.css'

type Registrar = (fuente: Fuente) => () => void

const Contexto = createContext<{ fuentes: Fuente[]; registrar: Registrar } | null>(null)

const clave = (fuente: Fuente) => `${fuente.tabla}|${JSON.stringify(fuente.filtros)}`

/**
 * Las fuentes de lo que se ve ahora: cada `ChipFuente` se apunta al montarse y se va al
 * desmontarse. Cambia con la vista, porque cada página monta sus propios chips.
 */
export function ProveedorFuentes({ children }: { children: ReactNode }) {
  const [usos, setUsos] = useState(new Map<string, { fuente: Fuente; veces: number }>())

  const registrar: Registrar = (fuente) => {
    const id = clave(fuente)
    setUsos((previos) => {
      const siguientes = new Map(previos)
      const uso = siguientes.get(id)
      siguientes.set(id, { fuente, veces: (uso?.veces ?? 0) + 1 })
      return siguientes
    })
    return () =>
      setUsos((previos) => {
        const siguientes = new Map(previos)
        const uso = siguientes.get(id)
        if (!uso || uso.veces <= 1) siguientes.delete(id)
        else siguientes.set(id, { ...uso, veces: uso.veces - 1 })
        return siguientes
      })
  }

  const fuentes = [...usos.values()]
    .map((uso) => uso.fuente)
    .sort((a, b) => clave(a).localeCompare(clave(b)))
  return <Contexto.Provider value={{ fuentes, registrar }}>{children}</Contexto.Provider>
}

/** Apunta `fuente` en «Fuentes de esta vista» mientras el componente esté montado. */
export function useRegistrarFuente(fuente: Fuente) {
  const contexto = useContext(Contexto)
  const id = clave(fuente)
  const registrar = contexto?.registrar
  useEffect(() => registrar?.(fuente), [id]) // eslint-disable-line react-hooks/exhaustive-deps
}

/** Todas las tablas de Gold de las que salen las cifras de la vista, juntas. */
export default function FuentesVista() {
  const fuentes = useContext(Contexto)?.fuentes ?? []
  if (!fuentes.length) return null

  // Discreto a propósito: una línea pequeña al pie, plegada. El detalle de cada dato ya
  // está en su ⓘ; aquí solo se juntan, por si alguien quiere verlas todas.
  return (
    <details className={estilos.fuentes}>
      <summary>Fuentes de los datos de esta vista ({fuentes.length})</summary>
      <p className={estilos.explica}>
        Cada cifra sale de una tabla de Gold, calculada desde StatsBomb Open Data. El icono ⓘ junto a
        cada dato dice de cuál.
      </p>
      <ul>
        {fuentes.map((fuente) => (
          <li key={clave(fuente)}>
            <span className={estilos.tabla}>{describirTablas(fuente)}</span>
            {describirFiltros(fuente) && ` · ${describirFiltros(fuente)}`}{' '}
            <span className={estilos.tecnico}>({fuente.tabla})</span>
          </li>
        ))}
      </ul>
    </details>
  )
}
