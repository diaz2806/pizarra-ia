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
