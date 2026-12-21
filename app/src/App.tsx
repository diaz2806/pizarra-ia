import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { modoDemo, usaMocks } from './api'
import Cabecera from './componentes/Cabecera/Cabecera'
import FranjaDemo from './componentes/FranjaDemo/FranjaDemo'
import FuentesVista, { ProveedorFuentes } from './componentes/FuentesVista/FuentesVista'
import Splash from './componentes/Splash/Splash'
import Camisetas from './paginas/Camisetas/Camisetas'
import Inicio from './paginas/Inicio/Inicio'
import Informe from './paginas/Informe/Informe'
import Jugador from './paginas/Jugador/Jugador'
import Partido from './paginas/Partido/Partido'
import Rival from './paginas/Rival/Rival'
import Seleccion from './paginas/Seleccion/Seleccion'

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="app">
      <Splash />
      {modoDemo && <FranjaDemo />}
      <Cabecera />
      <ProveedorFuentes>
        <Routes>
          <Route path="/" element={<Inicio />} />
          <Route path="/partido/:id" element={<Partido />} />
          <Route path="/partido/:id/informe" element={<Informe />} />
          <Route path="/partido/:id/jugador/:jid" element={<Jugador />} />
          <Route path="/seleccion/:nombre" element={<Seleccion vista="informe" />} />
          <Route path="/seleccion/:nombre/rival" element={<Seleccion vista="rival" />} />
          <Route path="/rival" element={<Rival />} />
          <Route path="/camisetas" element={<Camisetas />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <FuentesVista />
      </ProveedorFuentes>
      <footer className="pie">
        Datos de StatsBomb Open Data.
        {usaMocks && ' Estás viendo datos de ejemplo, sin conexión con la API.'}
      </footer>
    </div>
  )
}
