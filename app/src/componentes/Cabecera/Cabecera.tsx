import { ArrowLeftRight, CircleHelp, Upload } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

import estilos from './Cabecera.module.css'

export default function Cabecera() {
  const enPartido = useLocation().pathname.startsWith('/partido/')

  return (
    <header className={`${estilos.cabecera} no-imprimir`}>
      <Link to="/" className={estilos.marca}>
        <img src={`${import.meta.env.BASE_URL}tacticfox-logo-128.png`} alt="" width="32" height="32" className={estilos.logo} />
        <span>
          Tactic<span className={estilos.fox}>Fox</span>
        </span>
      </Link>
      <nav className={estilos.selector} aria-label="Partido">
        <span className={estilos.torneo}>Euro 2024</span>
        <Link to="/mi-partido" className={estilos.cambiar}>
          <Upload size={16} aria-hidden="true" />
          <span className={estilos.texto}>Mi partido</span>
        </Link>
        <Link to="/como-funciona" className={estilos.cambiar}>
          <CircleHelp size={16} aria-hidden="true" />
          <span className={estilos.texto}>Cómo funciona</span>
        </Link>
        {enPartido && (
          <Link to="/" className={estilos.cambiar}>
            <ArrowLeftRight size={16} aria-hidden="true" />
            <span className={estilos.texto}>Cambiar partido</span>
          </Link>
        )}
      </nav>
    </header>
  )
}
