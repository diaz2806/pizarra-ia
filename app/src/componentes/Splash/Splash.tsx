import { useEffect, useState } from 'react'

import estilos from './Splash.module.css'

const CLAVE = 'tacticfox-splash-visto'
const DURACION = 1900 // ms en pantalla antes de desvanecerse
const SALIDA = 450 // ms del desvanecimiento

/** ¿Hay que enseñar el splash? Una vez por sesión, y nunca en las capturas automáticas. */
function tocaSplash(): boolean {
  if (typeof navigator !== 'undefined' && navigator.webdriver) return false
  try {
    return sessionStorage.getItem(CLAVE) !== '1'
  } catch {
    return true
  }
}

/** Pantalla de bienvenida con el logo de TacticFox en grande; se quita sola. */
export default function Splash() {
  const [visible, setVisible] = useState(tocaSplash)
  const [saliendo, setSaliendo] = useState(false)

  useEffect(() => {
    if (!visible) return
    try {
      sessionStorage.setItem(CLAVE, '1')
    } catch {
      /* sin sessionStorage: se enseñará en cada carga, no pasa nada */
    }
    const reducido = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const espera = reducido ? 900 : DURACION
    const t1 = window.setTimeout(() => setSaliendo(true), espera)
    const t2 = window.setTimeout(() => setVisible(false), espera + (reducido ? 0 : SALIDA))
    return () => {
      window.clearTimeout(t1)
      window.clearTimeout(t2)
    }
  }, [visible])

  if (!visible) return null

  return (
    <div
      className={`${estilos.splash} ${saliendo ? estilos.saliendo : ''} no-imprimir`}
      role="status"
      aria-label="Cargando TacticFox"
      onClick={() => setSaliendo(true)}
    >
      <img className={estilos.logo} src={`${import.meta.env.BASE_URL}tacticfox-logo.png`} alt="" width="768" height="768" />
      <p className={estilos.nombre}>
        Tactic<span>Fox</span>
      </p>
      <p className={estilos.lema}>El partido, explicado con datos</p>
    </div>
  )
}
