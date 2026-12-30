import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { api, type FisicoJugador, type Partido } from "../../api";
import { nombreCorto } from "../../estilos/nombres";
import { coloresPartido, nombreSeleccion } from "../../estilos/selecciones";
import { useConsulta } from "../../useConsulta";
import CamisetaJugador from "../Camiseta/CamisetaJugador";
import ChipFuente from "../ChipFuente/ChipFuente";
import filas from "../Jugadores/Jugadores.module.css";
import estilos from "./Fisico.module.css";

type Orden = "distancia" | "punta" | "sprints";

const ORDENES: [Orden, string][] = [
  ["distancia", "Kilómetros"],
  ["punta", "Velocidad"],
  ["sprints", "Sprints"],
];

const cifra = (n: number, decimales: number) =>
  n.toLocaleString("es-ES", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
  });

const formato: Record<Orden, (f: FisicoJugador) => string> = {
  distancia: (f) => `${cifra(f.distancia, 1)} km`,
  punta: (f) => `${cifra(f.punta, 1)} km/h`,
  sprints: (f) => cifra(f.sprints, 0),
};

/**
 * Lo que corrió cada jugador en un partido con seguimiento (ADR 0020): el que más corrió,
 * el más rápido y el que más esprintó, y la lista de cada selección ordenada por lo que se
 * elija. Sin seguimiento no se pinta nada.
 */
export default function Fisico({
  partido,
  className,
  ...panel
}: {
  partido: Partido;
  className: string;
  id: string;
  role: "tabpanel";
  "aria-labelledby": string;
}) {
  const { id, local, visitante } = partido;
  const consulta = useConsulta(() => api.fisico(id), id);
  const [orden, setOrden] = useState<Orden>("distancia");
  const datos = consulta.datos;
  if (!datos || datos.datos.length === 0) return null;

  const colores = coloresPartido(local, visitante);
  const seleccionDe = (f: FisicoJugador) =>
    f.lado === "local" ? local : visitante;
  const colorDe = (f: FisicoJugador) => colores[f.lado === "local" ? 0 : 1]!;
  // El nombre de PFF es ya el que se usa («Lionel Messi»): va como apodo.
  const nombre = (f: FisicoJugador) =>
    f.nombre
      ? nombreCorto({ jugador: f.nombre, apodo: f.nombre })
      : `Dorsal ${f.dorsal}`;
  // Los porteros, fuera de los destacados: no corren como los demás.
  const deCampo = datos.datos.filter((f) => !f.portero);
  const mejor = (clave: Orden) =>
    [...deCampo].sort((a, b) => b[clave] - a[clave])[0];
  const destacados: [string, Orden][] = [
    ["El que más corrió", "distancia"],
    ["El más rápido", "punta"],
    ["El que más esprintó", "sprints"],
  ];

  return (
    <section
      className={className}
      {...panel}
      aria-label="Lo que corrió cada jugador"
    >
      <div className="con-fuente">
        <h2>Lo que corrieron</h2>
        <ChipFuente fuente={datos.fuente} />
      </div>
      <div className={estilos.destacados}>
        {destacados.map(([titulo, clave]) => {
          const f = mejor(clave);
          if (!f) return null;
          return (
            <div
              key={clave}
              className={estilos.destacado}
              style={{ borderColor: colorDe(f) }}
            >
              <span className={estilos.titulo}>{titulo}</span>
              <strong className={estilos.valor}>{formato[clave](f)}</strong>
              <span className={estilos.quien}>
                {nombre(f)} · {nombreSeleccion(seleccionDe(f))}
              </span>
            </div>
          );
        })}
      </div>
      <div className={estilos.ordenes} role="group" aria-label="Ordenar por">
        {ORDENES.map(([clave, texto]) => (
          <button
            key={clave}
            type="button"
            aria-pressed={orden === clave}
            onClick={() => setOrden(clave)}
          >
            {texto}
          </button>
        ))}
      </div>
      <div className={filas.selecciones}>
        {(["local", "visitante"] as const).map((lado) => {
          const suyos = datos.datos
            .filter((f) => f.lado === lado)
            .sort((a, b) => b[orden] - a[orden]);
          // Solo una proporción visual: la cifra es la del servidor.
          const maximo = Math.max(...suyos.map((f) => f[orden]), 0);
          const seleccion = lado === "local" ? local : visitante;
          return (
            <section
              key={lado}
              aria-label={`${nombreSeleccion(seleccion)}: lo que corrió cada jugador`}
            >
              <h3 className={filas.seleccion}>{nombreSeleccion(seleccion)}</h3>
              <ol className={filas.filas}>
                {suyos.map((f) => (
                  <li key={f.dorsal}>
                    <Fila partidoId={id} jugadorId={f.jugador_id}>
                      <span className="solo-lectores">{`${nombre(f)}: ${formato[orden](f)}${f.jugador_id ? ". Ver su página" : ""}`}</span>
                      <CamisetaJugador dorsal={f.dorsal} color={colorDe(f)} />
                      <span className={filas.nombre} aria-hidden="true">
                        {nombre(f)}
                      </span>
                      <span className={filas.cifra} aria-hidden="true">
                        {formato[orden](f)}
                      </span>
                      <span className={filas.barra} aria-hidden="true">
                        <span
                          className={filas.relleno}
                          style={{
                            width: `${maximo > 0 ? Math.max((f[orden] / maximo) * 100, 2) : 0}%`,
                            background: colorDe(f),
                          }}
                        />
                      </span>
                    </Fila>
                  </li>
                ))}
              </ol>
            </section>
          );
        })}
      </div>
    </section>
  );
}

/** La fila: enlace a la página del jugador si se cruzó con StatsBomb; si no, solo la fila. */
function Fila({
  partidoId,
  jugadorId,
  children,
}: {
  partidoId: number;
  jugadorId: number | null;
  children: ReactNode;
}) {
  if (jugadorId === null) return <div className={filas.fila}>{children}</div>;
  return (
    <Link
      to={`/partido/${partidoId}/jugador/${jugadorId}`}
      className={filas.fila}
    >
      {children}
    </Link>
  );
}
