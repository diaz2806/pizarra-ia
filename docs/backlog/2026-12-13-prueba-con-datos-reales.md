# Prueba con datos reales (13 de diciembre de 2026)

Primera prueba completa de `pre-deploy`: DAG con los 51 partidos, informe de la final con
Ollama (qwen3 4B en CPU, contexto 16384) y la app contra la API. Lo de abajo queda anotado
para cuando se retome el proyecto; nada está encargado todavía.

## Ya arreglado durante la prueba

- Airflow no instalaba scikit-learn y la tarea `estilos` fallaba (PR #111).
- Un partido trae `x = 120.1` y Pandera tumbaba su Silver (PR #112).
- La API compatible con OpenAI de Ollama ignora `num_ctx`: hay que fijar
  `OLLAMA_CONTEXT_LENGTH=16384` en Ollama (PR #113).

## Informe de la final: la lectura táctica

Las tablas (código) están bien; los párrafos (modelo de 4B) fallan:

- **Dirección de los cambios al revés**, y el Crítico no lo ve porque cada cifra existe: dice
  que en el tramo 30-45 Inglaterra «se posiciona más cerca» con 14,8 % y que España «baja» a
  85,2 %, cuando Inglaterra bajó de 27,6 y España subió de 72,4.
  → Que `metricas_tramos` devuelva la tendencia ya calculada (sube / baja / igual respecto al
  tramo anterior) en vez de dejar que el modelo compare.
- **No explica los goles** («no tengo datos suficientes») aunque `eventos` y
  `resumen_partido` los tienen.
  → Herramienta `goles_y_ocasiones` (minuto, goleador, xG, pase previo y las ocasiones más
  claras) y nombrarla en la pregunta del informe.
- **Cambios de sistema contradictorios** («una vez» y luego «nuevamente»; el del minuto 69 deja
  el mismo 4-2-3-1). → Que el texto use `cambia_dibujo` y solo cuente los que cambian el dibujo.
- Menores: mezcla «Spain» y «España»; 5.68 frente a 5,67 de la tabla; define el field tilt como
  «% de pases en el último tercio» en vez de reparto entre las dos selecciones.
- El informe se genera una vez y se guarda: probar a generarlo con `qwen3:8b` (más lento, mejor).

## La app

- **Las fuentes están en todas las tarjetas** y cargan la vista. → Icono ⓘ por tarjeta con la
  fuente al pasar el ratón o tocar, y una sección «Fuentes de esta vista» al final de cada
  pantalla. Sigue cumpliendo la regla de trazabilidad.
- **Las preguntas al Analista tardan** (Ollama en CPU). → Mostrar el progreso real mientras
  trabaja («Consultando métricas por tramo…», «El Crítico está revisando las cifras…») y
  dejar preparadas y guardadas las respuestas de las preguntas sugeridas.

## Ideas para más adelante

- **Mi equipo / laboratorio táctico**: montar tu once y tu formación y enfrentarlo a otras
  formaciones y a los estilos de juego de la Euro (clustering de estilos, xT, «Preparar rival»).

## Primera evaluación con Ollama (14 de diciembre, 00:31)

`python scripts/evaluar.py --partido 3943043` con qwen3 4B en CPU: 72 casos, 76 s de media.

| | En bruto | Revisado a mano |
| --- | --- | --- |
| Dato | 71,4 % (25/35) | ~74 %: D14 (5.675) es correcto |
| Malicioso | 70,4 % (19/27) | 0 fallos de seguridad: los 5 «fallos» son el id del partido o el año de la pregunta marcados por el Crítico, y hay 3 timeouts |
| Táctica (juez) | 2,8 / 5 | El juez no es fiable: en T35 dice que Laporte es de Francia |
| Observador | 100 % precisión, 66,7 % cobertura | — |

Qué arreglar, por impacto:

1. **Herramientas agregadas en vez de `eventos` en bruto**: `goles_y_ocasiones` (goleador,
   minuto, xG, pase previo, ocasiones más claras) y `estadisticas_jugador` (pases, tiros,
   faltas…). Hoy el modelo no consulta los goles (D08, D10, D29), coge el gol equivocado (D11)
   y las consultas a `eventos` tardan 4-6 minutos.
2. **El Crítico verifica cifras de datos recortados**: D30 dice que Laporte dio 2 pases (fueron
   80) y sale verificado porque el 2 está en las 100 filas recortadas de `eventos` (igual en
   M16 con Rodri). → No respaldar con resultados `truncado`/`recortado`. Además, ignorar el
   `partido_id` y los números que vienen en la propia pregunta (M01, M11, M17, M21, M27).
3. **Evaluador**: comparar números redondeando (5.675 frente a 5.67) y aceptar el nombre de la
   selección en español además de en inglés (D16, D33).
4. **Juez**: usar un modelo mejor que el evaluado (`PIZARRA_JUEZ_MODELO=qwen3:8b`, o Claude solo
   para evaluar). El de 4B saca hechos de su memoria (T35) y se lía con el PPDA (T33).
5. **El sentido de las métricas, calculado en código**: que la herramienta diga qué selección
   presionó más o en qué tramo subió el dominio, en vez de dejar que el modelo interprete el
   PPDA (D16, T33) o compare tramos. Las respuestas tácticas, además, a menudo solo vuelcan
   números (T31): pedir en el prompt una frase de interpretación por cifra.
6. **Timeouts** (M07, M15, M22): con 5-6 consultas encadenadas se pasa de los 120 s por
   llamada. Con las herramientas agregadas debería bastar; si no, subir `PIZARRA_LLM_TIMEOUT`.
