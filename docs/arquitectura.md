# Arquitectura de TacticFox (Pizarra IA)

Cuatro vistas del sistema, cada una con su diagrama: de dónde salen los datos, qué hace cada agente, qué pasa cuando alguien pregunta y dónde corre todo. Las decisiones de fondo están en `docs/adr/`; aquí se cuenta cómo encajan.

Regla que atraviesa los cuatro apartados: **las cifras se calculan en código y salen de Gold; el LLM solo las interpreta y el Crítico comprueba cada una** (`AGENTS.md`).

Estado de lo que se cuenta (`pre-deploy`, repasado el 26/12/2026):

| Pieza | Estado |
| --- | --- |
| Pipeline Bronze → Silver → Gold, métricas, xT con Wyscout, RAG | Hecho |
| Subir un partido en formato StatsBomb o Wyscout («Mi partido»), con comprobación previa | Hecho (ADR 0010 y 0014) |
| Adaptador de Wyscout a eventos de StatsBomb (`pizarra/ingesta/adaptadores/wyscout.py`) | Hecho y conectado a `POST /api/mi-partido` con `formato=wyscout` (ids en rango propio, propia puerta, sin xG) |
| Ámbito (`periodo`) en el Crítico | Hecho: `verificar(..., ambito=)` y el Analista lo calcula y lo pasa. Es una **lista blanca**: solo respalda una cifra de una parte lo consultado con ese `periodo`, un tramo de esa parte o una fila que diga su parte (ADR 0011) |
| Unidad de la cifra en el Crítico | Hecho: «0 goles» solo se respalda con un dato de goles (ADR 0012) |
| Tanda de penaltis | Hecho: el `periodo` 5 queda fuera de métricas, tiros, xT y estilos; `Consultas.partido()` cuenta aparte `penaltis_local` y `penaltis_visitante` y el marcador de la app los muestra |
| Lote 20 de la app | Hecho: compartir una respuesta verificada como imagen, mapa de calor en la página de jugador, transiciones y «Dato del torneo» en Inicio |
| Rendimiento y cobertura | Medidos: LCP de 640 a 732 ms y CLS máximo de 0,027 en móvil con CPU ×4 ([`rendimiento.md`](rendimiento.md)); 98 % de cobertura en `pizarra/` y 100 % en `pizarra/metricas/`, con umbral en el CI ([`cobertura.md`](cobertura.md)) |
| Demo estática en GitHub Pages | Hecho en el repo (exportador, `scripts/publicar_demo.ps1`); Pages se activa a mano |

---

## 1. Datos

**ADR:** [0001](adr/0001-datos-statsbomb-euro-2024.md) (fuente), [0002](adr/0002-modelo-gold.md) (Gold), [0006](adr/0006-xt-entrenado-con-wyscout.md) (xT con Wyscout), [0007](adr/0007-rag-con-pgvector.md) (RAG), [0010](adr/0010-partidos-subidos.md) y [0014](adr/0014-partidos-subidos-wyscout-y-comprobacion.md) (partidos subidos; el 0014 sustituye los puntos de formato e ids del 0010).
**Ficheros clave:** `dags/pizarra_ingesta.py`, `pizarra/ingesta/` (`bronze.py`, `silver.py`, `esquemas.py`, `gold.py`, `pipeline.py`, `wyscout.py`, `subida.py`), `pizarra/gold/modelo.py`, `pizarra/gold/metricas.py`, `pizarra/metricas/`, `pizarra/rag.py`.

Los 51 partidos de la Euro 2024 (StatsBomb Open Data, competición 55, temporada 282) pasan por el DAG `pizarra_ingesta` de Airflow: Bronze (JSON crudo en `data/bronze/`), Silver (aplanado y validado con Pandera) y Gold (esquema `gold` de PostgreSQL). Wyscout 2017/18 no entra en el flujo de los partidos: solo entrena la rejilla de xT, una vez. Un partido subido por el usuario sigue el mismo camino desde Silver, sin pasar por Airflow.

```mermaid
flowchart LR
    SB["StatsBomb Open Data<br/>Euro 2024, 51 partidos"]
    WY["Wyscout 2017/18<br/>descarga manual en data/wyscout"]
    UP["Partido subido<br/>StatsBomb o Wyscout"]

    subgraph AF["Airflow: DAG pizarra_ingesta"]
        direction LR
        CT["crear_tablas"] --> XT["entrenar_xt"]
        XT --> BR["bronze"]
        BR --> SI["silver"]
        SI --> GO["gold"]
        GO --> ME["metricas"]
        ME --> ES["estilos"]
        ES --> CC["comprobar_calidad"]
        CC --> RG["indexar_rag"]
    end

    SB --> BR
    WY --> XT
    BRZ[("Bronze<br/>data/bronze")]
    SLV[("Silver<br/>validado con Pandera")]
    BR --> BRZ
    SI --> SLV

    UP -->|"POST /api/mi-partido<br/>pizarra/ingesta/subida.py"| PAN["Pandera"]
    PAN --> SLV

    subgraph GD["PostgreSQL 16: esquema gold"]
        direction TB
        T1["seleccion, jugador, partido, evento,<br/>alineacion, cambio_tactico"]
        T2["metrica_partido, metrica_tramo,<br/>red_pases_nodo, red_pases_arista,<br/>xt_jugador, xt_seleccion"]
        T3["estilo_seleccion, xt_rejilla"]
        T4["fragmento<br/>texto y embedding pgvector"]
    end

    SLV --> GO
    GO --> T1
    ME --> T2
    ES --> T3
    XT --> T3
    RG --> T4
    SLV -.->|"subida: partido y métricas<br/>en una transacción"| GD
    EMB["Ollama: nomic-embed-text"] --> RG
```

Notas:
- **Medallón:** `bronze` → `silver` → `gold` → `metricas` van por partido (grupo mapeado); `estilos` mira todo el torneo, `comprobar_calidad` exige los 51 partidos y `indexar_rag` va al final porque necesita métricas y estilos.
- **Tablas de Gold:** las seis de `pizarra/gold/modelo.py`, las de métricas y la rejilla de `pizarra/gold/metricas.py` y `fragmento` de `pizarra/rag.py`.
- **RAG:** `gold.fragmento` guarda fichas de partido (escritas por código desde Gold) e informes verificados, con su embedding; en PostgreSQL la búsqueda usa pgvector (`<=>`). La imagen del `docker-compose.yml` es `pgvector/pgvector:pg16`.
- **Partidos subidos:** van a las mismas tablas con `gold.partido.origen = 'subido'` (ids de partido desde 2.000.000.000; los ids de equipo y de jugador de Wyscout se desplazan 1.000.000.000 y los de evento se renumeran) y no cuentan en las cifras del torneo. Formatos admitidos: StatsBomb y Wyscout (`docs/formato-mi-partido.md`); Wyscout pasa por su adaptador a eventos de StatsBomb. Antes de subir, `POST /api/mi-partido/comprobar` lee el fichero sin guardarlo y dice qué métricas se podrán calcular. Escribir en Gold necesita `PIZARRA_DB_URL_ESCRITURA` (el usuario de lectura no puede) y la API solo acepta subir y borrar desde la propia app (CSRF).

---

## 2. Agentes

**ADR:** [0003](adr/0003-reglas-del-observador.md) y [0008](adr/0008-amenaza-sostenida-xt.md) (Observador), [0004](adr/0004-llm-local-con-ollama.md) (Analista y LLM), [0011](adr/0011-ambito-del-critico.md) (ámbito del Crítico), [0012](adr/0012-unidad-de-las-cifras-en-el-critico.md) (unidad de las cifras), [0013](adr/0013-tiempo-de-espera-del-llm.md) (tiempo de espera del LLM).
**Ficheros clave:** `pizarra/agentes/observador.py`, `pizarra/agentes/analista.py`, `pizarra/agentes/critico.py`, `pizarra/agentes/llm.py`, `pizarra/herramientas.py`, `pizarra/consultas.py`, `pizarra/mcp/servidor.py`, `pizarra/api/proactivo.py`.

- **Observador (reglas, sin LLM):** sigue el partido evento a evento y emite `Alerta` con las cifras que la justifican. Ocho tipos: `gol` (también goles en propia puerta), `penalti`, `ocasion` (xG ≥ 0,3), `expulsion`, `cambio_sistema`, `racha_tiros`, `cambio_dominio` (field tilt) y `amenaza_sostenida` (xT).
- **Analista (LLM):** interpreta. Consulta Gold solo a través de las herramientas de `pizarra/herramientas.py`, el catálogo único que también publica el servidor MCP `pizarra-mcp`. Modelo local con Ollama por defecto; `anthropic` como alternativa.
- **Crítico (sin LLM):** `verificar` comprueba que cada cifra del texto está en los datos consultados, que las selecciones nombradas son las permitidas y, con `ambito={"periodo": 1 | 2}`, que la cifra vale para esa parte (lista blanca) y, si el texto escribe su unidad («15 goles»), que es de esa magnitud. Lo que no respalda va a `cifras_sin_respaldo` o `cifras_fuera_de_ambito`.

```mermaid
flowchart TD
    EV["Eventos del partido<br/>replay desde Silver"] --> OBS

    subgraph OBS["Observador: reglas, sin LLM"]
        direction TB
        A1["gol, penalti, ocasion, expulsion"]
        A2["cambio_sistema, racha_tiros"]
        A3["cambio_dominio, amenaza_sostenida"]
    end

    OBS -->|"Alerta con sus cifras"| ANA
    PRE["Pregunta del usuario"] --> ANA

    subgraph ANA["Analista: LLM"]
        direction TB
        LLM["Redacta y pide herramientas"]
    end

    subgraph HER["Herramientas sobre Gold: pizarra/herramientas.py"]
        direction TB
        H1["Partidos: listar_partidos, partido"]
        H2["Totales y jugadores: resumen_partido, goles_y_ocasiones,<br/>estadisticas_jugadores, buscar_jugador"]
        H3["Táctica: metricas_partido, metricas_tramos,<br/>alineaciones, cambios_tacticos, red_pases"]
        H4["Amenaza: xt_jugadores, xt_selecciones"]
        H5["Torneo: ranking_torneo, estilo_juego"]
        H6["Jugadas y texto: eventos, buscar_en_informes"]
    end

    ANA <-->|"llamada y hechos<br/>datos + fuente"| HER
    HER --> GOLD[("Gold")]

    ANA -->|"borrador, hechos,<br/>selecciones y ámbito"| CRI

    subgraph CRI["Crítico: sin LLM"]
        direction TB
        C1["Cifras respaldadas por los datos"]
        C2["Selecciones permitidas"]
        C3["Ámbito: periodo 1 o 2"]
    end

    CRI -->|"sin respaldo o fuera de ámbito:<br/>reescribe, hasta MAX_REESCRITURAS"| ANA
    CRI -->|"verificado"| OUT["Respuesta con fuentes y sello"]
```

Cómo se pasan la pelota:
1. El Observador avisa por reglas; el Analista explica la alerta (`Analista.explicar`) con sus cifras como hechos.
2. Ante una pregunta, el Analista consulta herramientas; cada resultado es un hecho (`datos` y `fuente`).
3. El Analista deduce el ámbito de la pregunta (por ejemplo «segunda parte» → `periodo` 2; función `_ambito`) y se lo pasa al Crítico junto con los hechos y las selecciones permitidas.
4. Si el Crítico rechaza, el Analista reescribe con la lista de lo que falla, hasta `MAX_REESCRITURAS`. Solo una respuesta verificada se marca como tal y se guarda.

---

## 3. Una pregunta, de punta a punta

**ADR:** [0004](adr/0004-llm-local-con-ollama.md), [0005](adr/0005-api-y-frontend.md) (API y SSE), [0011](adr/0011-ambito-del-critico.md).
**Ficheros clave:** `app/src/componentes/Pregunta/Pregunta.tsx`, `app/src/componentes/Vestuario/Sello.tsx`, `pizarra/api/app.py` (`/api/partidos/{partido_id}/pregunta/flujo`), `pizarra/api/respuestas.py`, `pizarra/agentes/analista.py`, `pizarra/agentes/critico.py`, `pizarra/herramientas.py`.

La caché de respuestas (`Respuestas`) guarda en `informes/respuestas/<partido>.json` solo lo que el Crítico dio por bueno, con la clave de la pregunta normalizada (sin mayúsculas, tildes ni signos) y el modelo que la escribió; si cambia el modelo, no se usa. Las preguntas sobre todo el torneo se guardan con la clave `0`. Para empezar de cero se borra esa carpeta.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant APP as App React
    participant API as API FastAPI
    participant CA as Cache de respuestas
    participant AN as Analista
    participant LLM as LLM Ollama
    participant GO as Gold via Consultas
    participant CR as Critico

    U->>APP: escribe una pregunta
    APP->>API: POST /api/partidos/id/pregunta/flujo
    API->>CA: buscar(partido, pregunta, modelo)
    alt respuesta guardada
        CA-->>API: respuesta verificada
        API-->>APP: SSE respuesta con guardada = true
    else sin respuesta guardada
        CA-->>API: nada
        API->>AN: responder(pregunta, partido)
        AN->>AN: calcula el ambito, por ejemplo periodo 2
        loop hasta MAX_LLAMADAS herramientas
            AN->>LLM: peticion y herramientas
            LLM-->>AN: llamada a una herramienta
            AN->>GO: ejecutar herramienta validada
            GO-->>AN: datos y fuente
            API-->>APP: SSE progreso: herramienta
        end
        LLM-->>AN: borrador
        AN->>CR: verificar(texto, hechos, selecciones, ambito)
        API-->>APP: SSE progreso: verificando
        alt cifras sin respaldo o fuera de ambito
            CR-->>AN: lista de lo que falla
            AN->>LLM: reescribe sin ellas
        else todo respaldado
            CR-->>AN: veredicto ok
        end
        AN-->>API: respuesta, fuentes y veredicto
        API->>CA: guardar, solo si esta verificada
        API-->>APP: SSE respuesta con guardada = false
    end
    APP-->>U: texto, fuentes y sello de verificacion
```

El sello de la app (`Sello.tsx`) refleja el veredicto del Crítico: una respuesta no verificada no se guarda en la caché.

---

## 4. Despliegue

**ADR:** [0009](adr/0009-demo-estatica.md) (demo estática), [0010](adr/0010-partidos-subidos.md) (qué no puede hacer la demo), [0004](adr/0004-llm-local-con-ollama.md) (LLM local), [0005](adr/0005-api-y-frontend.md).
**Ficheros clave:** `docker-compose.yml`, `pizarra/api/app.py`, `pizarra/estatico.py`, `scripts/exportar_estatico.py`, `scripts/precalentar.py`, `scripts/publicar_demo.ps1`, `app/` (`VITE_MODO=estatico`, `clienteEstatico`, `HashRouter`).

- **Local (completo):** PostgreSQL (pgvector) y Airflow en Docker; Ollama en el equipo para el Analista y los embeddings; la API FastAPI con Gold y la app React. Admite preguntas libres y subir partidos.
- **Demo estática:** la app compilada con `VITE_MODO=estatico` lee JSON exportados de la API y las cachés verificadas de `informes/`, y se publica en la rama `gh-pages` (GitHub Pages). Sin servidor, sin modelo y sin secretos; solo responde las preguntas propuestas que tienen respuesta guardada, y «Mi partido» explica que hace falta el proyecto en local. Hay que regenerarla cuando cambien datos, métricas o modelo.

```mermaid
flowchart LR
    subgraph LOCAL["Local: proyecto completo"]
        direction TB
        DK["Docker Compose<br/>PostgreSQL pgvector y Airflow"]
        OL["Ollama<br/>LLM y embeddings"]
        AP["API FastAPI<br/>uvicorn pizarra.api.app:app"]
        FE["App React + Vite"]
        DK --> AP
        OL --> AP
        AP --> FE
    end

    subgraph DEMO["Demo estática: GitHub Pages"]
        direction TB
        PRE["scripts/precalentar.py<br/>respuestas verificadas"]
        EXP["scripts/exportar_estatico.py<br/>pizarra/estatico.py"]
        BLD["App compilada<br/>VITE_MODO=estatico"]
        GHP["Rama gh-pages"]
        PRE --> EXP
        EXP --> BLD
        BLD --> GHP
    end

    AP -->|"lo que responde la API,<br/>guardado como JSON"| EXP
    CACHE["informes/ con cachés verificadas"] --> EXP
    PUB["scripts/publicar_demo.ps1<br/>encadena los pasos"] -.-> PRE
    GHP --> NAV["Navegador: solo datos precalculados"]
```
