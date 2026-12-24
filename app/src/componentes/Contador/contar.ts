/** Duración de la cuenta de los números de las tarjetas, en ms. */
export const DURACION_CUENTA = 600

/** Un número con coma decimal opcional: «12», «0,45». */
const NUMERO = /\d+(?:,\d+)?/g

/**
 * El texto de una cifra a mitad de cuenta: cada número va de 0 a su valor, con los mismos
 * decimales que tiene en los datos. Con `progreso >= 1` devuelve el texto tal cual, sin pasar
 * por ningún cálculo: el valor final es exactamente el de los datos.
 */
export function textoContando(texto: string, progreso: number): string {
  if (progreso >= 1) return texto
  const p = Math.max(0, progreso)
  return texto.replace(NUMERO, (numero) => {
    const [, decimales = ''] = numero.split(',')
    const valor = Number(numero.replace(',', '.')) * p
    return valor.toFixed(decimales.length).replace('.', ',')
  })
}
