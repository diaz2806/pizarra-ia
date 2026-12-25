import { lazy, Suspense, useEffect, useState } from 'react'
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
import './estilos/animaciones.css'

// Inicio es la ruta de entrada: va en el bundle inicial. El resto se carga al navegar.
const Camisetas = lazy(() => import('./paginas/Camisetas/Camisetas'))
const ComoFunciona = lazy(() => import('./paginas/ComoFunciona/ComoFunciona'))
const Comparar = lazy(() => import('./paginas/Comparar/Comparar'))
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

export default function App() {
  const ubicacion = useUbicacionConFundido()
  const { pathname } = ubicacion
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="app">
      <Splash />
      {modoDemo && <FranjaDemo />}
      <Cabecera />
      <ProveedorFuentes>
        {/* TODO(T904): sustituir este «Cargando» por un esqueleto con la forma de la página. */}
        <Suspense fallback={<Hueco texto="Cargando…" />}>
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
          <Route path="/camisetas" element={<Camisetas />} />
          <Route path="/como-funciona" element={<ComoFunciona />} />
          <Route path="*" element={<NoEncontrada />} />
        </Routes>
        </Suspense>
        <FuentesVista />
      </ProveedorFuentes>
      <footer className="pie">
        Datos de StatsBomb Open Data.
        {usaMocks && ' Estás viendo datos de ejemplo, sin conexión con la API.'}
      </footer>
    </div>
  )
}
