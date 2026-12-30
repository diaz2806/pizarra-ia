import { useEffect, useMemo, useRef, useState } from "react";

import { api, type FotogramaSeguimiento, type Partido } from "../../api";
import Cesped from "../../componentes/Campo/Cesped";
import { lados as ladosDe } from "../../componentes/Campo/lados";
import { alrededor, mezcla } from "../../componentes/Campo/useSeguimiento";
import { coloresPartido } from "../../estilos/selecciones";
import { minutoDeJuego } from "../../replay/juego";
import estilos from "./FinalDestacada.module.css";

/** Segundos antes y después del tiro que se ven. */
const ANTES = 12;
const DESPUES = 2.5;
const PAUSA = 1.8; // s quieto en el gol antes de volver a empezar
const ESTELA = 1.5; // s de recorrido detrás de cada jugador

interface Gol {
  periodo: number;
  minuto: number;
  segundo: number;
  quien: string;
}

const sinMovimiento = () =>
  typeof window !== "undefined" &&
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/**
 * El último gol de la final con los 22 en movimiento (seguimiento de PFF, ADR 0020): los
 * doce segundos antes del tiro, en bucle, con la estela de cada jugador y un anillo en quien
 * chuta. Sin seguimiento no se pinta nada. Con «reducir movimiento», el instante del tiro.
 */
export default function JugadaDestacada({
  partido,
  gol,
}: {
  partido: Partido;
  gol: Gol;
}) {
  const t = gol.minuto * 60 + gol.segundo;
  const [fotogramas, setFotogramas] = useState<FotogramaSeguimiento[] | null>(
    null,
  );
  useEffect(() => {
    let vivo = true;
    api
      .seguimiento(partido.id, gol.periodo, Math.max(t - ANTES, 0), t + DESPUES)
      .then(
        (r) => vivo && setFotogramas(r?.datos.fotogramas ?? []),
        () => vivo && setFotogramas([]),
      );
    return () => {
      vivo = false;
    };
  }, [partido.id, gol.periodo, t]);

  const campo = useMemo(
    () =>
      ladosDe(
        partido.local,
        partido.visitante,
        coloresPartido(partido.local, partido.visitante),
      ),
    [partido.local, partido.visitante],
  );
  // Quien chuta: el que lleva el balón en el fotograma del tiro.
  const tirador = useMemo(() => {
    const par = fotogramas && alrededor(fotogramas, t);
    const p = par?.[0].presion;
    return p ? `${p.lado}-${p.dorsal}` : null;
  }, [fotogramas, t]);

  const puntos = useRef(new Map<string, SVGGElement>());
  const estelas = useRef(new Map<string, SVGPolylineElement>());
  const balon = useRef<SVGCircleElement | null>(null);

  useEffect(() => {
    if (!fotogramas?.length) return;
    const inicio = fotogramas[0]!.t;
    const fin = fotogramas[fotogramas.length - 1]!.t;
    const duracion = fin - inicio + PAUSA;
    const nombres = { local: campo.local, visitante: campo.visitante };
    const posicion = (seg: number) => {
      const par = alrededor(fotogramas, seg);
      if (!par) return null;
      const [a, b] = par;
      const sitio = new Map<string, [number, number]>();
      for (const lado of ["local", "visitante"] as const) {
        const despues = new Map(b[lado].map((p) => [p[0], p]));
        for (const p of a[lado]) {
          const q = despues.get(p[0]) ?? p;
          sitio.set(
            `${lado}-${p[0]}`,
            campo.punto(
              nombres[lado],
              mezcla(p[1], q[1], a.t, b.t, seg),
              mezcla(p[2], q[2], a.t, b.t, seg),
            ),
          );
        }
      }
      const pelota =
        a.balon && b.balon
          ? campo.punto(
              campo.local,
              mezcla(a.balon[0], b.balon[0], a.t, b.t, seg),
              mezcla(a.balon[1], b.balon[1], a.t, b.t, seg),
            )
          : null;
      return { sitio, pelota };
    };
    const pintar = (seg: number) => {
      const ahora = posicion(seg);
      if (!ahora) return;
      for (const [clave, g] of puntos.current) {
        const p = ahora.sitio.get(clave);
        g.style.display = p ? "" : "none";
        if (p)
          g.setAttribute(
            "transform",
            `translate(${p[0].toFixed(2)} ${p[1].toFixed(2)})`,
          );
      }
      // La estela: el mismo jugador hace un rato, en pasos de 0,1 s.
      const pasos = Array.from({ length: 16 }, (_, i) =>
        Math.max(seg - ESTELA + (i * ESTELA) / 15, inicio),
      );
      const antes = pasos.map(posicion);
      for (const [clave, linea] of estelas.current) {
        const recorrido = antes
          .map((m) => m?.sitio.get(clave))
          .filter((p): p is [number, number] => !!p);
        linea.setAttribute(
          "points",
          recorrido
            .map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`)
            .join(" "),
        );
      }
      if (balon.current) {
        balon.current.style.display = ahora.pelota ? "" : "none";
        if (ahora.pelota) {
          balon.current.setAttribute("cx", ahora.pelota[0].toFixed(2));
          balon.current.setAttribute("cy", ahora.pelota[1].toFixed(2));
        }
      }
    };
    if (sinMovimiento()) {
      pintar(t);
      return;
    }
    let cuadro = 0;
    const arranque = performance.now();
    const bucle = (ms: number) => {
      cuadro = requestAnimationFrame(bucle);
      const pasado = ((ms - arranque) / 1000) % duracion;
      pintar(Math.min(inicio + pasado, fin));
    };
    cuadro = requestAnimationFrame(bucle);
    return () => cancelAnimationFrame(cuadro);
  }, [fotogramas, campo, t]);

  if (!fotogramas?.length) return null;
  const claves = [
    ...new Set(
      fotogramas.flatMap((f) => [
        ...f.local.map((p) => `local-${p[0]}`),
        ...f.visitante.map((p) => `visitante-${p[0]}`),
      ]),
    ),
  ];
  return (
    <figure className={estilos.jugada}>
      <svg
        viewBox="0 0 120 80"
        role="img"
        aria-label={`El último gol de la final con los 22 jugadores: ${gol.quien}, ${minutoDeJuego({ ...gol })}`}
      >
        <Cesped />
        {claves.map((clave) => (
          <polyline
            key={`e-${clave}`}
            ref={(el) => {
              if (el) estelas.current.set(clave, el);
              else estelas.current.delete(clave);
            }}
            className={estilos.estelaJugada}
            stroke={campo.colorDe(
              clave.startsWith("local") ? campo.local : campo.visitante,
            )}
          />
        ))}
        {claves.map((clave) => (
          <g
            key={clave}
            ref={(el) => {
              if (el) puntos.current.set(clave, el);
              else puntos.current.delete(clave);
            }}
          >
            {clave === tirador && (
              <circle r={3.4} className={estilos.anilloTirador} />
            )}
            <circle
              r={1.7}
              className={estilos.puntoJugada}
              fill={campo.colorDe(
                clave.startsWith("local") ? campo.local : campo.visitante,
              )}
            />
          </g>
        ))}
        <circle
          ref={(el) => {
            balon.current = el;
          }}
          r={0.9}
          className={estilos.balonJugada}
        />
      </svg>
      <figcaption>
        {gol.quien} · {minutoDeJuego({ ...gol })}
      </figcaption>
    </figure>
  );
}
