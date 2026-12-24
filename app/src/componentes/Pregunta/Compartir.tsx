import { Share2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import type { Partido, Respuesta } from '../../api'
import { ALTO_IMAGEN, ANCHO_IMAGEN, compartirImagen, generarImagen, nombreImagen, sePuedeCompartir } from '../../compartir'
import Bandera from '../Bandera/Bandera'
import estilos from './Compartir.module.css'

/** Tablas de Gold de las que salen las cifras, sin repetir. */
export function tablasDeFuentes(respuesta: Pick<Respuesta, 'fuentes'>): string[] {
  return [...new Set(respuesta.fuentes.map((fuente) => fuente.tabla))]
}

/** La imagen de 1080 × 1350: pregunta, respuesta, partido, sello del Crítico, fuente y marca. */
function Tarjeta({ pregunta, respuesta, partido }: { pregunta: string; respuesta: Respuesta; partido?: Partido }) {
  const tablas = tablasDeFuentes(respuesta)
  return (
    <div className={estilos.tarjeta} style={{ width: ANCHO_IMAGEN, height: ALTO_IMAGEN }}>
      <p className={estilos.marca}>TacticFox</p>
      {partido ? (
        <p className={estilos.partido}>
          <Bandera seleccion={partido.local} /> {partido.local} {partido.goles_local}-{partido.goles_visitante}{' '}
          {partido.visitante} <Bandera seleccion={partido.visitante} />
        </p>
      ) : (
        <p className={estilos.partido}>Euro 2024</p>
      )}
      <h3 className={estilos.pregunta}>{pregunta}</h3>
      <p className={estilos.respuesta}>{respuesta.texto}</p>
      <p className={estilos.sello}>Revisado por el Crítico: verificado</p>
      <p className={estilos.fuente}>
        Fuente de las cifras: {tablas.join(', ')} · Datos de StatsBomb
      </p>
    </div>
  )
}

/** Botón «Compartir» de una respuesta verificada. Las no verificadas no lo llevan. */
export default function Compartir({
  pregunta,
  respuesta,
  partido,
}: {
  pregunta: string
  respuesta: Respuesta
  partido?: Partido
}) {
  const [generando, setGenerando] = useState(false)
  const [aviso, setAviso] = useState('')
  const nodo = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!generando) return
    let vigente = true
    void (async () => {
      try {
        // Espera a que las fuentes estén cargadas para que la imagen salga con la tipografía de la app.
        await document.fonts.ready
        // Se captura la tarjeta, no su contenedor: el contenedor está fuera de la pantalla (left negativo).
        const blob = await generarImagen(nodo.current!.firstElementChild as HTMLElement)
        const nombre = nombreImagen(partido ? `${partido.local} ${partido.visitante}` : 'euro 2024')
        const final = await compartirImagen(blob, nombre, pregunta)
        if (vigente) setAviso(final === 'descargado' ? 'Imagen descargada.' : final === 'compartido' ? 'Imagen compartida.' : '')
      } catch {
        if (vigente) setAviso('No se ha podido generar la imagen. Vuelve a intentarlo.')
      } finally {
        if (vigente) setGenerando(false)
      }
    })()
    return () => {
      vigente = false
    }
  }, [generando, partido, pregunta])

  if (!sePuedeCompartir(respuesta)) return null
  return (
    <div className={estilos.compartir}>
      <button type="button" className={estilos.boton} aria-disabled={generando} onClick={() => !generando && setGenerando(true)}>
        <Share2 size={16} aria-hidden="true" />
        {generando ? 'Generando…' : 'Compartir'}
      </button>
      <span role="status" className="sub">
        {aviso}
      </span>
      {generando && (
        <div className={estilos.fuera} aria-hidden="true" ref={nodo}>
          <Tarjeta pregunta={pregunta} respuesta={respuesta} partido={partido} />
        </div>
      )}
    </div>
  )
}
