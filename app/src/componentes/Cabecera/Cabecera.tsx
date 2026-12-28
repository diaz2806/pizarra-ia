import { ArrowLeftRight, CircleHelp, Radio, Upload } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { api, modoDemo, usaMocks } from '../../api'
import { enJuego } from '../../paginas/Directo/estado'
import { useRefresco } from '../../useRefresco'
import { useTorneo } from '../../useTorneo'
import estilos from './Cabecera.module.css'

/**
 * ¿Hay un partido jugándose ahora (ADR 0015)? Se mira al entrar, al cambiar de página y cada
 * minuto con la pestaña a la vista; si la API no responde, el punto simplemente no sale. La demo
 * estática no tiene directos, y con los datos de ejemplo no cambia nada: no se vuelve a mirar.
 */
function useHayPartidoEnJuego(pathname: string): boolean {
  const [hay, setHay] = useState(false)
  const [vuelta, setVuelta] = useState(0)
  const otraVuelta = useCallback(() => setVuelta((n) => n + 1), [])
  useRefresco(otraVuelta, !modoDemo && !usaMocks)
  useEffect(() => {
    if (modoDemo) return
    let vigente = true
    api.directo().then(
      ({ datos }) => vigente && setHay(datos.some((partido) => enJuego(partido.estado))),
      () => vigente && setHay(false),
    )
    return () => {
      vigente = false
    }
  }, [pathname, vuelta])
  return hay
}

export default function Cabecera() {
  const { pathname } = useLocation()
  const enPartido = pathname.startsWith('/partido/')
  // Los directos no son de ningún torneo: ahí la cabecera no dice «Euro 2024».
  const enDirecto = pathname === '/directo' || pathname.startsWith('/directo/')
  const { torneo, enlace } = useTorneo()
  const hayDirecto = useHayPartidoEnJuego(pathname)

  return (
    <header className={`${estilos.cabecera} no-imprimir`}>
      <Link to={enlace('/')} className={estilos.marca}>
        <img src={`${import.meta.env.BASE_URL}tacticfox-logo-128.png`} alt="" width="32" height="32" className={estilos.logo} />
        <span>
          Tactic<span className={estilos.fox}>Fox</span>
        </span>
      </Link>
      <nav className={estilos.selector} aria-label="Partido">
        {!enDirecto && <span className={estilos.torneo}>{torneo.nombre}</span>}
        <Link to="/directo" className={estilos.cambiar}>
          <Radio size={16} aria-hidden="true" />
          <span className={estilos.texto}>En directo</span>
          {hayDirecto && (
            <>
              <i className={estilos.enJuego} aria-hidden="true" />
              <span className="solo-lectores">: hay un partido en juego</span>
            </>
          )}
        </Link>
        <Link to="/mi-partido" className={estilos.cambiar}>
          <Upload size={16} aria-hidden="true" />
          <span className={estilos.texto}>Mi partido</span>
        </Link>
        <Link to="/como-funciona" className={estilos.cambiar}>
          <CircleHelp size={16} aria-hidden="true" />
          <span className={estilos.texto}>Cómo funciona</span>
        </Link>
        {enPartido && (
          <Link to={enlace('/')} className={estilos.cambiar}>
            <ArrowLeftRight size={16} aria-hidden="true" />
            <span className={estilos.texto}>Cambiar partido</span>
          </Link>
        )}
      </nav>
    </header>
  )
}
