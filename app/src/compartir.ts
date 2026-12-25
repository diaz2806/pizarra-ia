/** Medidas de la imagen para compartir (vertical, como una historia). */
export const ANCHO_IMAGEN = 1080
export const ALTO_IMAGEN = 1350

/** Lo que cabe de la respuesta en la tarjeta (unas 11 líneas de 38 px; ver `.tarjetaTexto`). */
export const MAX_CARACTERES_TARJETA = 420

/**
 * Recorta el texto de la tarjeta sin partir una palabra y con «…» al final, para que no
 * se corte a mitad de frase por el borde de la imagen. Si cabe, lo deja igual.
 */
export function recortarParaTarjeta(texto: string, maximo = MAX_CARACTERES_TARJETA): string {
  const limpio = texto.trim()
  if (limpio.length <= maximo) return limpio
  const corte = limpio.slice(0, maximo - 1)
  const espacio = corte.lastIndexOf(' ')
  const entero = espacio > maximo * 0.6 ? corte.slice(0, espacio) : corte
  return `${entero.replace(/[\s.,;:]+$/, '')}…`
}

/** Nombre del fichero: `tacticfox-<pregunta en minúsculas y con guiones>.png`. */
export function nombreFichero(pregunta: string): string {
  const base = pregunta
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40)
    .replace(/-+$/, '')
  return `tacticfox-${base || 'respuesta'}.png`
}

/** Dibuja un nodo (la tarjeta, fuera de pantalla) como PNG de 1080 × 1350. */
export async function generarImagen(nodo: HTMLElement): Promise<Blob> {
  // Import dinámico: html-to-image solo pesa cuando alguien pulsa «Compartir», no en la carga inicial.
  const { toBlob } = await import('html-to-image')
  const blob = await toBlob(nodo, {
    width: ANCHO_IMAGEN,
    height: ALTO_IMAGEN,
    pixelRatio: 1,
    cacheBust: false,
  })
  if (!blob) throw new Error('No se ha podido generar la imagen.')
  return blob
}

/** Descarga el fichero con un enlace temporal. */
function descargar(fichero: File) {
  const url = URL.createObjectURL(fichero)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = fichero.name
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/**
 * Comparte la imagen con `navigator.share` si el navegador sabe compartir ficheros
 * (móvil); si no, la descarga. Devuelve cómo acabó.
 */
export async function compartirImagen(blob: Blob, nombre: string): Promise<'compartida' | 'descargada' | 'cancelada'> {
  const fichero = new File([blob], nombre, { type: 'image/png' })
  if (typeof navigator.share === 'function' && navigator.canShare?.({ files: [fichero] })) {
    try {
      await navigator.share({ files: [fichero], title: 'TacticFox' })
      return 'compartida'
    } catch (fallo) {
      // Cerrar el panel de compartir no es un fallo.
      if (fallo instanceof DOMException && fallo.name === 'AbortError') return 'cancelada'
    }
  }
  descargar(fichero)
  return 'descargada'
}
