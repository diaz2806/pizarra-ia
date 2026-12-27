import type { ReactNode } from 'react'

import { useTituloPagina } from '../../useTituloPagina'
import estilos from '../NoEncontrada/NoEncontrada.module.css'

/**
 * La API no responde (red caída, servidor parado). Mismo panel centrado que `NoEncontrada`,
 * con un `h1` visible, «Reintentar» como botón principal y, en `children`, la salida a otra
 * pantalla. Marca `data-sin-conexion` para que `App` no muestre el pie de datos de ejemplo.
 */
export default function SinConexion({
  alReintentar,
  children,
}: {
  alReintentar: () => void
  children?: ReactNode
}) {
  useTituloPagina('Sin conexión')
  return (
    <main className={estilos.pagina} role="alert" data-sin-conexion>
      <h1 className={estilos.titulo}>Sin conexión con la API</h1>
      <p className={estilos.texto}>
        No hay conexión con la API. Comprueba la conexión y vuelve a intentarlo.
      </p>
      <div className={estilos.salidas}>
        <button type="button" className="boton-principal" onClick={alReintentar}>
          Reintentar
        </button>
        {children}
      </div>
    </main>
  )
}
