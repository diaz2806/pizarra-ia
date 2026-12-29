import { useId, useRef, useState, type DragEvent } from 'react'

import { MAX_BYTES } from './comprobar'
import estilos from './MiPartido.module.css'

interface Props {
  etiqueta: string
  /** Qué fichero es, p. ej. `events/<id>.json`. */
  ayuda: string
  archivo: File | null
  /** Aviso rápido de `comprobar.ts`; `null` si el fichero parece bien. */
  aviso: string | null
  deshabilitada: boolean
  alElegir: (archivo: File) => void
}

/** Zona para soltar un fichero, con botón de elegir (también con teclado). */
export default function ZonaFichero({ etiqueta, ayuda, archivo, aviso, deshabilitada, alElegir }: Props) {
  const entrada = useRef<HTMLInputElement>(null)
  const [encima, setEncima] = useState(false)
  const id = useId()

  const soltar = (evento: DragEvent<HTMLDivElement>) => {
    evento.preventDefault()
    setEncima(false)
    const soltado = evento.dataTransfer.files[0]
    if (soltado && !deshabilitada) alElegir(soltado)
  }

  return (
    <div
      className={`${estilos.zona} ${encima ? estilos.encima : ''} ${archivo ? estilos.conFichero : ''}`}
      data-zona={etiqueta}
      onDragOver={(e) => {
        e.preventDefault()
        if (!deshabilitada) setEncima(true)
      }}
      onDragLeave={() => setEncima(false)}
      onDrop={soltar}
    >
      <h3 id={id} className={estilos.zonaTitulo}>
        {etiqueta}
      </h3>
      <p className={estilos.zonaAyuda}>
        <span className="solo-lectores">{ayuda}: </span>Arrástralo aquí o
      </p>
      <input
        ref={entrada}
        type="file"
        accept=".json,application/json"
        hidden
        aria-labelledby={id}
        data-entrada={etiqueta}
        onChange={(e) => {
          const elegido = e.target.files?.[0]
          if (elegido) alElegir(elegido)
          e.target.value = ''
        }}
      />
      <button
        type="button"
        className={estilos.boton}
        disabled={deshabilitada}
        onClick={() => entrada.current?.click()}
        aria-describedby={id}
      >
        {archivo ? 'Elegir otro fichero' : 'Elegir fichero'}
      </button>
      {archivo && (
        <p className={estilos.nombreFichero}>
          <strong>{archivo.name}</strong> · {tamano(archivo.size)}
        </p>
      )}
      {archivo && aviso && (
        <p className={estilos.avisoFichero} role="status">
          {aviso} Puedes subirlo igualmente: el servidor tiene la última palabra.
        </p>
      )}
    </div>
  )
}

function tamano(bytes: number): string {
  if (bytes > MAX_BYTES) return `${(bytes / (1024 * 1024)).toFixed(0)} MB`
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`
}
