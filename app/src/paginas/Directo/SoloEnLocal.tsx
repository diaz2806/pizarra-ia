import Hueco from '../../componentes/Hueco/Hueco'
import estilos from './Directo.module.css'

/** Dónde se explica cómo lanzar un directo (sección «Modo directo» del README). */
export const ENLACE_README_DIRECTO = 'https://github.com/diaz2806/pizarra-ia#modo-directo'

/** Sin ningún partido en curso ni grabado. Cómo se lanza un directo está en el README. */
export function SinDirectos() {
  return <Hueco estado="vacio" texto="Ahora no hay ningún partido en directo" />
}

/** Lo que dice la página cuando no hay servidor (demo estática): el directo solo va en local. */
export function SoloEnLocal() {
  return (
    <Hueco
      estado="vacio"
      texto="El directo solo funciona con la app en local"
    >
      <a href={ENLACE_README_DIRECTO} className={estilos.enlaceHueco}>
        Cómo se usa
      </a>
    </Hueco>
  )
}
