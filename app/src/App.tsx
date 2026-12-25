import { lazy, Suspense, useEffect } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'

import { modoDemo, usaMocks } from './api'
import Cabecera from './componentes/Cabecera/Cabecera'
import FranjaDemo from './componentes/FranjaDemo/FranjaDemo'
import FuentesVista, { ProveedorFuentes } from './componentes/FuentesVista/FuentesVista'
import Hueco from './componentes/Hueco/Hueco'
import Splash from './componentes/Splash/Splash'
import Inicio from './paginas/Inicio/Inicio'
import NoEncontrada from './paginas/NoEncontrada/NoEncontrada'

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
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="app">
      <Splash />
      {modoDemo && <FranjaDemo />}
      <Cabecera />
      <ProveedorFuentes>
        {/* TODO(T904): sustituir este «Cargando» por un esqueleto con la forma de la página. */}
        <Suspense fallback={<Hueco texto="Cargando…" />}>
        <Routes>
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
