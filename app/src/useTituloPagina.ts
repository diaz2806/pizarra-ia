import { useEffect } from 'react'

export const TITULO_BASE = 'TacticFox'

/**
 * Pone `document.title` como «{titulo} · TacticFox» mientras la página está montada (T2501).
 * Sin título, queda el de la app. Una página con datos llama primero con el título genérico
 * («Partido») y de nuevo con el completo cuando llegan. El modo televisión no lo toca.
 */
export function useTituloPagina(titulo?: string) {
  useEffect(() => {
    if (titulo) document.title = `${titulo} · ${TITULO_BASE}`
  }, [titulo])
}
