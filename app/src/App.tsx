import { lazy, Suspense, useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { modoDemo, usaMocks } from './api'
import Cabecera from './componentes/Cabecera/Cabecera'
import FranjaDemo from './componentes/FranjaDemo/FranjaDemo'
import FuentesVista, { ProveedorFuentes } from './componentes/FuentesVista/FuentesVista'
import Hueco from './componentes/Hueco/Hueco'
import Splash from './componentes/Splash/Splash'
import { hayMovimiento } from './movimiento'
import Inicio from './paginas/Inicio/Inicio'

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

export default function App() {
  const location = useLocation()
  const { pathname } = location
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  // Fundido entre páginas (T2003): las rutas se pintan con la ubicación «mostrada», que cambia
  // dentro de la transición. Sin View Transitions o sin movimiento, cambia al instante.
  const [mostrada, setMostrada] = useState(location)
  useEffect(() => {
    if (mostrada.key === location.key) return
    const cambiar = () => setMostrada(location)
    const doc = document as Document & { startViewTransition?: (alCambiar: () => void) => unknown }
    if (hayMovimiento() && typeof doc.startViewTransition === 'function') {
      doc.startViewTransition(() => flushSync(cambiar))
    } else {
      cambiar()
    }
  }, [location, mostrada.key])

  return (
    <div className="app">
      <Splash />
      {modoDemo && <FranjaDemo />}
      <Cabecera />
      <ProveedorFuentes>
        {/* TODO(T904): sustituir este «Cargando» por un esqueleto con la forma de la página. */}
        <Suspense fallback={<Hueco texto="Cargando…" />}>
        <Routes location={mostrada}>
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
          <Route path="*" element={<Navigate to="/" replace />} />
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
