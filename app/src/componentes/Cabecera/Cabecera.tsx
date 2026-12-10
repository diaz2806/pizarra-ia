import { ArrowLeftRight } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

import estilos from './Cabecera.module.css'

export default function Cabecera() {
  const enPartido = useLocation().pathname.startsWith('/partido/')

  return (
    <header className={estilos.cabecera}>
      <Link to="/" className={estilos.marca}>
        <svg viewBox="0 0 26 26" aria-hidden="true">
          <rect x="1" y="4" width="24" height="18" rx="2" fill="var(--cesped)" />
          <path
            d="M13 4v18M1 9h4v8H1M25 9h-4v8h4"
            fill="none"
            stroke="var(--cal)"
            strokeWidth="1.2"
          />
          <circle cx="13" cy="13" r="3.2" fill="none" stroke="var(--cal)" strokeWidth="1.2" />
        </svg>
        Pizarra IA
      </Link>
      <nav className={estilos.selector} aria-label="Partido">
        <span>Euro 2024</span>
        {enPartido && (
          <Link to="/" className={estilos.cambiar}>
            <ArrowLeftRight size={16} aria-hidden="true" />
            Cambiar partido
          </Link>
        )}
      </nav>
    </header>
  )
}
