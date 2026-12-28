# Prueba completa de TacticFox en local

Guion para probar **todo** con datos reales en el PC de Alberto (Windows, PowerShell), antes de pasar `pre-deploy` a `main` y de grabar el vídeo. Cada paso dice qué ejecutar y qué tiene que salir. Si algo no sale, apúntalo en la tabla del final con una captura y sigue.

Tiempo: unas 3 horas, casi todo esperando al pipeline. Hazlo con el **Agent Team parado**, porque comparte procesador con el modelo local y con los tests.

Rutas: el repositorio está en `C:\Users\albfi\proyectos\pizarra-ia`, y la base de datos escucha en el puerto `5433` (`POSTGRES_PORT` del `.env`).

## 0. Preparar

1. Para el Agent Team (cierra su ventana o detén el servicio).
2. Abre PowerShell y ve al repositorio:
   ```powershell
   cd C:\Users\albfi\proyectos\pizarra-ia
   ```
3. Trae lo último de `pre-deploy`:
   ```powershell
   git checkout pre-deploy
   git pull
   ```
4. Instala las dependencias nuevas:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   npm --prefix app ci
   ```
5. Comprueba que todo pasa en tu máquina (unos 5 minutos):
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q
   ```
   ✅ Esperado: `... passed`, sin `failed`.

## 1. Base de datos y Airflow

1. Abre Docker Desktop y espera a que diga «Engine running».
2. Arranca los servicios:
   ```powershell
   docker compose up -d
   docker compose exec postgres pg_isready -U pizarra
   ```
   ✅ Esperado: `accepting connections`.
3. Comprueba que el DAG se importa sin errores:
   ```powershell
   docker compose exec airflow airflow dags list-import-errors
   ```
   ✅ Esperado: `No data found`.

## 2. Entrenar el xG propio (necesita internet, ~20 min)

Descarga los tiros del Mundial 2022, la Copa América 2024, la Copa África 2023 y la Bundesliga 2023/24, entrena y escribe el informe:
```powershell
.\.venv\Scripts\python.exe scripts\entrenar_xg.py
```
✅ Esperado: `modelos\xg.joblib`, `docs\xg-propio.md` con las cifras (log loss, Brier y AUC del modelo propio frente al de StatsBomb) y `docs\img\xg-calibracion.png`.

## 3. Cargar los dos torneos (DAG, 1–2 horas)

1. Abre http://localhost:8080 (usuario `admin`; la contraseña sale con `docker compose logs airflow | Select-String -Pattern password`).
2. Activa `pizarra_ingesta` y pulsa ▶ («Trigger DAG»).
3. Espera a que todas las tareas estén en verde. Descarga la Copa América (32 partidos; StatsBomb no publica 360 de ella), carga los 83 partidos, calcula las métricas 360, el xG propio, los estilos y el índice del RAG.
4. Si una tarea sale en rojo: clic en ella → «Logs», y copia las últimas 30 líneas.

✅ Esperado: `comprobar_calidad` en verde (51 partidos de la Euro y 32 de la Copa América).

Comprobación rápida desde PowerShell:
```powershell
$env:PIZARRA_DB_URL="postgresql+psycopg://pizarra_lector:Lector2026xyz@localhost:5433/pizarra"
.\.venv\Scripts\python.exe -c "from sqlalchemy import create_engine,text; import os; e=create_engine(os.environ['PIZARRA_DB_URL']); c=e.connect(); print(c.execute(text('select origen,count(*) from gold.partido group by origen')).all()); print(c.execute(text('select count(*) from gold.foto_360')).scalar()); print(c.execute(text('select count(*) from gold.evento where xg_propio is not null')).scalar())"
```
✅ Esperado: `[('copa_america2024', 32), ('euro2024', 51)]` (más los subidos que tengas), varios millones de fotos 360 (todas de la Euro) y varios miles de tiros con xG propio.

## 4. Arrancar la API y la app

Ventana 1, la API. Usa dos conexiones: la de solo lectura para todo, y la de escritura solo para «Mi partido» (subir y borrar). En la segunda, pon la contraseña de `POSTGRES_PASSWORD` de tu `.env`:
```powershell
cd C:\Users\albfi\proyectos\pizarra-ia
$env:PIZARRA_DB_URL="postgresql+psycopg://pizarra_lector:Lector2026xyz@localhost:5433/pizarra"
$env:PIZARRA_DB_URL_ESCRITURA="postgresql+psycopg://pizarra:<POSTGRES_PASSWORD>@localhost:5433/pizarra"
.\.venv\Scripts\python.exe -m uvicorn pizarra.api.app:app
```
✅ Esperado: `Uvicorn running on http://127.0.0.1:8000`. http://localhost:8000/docs abre la documentación.

Ventana 2, la app conectada a la API:
```powershell
cd C:\Users\albfi\proyectos\pizarra-ia
$env:VITE_API_URL="http://localhost:8000"
npm --prefix app run dev
```
✅ Esperado: abre http://localhost:5173 y **no** sale la franja de «datos de ejemplo».

## 5. Lista de comprobación, pantalla por pantalla

Prueba cada pantalla en el navegador a pantalla completa y también en modo móvil (F12 → icono del móvil → iPhone 12).

### Inicio (`/`)
- [ ] Selector «Euro 2024 | Copa América 2024»; al cambiarlo, cambian el cuadro, los grupos y la URL (`?torneo=`).
- [ ] Copa América: 4 grupos (A–D), cuartos, semifinales, tercer puesto y final; banderas y nombres en español.
- [ ] El dato del torneo rota y se para al pasar el ratón.
- [ ] La final destacada abre su partido.

### Partido: la final de la Euro (`/partido/3943043`)
- [ ] Marcador con los goleadores **antes** de pulsar «Reproducir».
- [ ] Replay a ×1, ×10 y ×30: el balón se mueve, el gol hace temblar la red y el marcador gira.
- [ ] El Vestuario recibe alertas; cada una acaba con su explicación (las de gol, al menos con el texto de respaldo).
- [ ] **Vista 360:** el interruptor aparece; al activarlo se ven los 22 puntos (o los que enseñe la cámara), el área visible sombreada y quien hace la acción resaltado. Los compañeros, del color de su selección. **Comprueba la orientación:** en un tiro de España, los rivales tienen que estar entre el balón y la portería a la que tira.
- [ ] Mapa de tiros: interruptor «xG StatsBomb | xG propio»; los valores cambian y la nota dice cuál es.
- [ ] Capa «Amenaza», red de pases, momentum y controles.
- [ ] «Abrir en el minuto» desde una alerta: el campo salta a ese minuto y el marcador cuadra.
- [ ] Preguntar al Analista una de las sugeridas, y otra escrita por ti: llega la respuesta con el sello del Crítico y sus fuentes ⓘ.
- [ ] Compartir una respuesta: la imagen se descarga y se lee bien.

### Partido de la Copa América (la final, Argentina–Colombia)
- [ ] Replay y alertas como en la Euro.
- [ ] **No** aparece el interruptor «Vista 360»: StatsBomb no publica datos 360 de la Copa América.
- [ ] Pregunta al Analista: «¿Quién fue el máximo goleador de la Copa América?». Tiene que responder sobre la Copa América, no sobre la Euro.

### Jugador (desde un partido, por ejemplo Rodri en la final)
- [ ] Cifras, mapa de acciones y mapa de calor (control «Acciones | Calor»).
- [ ] Tarjetas 360: «rivales superados por pase» y «presión al recibir», con su ⓘ.

### Comparar, Selección, Rival, Torneo e Informe
- [ ] Comparar dos jugadores: escala propia y porcentajes con un decimal.
- [ ] Selección (España): el camino en el torneo, incluido «Pasa en los penaltis» si toca.
- [ ] Rival: el informe previo de una selección.
- [ ] Torneo: ranking y goleadores en los dos torneos.
- [ ] Informe del partido: se abre y se imprime bien (Ctrl+P → vista previa).

### Mi partido (`/mi-partido`)
- [ ] Sube un partido de StatsBomb (por ejemplo uno del Mundial 2022 del open data): replay y métricas, sin interruptor «Vista 360» (las subidas no llevan datos 360).
- [ ] Sube uno de Wyscout: el mapa de tiros usa el **xG propio** con su nota, no «—».
- [ ] Borra los dos.

### Sin conexión
- [ ] Para la API (Ctrl+C en la ventana 1) y recarga la app: sale el panel «Sin conexión», no una pantalla en blanco. Vuelve a arrancar la API.

### Accesibilidad
- [ ] Recorre Inicio y un partido solo con el teclado (Tab, Intro, Esc): se ve siempre dónde está el foco.
- [ ] Opcional: NVDA (gratis) lee los botones y las alertas.

## 6. Modo directo (cuando estén fusionados los lotes 28 y 29)

1. Mira qué se juega ahora (gasta 1 petición):
   ```powershell
   .\.venv\Scripts\python.exe scripts\grabar_api_football.py --en-directo
   ```
2. En una ventana nueva, lanza el directo con un partido de una liga grande. Escribe en Gold, así que necesita la conexión de escritura, y gasta unas 80–90 peticiones. Con `--avisos` también manda las alertas a Telegram, si has puesto `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en `.env` (ver «Modo directo» en el README):
   ```powershell
   cd C:\Users\albfi\proyectos\pizarra-ia
   $env:PIZARRA_DB_URL_ESCRITURA="postgresql+psycopg://pizarra:<POSTGRES_PASSWORD>@localhost:5433/pizarra"
   .\.venv\Scripts\python.exe scripts\directo.py --fixture <id>
   ```
   Deja la API (ventana 1) y la app (ventana 2) arrancadas.
3. En la app, «En directo»:
   - [ ] el partido aparece con el punto rojo;
   - [ ] el marcador y el minuto avanzan solos;
   - [ ] los goles y las tarjetas salen como alertas;
   - [ ] la tarjeta de estadísticas se actualiza.
4. Al terminar, el partido grabado se ve con el replay normal, y la evaluación da los aciertos y el retraso del aviso:
   ```powershell
   .\.venv\Scripts\python.exe scripts\evaluar.py --directo <id>
   ```
   (`<id>` es el mismo id de API-Football que en el paso 2).

## 7. Evaluación (las cifras de la memoria)

Con la API parada y el Agent Team parado:
```powershell
$env:PIZARRA_DB_URL="postgresql+psycopg://pizarra_lector:Lector2026xyz@localhost:5433/pizarra"
.\.venv\Scripts\python.exe scripts\evaluar.py --observador-todos
.\.venv\Scripts\python.exe scripts\evaluar.py --partido 3943043
```
✅ Esperado: dos ficheros nuevos en `eval\resultados\`, con la tabla del Observador por torneo y el informe del Analista.

## Resultados

| Paso | ¿Bien? | Qué ha pasado (y captura) |
| --- | --- | --- |
| 0 Tests | | |
| 1 Docker y DAG | | |
| 2 xG propio | | |
| 3 Pipeline | | |
| 4 API y app | | |
| 5 Inicio | | |
| 5 Partido Euro | | |
| 5 Partido Copa América | | |
| 5 Jugador | | |
| 5 Comparar, Selección, Rival, Torneo, Informe | | |
| 5 Mi partido | | |
| 5 Sin conexión | | |
| 5 Accesibilidad | | |
| 6 Directo | | |
| 7 Evaluación | | |
