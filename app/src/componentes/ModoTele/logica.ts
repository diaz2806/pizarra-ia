// Lógica del modo televisión (T1003) sin React ni DOM, para probarla con `node --test`.

/** Los controles se esconden tras tanto tiempo sin mover el ratón. */
export const OCULTAR_CONTROLES_MS = 3000
/** El rótulo de la última alerta se queda tanto tiempo. */
export const ROTULO_MS = 6000

/** Lo mínimo de un evento de teclado que mira `teclaDeModoTele`. */
export interface TeclaLeve {
  key: string
  altKey?: boolean
  ctrlKey?: boolean
  metaKey?: boolean
  target?: EventTarget | null
}

/**
 * Qué hace una tecla en el modo televisión: `F` alterna, `Escape` sale (solo si está activo).
 * Ignora teclas con modificador y lo que se teclea en un campo de texto, como `Controles`.
 */
export function teclaDeModoTele(evento: TeclaLeve, activo: boolean): 'alternar' | 'salir' | null {
  if (evento.altKey || evento.ctrlKey || evento.metaKey) return null
  if (evento.key === 'Escape') return activo ? 'salir' : null
  if (evento.key !== 'f' && evento.key !== 'F') return null
  const foco = evento.target as { closest?: (selector: string) => unknown } | null | undefined
  if (foco?.closest?.('input, textarea, select, [contenteditable]')) return null
  return 'alternar'
}

/** Un temporizador que se reinicia: `reiniciar` cuenta `ms` desde cero y, si nadie lo toca, avisa. */
export function temporizador(ms: number, alVencer: () => void) {
  let id: ReturnType<typeof setTimeout> | undefined
  const cancelar = () => {
    if (id !== undefined) clearTimeout(id)
    id = undefined
  }
  return {
    reiniciar() {
      cancelar()
      id = setTimeout(() => {
        id = undefined
        alVencer()
      }, ms)
    },
    cancelar,
  }
}
