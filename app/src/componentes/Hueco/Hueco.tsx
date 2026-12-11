import estilos from './Hueco.module.css'

/** Sitio reservado y rotulado para un componente que aún no existe. */
export default function Hueco({ texto, clase }: { texto: string; clase?: string }) {
  return <div className={clase ? `${estilos.hueco} ${clase}` : estilos.hueco}>{texto}</div>
}
