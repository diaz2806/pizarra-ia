import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { Route, Routes, useLocation } from 'react-router-dom'

import { modoDemo, usaMocks } from './api'
import Cabecera from './componentes/Cabecera/Cabecera'
import FranjaDemo from './componentes/FranjaDemo/FranjaDemo'
import FuentesVista, { ProveedorFuentes } from './componentes/FuentesVista/FuentesVista'
import Hueco from './componentes/Hueco/Hueco'
import Splash from './componentes/Splash/Splash'
import Inicio from './paginas/Inicio/Inicio'
import NoEncontrada from './paginas/NoEncontrada/NoEncontrada'
import { ProveedorTorneo } from './useTorneo'
import './estilos/animaciones.css'

// Inicio es la ruta de entrada: va en el bundle inicial. El resto se carga al navegar.
const Camisetas = lazy(() => import('./paginas/Camisetas/Camisetas'))
const ComoFunciona = lazy(() => import('./paginas/ComoFunciona/ComoFunciona'))
const Comparar = lazy(() => import('./paginas/Comparar/Comparar'))
const Directo = lazy(() => import('./paginas/Directo/Directo'))
const DirectoPartido = lazy(() => import('./paginas/Directo/DirectoPartido'))
const Informe = lazy(() => import('./paginas/Informe/Informe'))
const Jugador = lazy(() => import('./paginas/Jugador/Jugador'))
const MiPartido = lazy(() => import('./paginas/MiPartido/MiPartido'))
const Partido = lazy(() => import('./paginas/Partido/Partido'))
const Rival = lazy(() => import('./paginas/Rival/Rival'))
const Seleccion = lazy(() => import('./paginas/Seleccion/Seleccion'))
const Torneo = lazy(() => import('./paginas/Torneo/Torneo'))

type ConTransicion = Document & { startViewTransition?: (alTerminar: () => void) => unknown }

/**
 * La ubicación que se pinta. Con View Transitions (y sin prefers-reduced-motion) el cambio de
 * página se hace dentro de `startViewTransition`, que funde la página vieja con la nueva;
 * sin la API, o con movimiento reducido, cambia al instante.
 */
function useUbicacionConFundido() {
  const ubicacion = useLocation()
  const [mostrada, setMostrada] = useState(ubicacion)
  useEffect(() => {
    if (ubicacion === mostrada) return
    const doc = document as ConTransicion
    const quieto = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (!doc.startViewTransition || quieto || ubicacion.pathname === mostrada.pathname) {
      setMostrada(ubicacion)
      return
    }
    doc.startViewTransition(() => flushSync(() => setMostrada(ubicacion)))
  }, [ubicacion, mostrada])
  return mostrada
}

/**
 * T2501 · Al cambiar de página, el foco pasa al `h1` de la nueva (para quien usa lector de
 * pantalla). Las páginas pintan un `h1` de «cargando» y luego otro con datos, y el foco se
 * pierde al desmontar el primero: se vigila el DOM y se recoloca mientras el foco siga en
 * `body`. Se deja de vigilar si la persona toca el teclado o el ratón, o a los 6 s.
 * No se hace en la carga inicial (la página entra con el foco de siempre).
 */
function useFocoEnTitulo(pathname: string) {
  const primera = useRef(true)
  useEffect(() => {
    if (primera.current) {
      primera.current = false
      return
    }
    const colocar = () => {
      const activo = document.activeElement
      if (activo && activo !== document.body) return
      const titulo = document.querySelector<HTMLElement>('h1')
      if (!titulo) return
      titulo.setAttribute('tabindex', '-1')
      titulo.focus({ preventScroll: true })
    }
    colocar()
    const observador = new MutationObserver(colocar)
    observador.observe(document.body, { childList: true, subtree: true })
    const parar = () => observador.disconnect()
    const plazo = window.setTimeout(parar, 6000)
    window.addEventListener('pointerdown', parar, { once: true })
    window.addEventListener('keydown', parar, { once: true })
    return () => {
      parar()
      window.clearTimeout(plazo)
      window.removeEventListener('pointerdown', parar)
      window.removeEventListener('keydown', parar)
    }
  }, [pathname])
}

export default function App() {
  const ubicacion = useUbicacionConFundido()
  const { pathname } = ubicacion
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  useFocoEnTitulo(pathname)

  return (
    <ProveedorTorneo>
    <div className="app">
      <Splash />
      {modoDemo && <FranjaDemo />}
      <Cabecera />
      <ProveedorFuentes>
        {/* Mientras llega el trozo de la página: un esqueleto dentro de un `main`, que por
            `main:has(> [data-forma])` (base.css) ocupa la pantalla y así el pie no salta. */}
        <Suspense
          fallback={
            <main>
              <Hueco forma="filas" texto="Cargando…" />
            </main>
          }
        >
        <Routes location={ubicacion}>
          <Route path="/" element={<Inicio />} />
          <Route path="/partido/:id" element={<Partido />} />
          <Route path="/partido/:id/informe" element={<Informe />} />
          <Route path="/partido/:id/jugador/:jid" element={<Jugador />} />
          <Route path="/partido/:id/comparar/:a/:b" element={<Comparar />} />
          <Route path="/seleccion/:nombre" element={<Seleccion vista="informe" />} />
          <Route path="/seleccion/:nombre/rival" element={<Seleccion vista="rival" />} />
          <Route path="/torneo" element={<Torneo />} />
          <Route path="/rival" element={<Rival />} />
          <Route path="/mi-partido" element={<MiPartido />} />
          <Route path="/directo" element={<Directo />} />
          <Route path="/directo/:id" element={<DirectoPartido />} />
          <Route path="/camisetas" element={<Camisetas />} />
          <Route path="/como-funciona" element={<ComoFunciona />} />
          <Route path="*" element={<NoEncontrada />} />
        </Routes>
        </Suspense>
        <FuentesVista />
      </ProveedorFuentes>
      <footer className="pie">
        Datos de StatsBomb Open Data.
        {usaMocks && (
          <span className="pie-ejemplo"> Estás viendo datos de ejemplo, sin conexión con la API.</span>
        )}
      </footer>
    </div>
    </ProveedorTorneo>
  )
}
