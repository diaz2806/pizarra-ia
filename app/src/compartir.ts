import type { Respuesta } from './api'

/** Tamaño de la imagen que se comparte (vertical, para redes y mensajería). */
export const ANCHO_IMAGEN = 1080
export const ALTO_IMAGEN = 1350

/** Solo se comparte lo que el Crítico ha dado por bueno. */
export function sePuedeCompartir(respuesta: Pick<Respuesta, 'verificada'>): boolean {
  return respuesta.verificada === true
}

/** Nombre del PNG: `tacticfox-<ámbito>.png`, sin espacios ni signos. */
export function nombreImagen(ambito: string): string {
  const limpio = ambito
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
  return `tacticfox-${limpio || 'respuesta'}.png`
}

/** Genera el PNG de un nodo a 1080 × 1350. `html-to-image` se carga solo al compartir. */
export async function generarImagen(nodo: HTMLElement): Promise<Blob> {
  const { toBlob } = await import('html-to-image')
  const blob = await toBlob(nodo, { width: ANCHO_IMAGEN, height: ALTO_IMAGEN, pixelRatio: 1, cacheBust: true })
  if (!blob) throw new Error('No se ha podido generar la imagen')
  return blob
}

/**
 * Comparte la imagen con `navigator.share` si el navegador admite ficheros; si no, la
 * descarga. Devuelve cómo acabó (`cancelado` si la persona cierra el diálogo de compartir).
 */
export async function compartirImagen(
  blob: Blob,
  nombre: string,
  texto: string,
): Promise<'compartido' | 'descargado' | 'cancelado'> {
  const fichero = new File([blob], nombre, { type: 'image/png' })
  if (typeof navigator.canShare === 'function' && navigator.canShare({ files: [fichero] })) {
    try {
      await navigator.share({ files: [fichero], title: 'TacticFox', text: texto })
      return 'compartido'
    } catch (fallo) {
      if (fallo instanceof DOMException && fallo.name === 'AbortError') return 'cancelado'
      // Cualquier otro fallo del diálogo: se cae a la descarga.
    }
  }
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  enlace.click()
  URL.revokeObjectURL(url)
  return 'descargado'
}
