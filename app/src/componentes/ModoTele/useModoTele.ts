import { useCallback, useEffect, useState } from 'react'

import { teclaDeModoTele } from './logica'

/**
 * El modo televisión (T1003). Pide pantalla completa a la página entera; si el navegador no tiene
 * la Fullscreen API (o la rechaza) el modo se activa igual y `ModoTele` ocupa todo el viewport.
 * La tecla F lo alterna y Esc sale (en pantalla completa real lo gestiona el navegador y avisa
 * con `fullscreenchange`).
 */
export function useModoTele() {
  const [activo, setActivo] = useState(false)

  const entrar = useCallback(() => {
    setActivo(true)
    try {
      void document.documentElement.requestFullscreen?.().catch(() => {})
    } catch {
      // Sin Fullscreen API: queda el respaldo del viewport.
    }
  }, [])

  const salir = useCallback(() => {
    setActivo(false)
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => {})
  }, [])

  const alternar = useCallback(() => (activo ? salir() : entrar()), [activo, entrar, salir])

  useEffect(() => {
    function alCambiar() {
      // Esc (o el navegador) saca de la pantalla completa: el modo se acaba con ella.
      if (!document.fullscreenElement) setActivo(false)
    }
    document.addEventListener('fullscreenchange', alCambiar)
    return () => document.removeEventListener('fullscreenchange', alCambiar)
  }, [])

  useEffect(() => {
    function tecla(evento: KeyboardEvent) {
      const accion = teclaDeModoTele(evento, activo)
      if (!accion) return
      evento.preventDefault()
      if (accion === 'salir') salir()
      else alternar()
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [activo, alternar, salir])

  // Si la página se desmonta con el modo puesto, no se queda a pantalla completa.
  useEffect(
    () => () => {
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => {})
    },
    [],
  )

  return { activo, entrar, salir, alternar }
}
