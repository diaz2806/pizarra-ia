import '@fontsource/barlow/400.css'
import '@fontsource/barlow/500.css'
import '@fontsource/barlow/600.css'
import '@fontsource/barlow-condensed/600.css'
import '@fontsource/barlow-condensed/700.css'
import './estilos/tokens.css'
import './estilos/base.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'

import { modoDemo } from './api'
import App from './App'

const futuro = { v7_startTransition: true, v7_relativeSplatPath: true }
// GitHub Pages no sabe enrutar una SPA: en la demo la ruta va tras el `#`.
const Router = modoDemo ? HashRouter : BrowserRouter

createRoot(document.getElementById('raiz')!).render(
  <StrictMode>
    <Router future={futuro}>
      <App />
    </Router>
  </StrictMode>,
)
