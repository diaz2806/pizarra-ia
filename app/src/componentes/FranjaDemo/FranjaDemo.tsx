import estilos from './FranjaDemo.module.css'

/** Aviso discreto de la demo estática: los datos están precalculados, no hay servidor. */
export default function FranjaDemo() {
  return (
    <p className={`${estilos.franja} no-imprimir`} role="note">
      Demo con datos precalculados de la Euro 2024 y la Copa América 2024
    </p>
  )
}
