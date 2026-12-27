import Hueco from '../../componentes/Hueco/Hueco'
import estilos from './Directo.module.css'

/** Dónde se explica cómo lanzar un directo (sección «Modo directo» del README). */
export const ENLACE_README_DIRECTO = 'https://github.com/diaz2806/pizarra-ia#modo-directo'

/** Cómo lanzar un directo: lo que se enseña cuando no hay ninguno en curso ni grabado. */
export function SinDirectos() {
  return (
    <Hueco
      estado="vacio"
      texto="Aún no hay ningún partido en directo"
      detalle="Lánzalo desde la terminal con «python scripts/directo.py --fixture <id>» (hace falta API_FOOTBALL_KEY en .env). Mientras se graba, aparece aquí."
    >
      <a href={ENLACE_README_DIRECTO} className={estilos.enlaceHueco}>
        Cómo se lanza, en el README
      </a>
    </Hueco>
  )
}

/** Lo que dice la página cuando no hay servidor (demo estática): el directo solo va en local. */
export function SoloEnLocal() {
  return (
    <Hueco
      estado="vacio"
      texto="El directo solo funciona en local"
      detalle="La demo no tiene servidor ni datos de API-Football: hace falta el proyecto en tu ordenador y un partido en juego."
    >
      <a href={ENLACE_README_DIRECTO} className={estilos.enlaceHueco}>
        Cómo se lanza, en el README
      </a>
    </Hueco>
  )
}
