import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import estilos from './Volver.module.css'

interface Props {
  /** Destino: `/` para el inicio, `/partido/:id` para el partido. */
  a: string
  /** Texto del botón, por ejemplo «Volver al partido». */
  children: string
}

/** Botón secundario para volver: el mismo en todas las páginas. */
export default function Volver({ a, children }: Props) {
  return (
    <Link to={a} className={estilos.volver}>
      <ArrowLeft size={16} aria-hidden="true" />
      {children}
    </Link>
  )
}
