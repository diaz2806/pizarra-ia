import { Link } from 'react-router-dom'

import { useTituloPagina } from '../../useTituloPagina'
import { useTorneo } from '../../useTorneo'
import estilos from './NoEncontrada.module.css'

/**
 * Ruta desconocida, o un partido o jugador con un id que no existe (la API responde 404).
 * Dice qué pasó y ofrece dos salidas: Inicio y Torneo.
 */
export default function NoEncontrada({ detalle }: { detalle?: string }) {
  useTituloPagina('No encontrada')
  const { enlace } = useTorneo()
  return (
    <main className={estilos.pagina} data-no-encontrada>
      <h1 className={estilos.titulo}>No encontramos esta jugada</h1>
      <p className={estilos.texto}>
        {detalle ?? 'La dirección no existe o el partido ya no está en los datos.'} Vuelve al
        inicio o mira cómo va el torneo.
      </p>
      <nav className={estilos.salidas} aria-label="Adónde ir">
        <Link to={enlace('/')} className={estilos.enlace}>
          Inicio
        </Link>
        <Link to={enlace('/torneo')} className={estilos.enlace}>
          Torneo
        </Link>
      </nav>
    </main>
  )
}
