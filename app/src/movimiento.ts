/**
 * ¿Se puede mover algo en pantalla? No con `prefers-reduced-motion: reduce` ni en las capturas
 * automáticas (`navigator.webdriver`, como el Splash): así salen iguales que sin animaciones.
 */
export function hayMovimiento(): boolean {
  if (typeof window === 'undefined') return false
  if (typeof navigator !== 'undefined' && navigator.webdriver) return false
  if (typeof window.matchMedia !== 'function') return true
  return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
