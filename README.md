# BlueGrow · Agente de crecimiento Bluetaber

> **Hackathon LATAM GenAI 2026.** *Tu carrera merece control de versiones.* BlueGrow acompaña a cada colaborador desde su PDI hasta su evaluación: arma el plan de carrera con la base de conocimiento oficial, le recuerda cada día qué lograr, registra sus avances e iniciativas, replantea el plan con el feedback del jefe y, a pedido, evalúa sus logros frente a su última calificación. El motor es **ICA**. Ver [BlueGrow: pantallas y gamificación](#0-bluegrow-pantallas-y-gamificación).

Aplicación web piloto que usa agentes de IA para acompañar a cada **Bluetaber** en su desarrollo profesional. El agente propone planes de carrera basados en la **base de conocimiento oficial** (archivos PowerPoint, PDF, Excel y Word en Google Drive), hace seguimiento diario dentro de la web y deja trazabilidad completa para auditoría, KPIs y costos.

> **Estado:** piloto en desarrollo (300 colaboradores). Los usuarios de prueba son **sintéticos**. Las piezas provisionales están marcadas con `TODO` y listadas en [Pendientes](#17-pendientes-antes-de-producción).

## App publicada

[![BlueGrow publicado en Railway: pantalla de ingreso](docs/img/app-railway.png)](https://frontend-production-5b3b2231.up.railway.app)

| Servicio en Railway | Enlace |
|---|---|
| **Aplicación** | [frontend-production-5b3b2231.up.railway.app](https://frontend-production-5b3b2231.up.railway.app) |
| API y documentación interactiva | [backend-production-8a4e4379.up.railway.app/docs](https://backend-production-8a4e4379.up.railway.app/docs) |
| Estado del backend | [/healthz](https://backend-production-8a4e4379.up.railway.app/healthz) |

Solo pueden crear cuenta las matrículas autorizadas; los usuarios de demostración funcionan únicamente en local. Mientras ICA no esté configurada, las respuestas del agente son simuladas y llevan la marca «[Modo demo]». Cómo se publicó: [Despliegue en Railway](#15-despliegue-en-railway).

## Contenido

0. [BlueGrow: pantallas y gamificación](#0-bluegrow-pantallas-y-gamificación)
1. [Qué hace la aplicación](#1-qué-hace-la-aplicación)
2. [Recorrido del colaborador](#2-recorrido-del-colaborador)
3. [Arquitectura](#3-arquitectura)
4. [Flujo de datos](#4-flujo-de-datos)
5. [Base de conocimiento y RAG](#5-base-de-conocimiento-y-rag)
6. [Agentes de IA, ICA y modo demo](#6-agentes-de-ia-ica-y-modo-demo)
7. [Modelo de datos de interacciones y auditoría](#7-modelo-de-datos-de-interacciones-y-auditoría)
8. [Reporte de seguimiento y KPIs](#8-reporte-de-seguimiento-y-kpis)
9. [Estructura del repositorio](#9-estructura-del-repositorio)
10. [Instalación y ejecución paso a paso](#10-instalación-y-ejecución-paso-a-paso)
11. [Conectar Google Drive](#11-conectar-google-drive)
12. [Variables de entorno](#12-variables-de-entorno)
13. [Pruebas](#13-pruebas)
14. [Referencia de la API](#14-referencia-de-la-api)
15. [Despliegue en Railway](#15-despliegue-en-railway)
16. [Solución de problemas](#16-solución-de-problemas)
17. [Pendientes antes de producción](#17-pendientes-antes-de-producción)
18. [Seguridad y privacidad](#18-seguridad-y-privacidad)

---

## 0. BlueGrow: pantallas y gamificación

### Colaborador

| Pestaña | Qué hace | API |
|---|---|---|
| **Mi repo** | Une el repo del semestre y el avance: 26 semanas, racha, XP, competencias (3 evidencias completan una), avance del plan y posición actual → futura. | `GET /api/juego`, `GET /api/plan/avance` |
| **Plan de carrera** | 1) Formulario del **PDI** (basado en la plantilla *Mi PDI 2025.xlsx*). 2) Formulario **FODA** con preguntas base. 3) `agente_plan` genera, con RAG, el FODA, las **competencias requeridas para la posición futura** (nivel actual → requerido), las **acciones**, el **cronograma** (Gantt) y las **fuentes de información** citadas. | `GET/POST /api/plan/formulario`, `POST /api/plan/generar`, `GET /api/plan/actual` |
| **Commit y seguimiento** | El bot asigna las **metas del día** a partir del cronograma, envía **recordatorios** (inicio, cierre y último aviso del día) y pide marcar cada meta como *logrado*, *no logrado* o *necesito más tiempo*; lo pendiente pasa al día siguiente. En la misma pestaña: chat con el bot, commit semanal e **iniciativas propias**, que se agregan al plan como acciones nuevas. | `GET /api/seguimiento/hoy`, `POST /api/seguimiento/metas/{id}`, `GET /api/seguimiento`, `POST /api/seguimiento/mensaje`, `POST /api/commit`, `POST /api/plan/iniciativa` |
| **Mis logros** | Resumen semanal, **hitos** (inicio, competencias, certificaciones, metas 10/25/50/100, iniciativas, feedback, plan) y **línea de tiempo**. El botón *Generar evaluación* pide a `agente_evaluacion` puntajes por competencia y los compara con la última calificación del jefe: columna comparativa y veredicto **avanzaste / no avanzaste**. | `GET /api/logros`, `POST /api/logros/evaluar` |
| **Feedback** | Registra la calificación del jefe (letra A–E y puntaje 1–5 por competencia del Diccionario 2026) y sus comentarios. Los comentarios alimentan a `agente_feedback`, que **replantea acciones y cronograma**; el seguimiento toma las actividades nuevas desde ese mismo día. | `POST /api/feedback`, `GET /api/feedback` |

### Administrador

| Pestaña | Qué hace | API |
|---|---|---|
| **Colaboradores** | Listado de usuarios con nivel de avance del plan, posición actual, posición futura, última calificación, evaluación del agente y resumen de logros con palabras clave. Búsqueda y exportación a CSV. | `GET /api/admin/colaboradores` |
| **Reporte del agente** | Auditoría: cada llamada a ICA con operación, proveedor, tokens, costo y valoración. | `GET /api/admin/reporte` |
| **Base de conocimiento** | Documentos indexados y sincronización. | `GET /api/admin/conocimiento` |

### Reglas

- **Juego** ([`services/juego.py`](backend/app/services/juego.py)): +20 XP por semana con commit, +20 XP por competencia completa; las vacaciones (tabla `pausas`) no rompen la racha y la meta de equipo solo muestra conteos agregados. No hay ranking individual.
- **Plan y seguimiento** ([`services/carrera.py`](backend/app/services/carrera.py)): el cronograma programa 2 acciones en paralelo de 2 semanas cada una. Cada día se eligen hasta 3 metas en este orden: arrastradas de ayer, activas (rotan por día), atrasadas y próximas.
- **Evaluación del agente:** se compara contra la última calificación registrada en Feedback. «Avanzaste» si el agente puntúa, en promedio, al menos **0,25** puntos más (`UMBRAL_AVANCE`); sin calificación previa, el veredicto es «sin referencia».
- **Competencias** ([`services/competencias.py`](backend/app/services/competencias.py)): Diccionario de Competencias 2026. Core: Excelencia, Trabajo en equipo, Orientación a las personas, Innovación, Accountability. Específicas: Adaptabilidad al cambio, Liderazgo, Entendimiento del negocio, Manejo de conflictos. Escala 1–5: No lo describe, Requiere desarrollo, Lo describe, Sobresaliente, Referente.

**Política de Uso de IA de Bluetab:** los puntos, la racha y la evaluación del agente **no son calificaciones oficiales** ni se usan para evaluar desempeño; nada se envía al jefe: el colaborador lo revisa y decide (aprobación humana). Los datos de la demo son ficticios.

### Diseño

El frontend sigue el diseño de `Commit-aterrizaje.html`: tipografías Bricolage Grotesque, DM Sans y JetBrains Mono; paleta tinta `#1A1550`, índigo `#2E2A7B`, lavanda `#ECECFA`, naranja `#E8590C` y ámbar `#FFB21A`, más los colores del logo (azul `#1E2A8C`, morado `#6B2C91`, celeste `#3D9BE9`). La **mascota de BlueGrow** (`frontend/public/marca/`) acompaña cada pestaña con mensajes de estado. Estilos en [`frontend/src/styles.css`](frontend/src/styles.css) y piezas compartidas en [`components/ui.jsx`](frontend/src/components/ui.jsx).

### Demo (usuaria sintética Valeria)

1. Crear la cuenta en la pantalla de acceso: matrícula `BT0004`, correo `valeria.demo@ejemplo.com`.
2. Cargar su semestre de ejemplo (14 commits, 23 evidencias, racha 5): `docker compose exec backend python -m app.demo_semestre valeria.demo@ejemplo.com` (o, en local, desde `backend/`: `python -m app.demo_semestre valeria.demo@ejemplo.com`). Las fechas son relativas al día en que se ejecuta; con `--forzar` se vuelve a cargar.
3. Recorrido: **Mi repo** → **Plan de carrera** (completar PDI y FODA, generar el plan) → **Commit y seguimiento** (marcar las metas del día, registrar una iniciativa) → **Feedback** (registrar calificación y comentarios: el plan se replantea) → **Mis logros** (*Generar evaluación*) → con el usuario admin, **Colaboradores** y **Reporte del agente**.

Si la base ya existía, el backend aplica al arrancar los scripts que falten. Los de usuarios demo solo se aplican con `DATOS_DEMO=true`.

**Release:** el endpoint `POST /api/release` (borrador de autoevaluación) sigue disponible en la API, pero ya no tiene pestaña. La imagen opcional `frontend/public/ciudad/` tampoco se muestra.

**Herramientas de desarrollo declaradas:** parte del código y de las pruebas se escribió con asistencia de IA (Claude) y fue revisado por el equipo. El motor de la solución en ejecución es ICA.

## 1. Qué hace la aplicación

| Función | Descripción |
|---|---|
| **Acceso seguro** | Cuenta propia con matrícula, correo y contraseña. Solo pueden registrarse las matrículas que RR. HH. cargó antes. |
| **Términos y condiciones** | Aceptación obligatoria con versión y fecha como evidencia. |
| **Plan de carrera** | A partir de los formularios de PDI y FODA, el agente propone ruta (lateral o ascendente), posición futura, FODA, competencias requeridas, acciones y cronograma, usando fragmentos de la base de conocimiento. El plan **cita sus fuentes** (documento y diapositiva, página u hoja). |
| **Commit y seguimiento** | Metas diarias tomadas del cronograma, recordatorios, cierre del día (logrado / no logrado / más tiempo), chat con el bot, commit semanal e iniciativas propias que actualizan el plan. |
| **Mis logros** | Resumen semanal, hitos, línea de tiempo y evaluación del agente comparada con la última calificación del jefe. |
| **Feedback** | Calificación y comentarios del jefe; el agente replantea acciones y cronograma con esos comentarios. |
| **Colaboradores** *(admin)* | Avance, posiciones, última calificación y logros con palabras clave de cada usuario. |
| **Valoración de respuestas** | Cada respuesta del agente tiene botones «¿Te sirvió? Sí / No». Es la señal principal para mejorar el agente. |
| **Base de conocimiento** *(admin)* | Sincroniza los archivos de Google Drive: extrae el texto, lo divide en fragmentos, calcula embeddings y los indexa. |
| **Reporte del agente** *(admin)* | KPIs del agente, KPIs de uso, costo por sesión de cada usuario y exportación a CSV. |
| **Auditoría** | Cada llamada al agente queda registrada en la base de datos (prompt, respuesta, fuentes, tokens, costo, latencia, estado) y no se puede modificar ni borrar. |

> Los estimados de calificación y la evaluación del agente son **no oficiales**. La calificación oficial la define la evaluación de desempeño.

## 2. Recorrido del colaborador

```mermaid
flowchart LR
    A[Crear cuenta] --> B[Aceptar T&C]
    B --> P[Formularios<br/>PDI y FODA]
    P --> C[Generar plan<br/>acciones · cronograma · fuentes]
    C --> D[Metas del día<br/>recordatorios y cierre]
    D --> I[Iniciativas propias]
    I --> C
    D --> L[Mis logros<br/>hitos · evaluación del agente]
    L --> E[Feedback del jefe]
    E -->|replantea acciones<br/>y cronograma| C
    C -.-> V[Valorar respuestas<br/>Sí / No]
    D -.-> V
```

El administrador sincroniza la base de conocimiento, revisa el reporte del agente y sigue a los colaboradores en **Colaboradores**.

## 3. Arquitectura

### 3.1 Vista lógica

```mermaid
flowchart LR
    U([Bluetaber / Admin<br/>navegador]) --> FE[Frontend<br/>React + nginx]
    U -->|JSON + JWT| API
    subgraph BE[Backend FastAPI]
        API[Routers<br/>auth · plan · seguimiento · commit<br/>logros · feedback · admin]
        AG[Ejecución auditada<br/>services/agente.py]
        RAG[Búsqueda híbrida<br/>services/rag.py]
        ING[Ingesta<br/>extracción · fragmentos · embeddings]
        API --> AG
        API --> RAG
        API -->|Sincronizar ahora| ING
    end
    AG -->|HTTPS| ICA[ICA de IBM<br/>chat/completions]
    AG -.->|MODO_DEMO| DEMO[Respuestas simuladas]
    GD[(Google Drive<br/>PPT · PDF · Excel · Word)] -->|Drive API<br/>solo lectura| ING
    API --> DB[(PostgreSQL 16<br/>+ pgvector)]
    AG -->|auditoría| DB
    RAG --> DB
    ING --> DB
```

### 3.2 Despliegue en Railway

```mermaid
flowchart LR
    U([Navegador]) -->|HTTPS| FE
    U -->|HTTPS + JWT| BE
    subgraph RW[Proyecto bluegrow en Railway]
        FE[frontend<br/>nginx :8080<br/>dominio público]
        BE[backend<br/>FastAPI :8000<br/>dominio público]
        DB[(db<br/>pgvector pg16 :5432<br/>solo red privada)]
        VB[/backend-volume<br/>modelo de embeddings/]
        VD[/db-volume<br/>datos/]
        BE -->|red privada| DB
        BE --- VB
        DB --- VD
    end
    BE -->|cuenta de servicio<br/>drive.readonly| GD[(Google Drive)]
    BE -.->|cuando se configure| ICA[ICA de IBM]
    DEV([Equipo de desarrollo]) -->|railway up| RW
    DEV -->|git push| GH[GitHub]
```

El navegador descarga la aplicación del `frontend` y llama directamente al `backend`, que solo acepta ese origen (CORS). La base no tiene dominio público. En local, Docker Compose levanta los mismos tres servicios con las mismas imágenes.

### 3.3 Componentes

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| Frontend | React 18 + Vite, nginx | Pantallas del colaborador y del administrador. La URL del backend se incrusta al compilar. |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2 | API, autenticación, reglas de negocio, ejecución auditada de agentes, reportes. |
| Ingesta | `pypdf`, `python-docx`, `python-pptx`, `openpyxl`, `fastembed` | Lee Google Drive, extrae texto, fragmenta y calcula embeddings. |
| Base de datos | PostgreSQL 16 + pgvector | Datos de negocio, vectores del RAG, auditoría y analítica (vistas para BI). |
| Migraciones | [`app/migrar.py`](backend/app/migrar.py) | Aplica los scripts de `backend/sql/` al arrancar y autoriza al primer administrador. |
| Base de conocimiento | Google Drive API | Origen de los documentos; acceso de solo lectura con una cuenta de servicio. |
| Agentes | ICA de IBM (API compatible con OpenAI) | Generan planes, seguimiento, replanteos y evaluaciones. |
| Plataforma | Railway (servidor), Docker Compose (local) | Ejecutan los mismos contenedores. |

**Decisiones de diseño**

- **Una sola base de datos.** Negocio, vectores, auditoría y analítica viven en PostgreSQL: un solo respaldo y consultas que cruzan todo (por ejemplo, costo por sesión).
- **La base de conocimiento no se sube a ICA.** El backend busca los fragmentos y los envía como contexto en cada llamada. Así no se depende de funciones de ICA no documentadas y cada respuesta cita sus fuentes.
- **Todo pasa por un punto auditado.** Ningún router llama al modelo directamente: usan `services/agente.py`, que mide, calcula el costo y registra cada interacción.
- **Base siempre al día.** Los scripts SQL se pueden repetir sin efecto y se aplican en cada arranque: el mismo contenedor sirve para una base nueva y para una existente.
- **Sin tareas programadas obligatorias.** El seguimiento y las metas del día se generan al abrir la pantalla; los recordatorios son notificaciones del navegador; la sincronización se lanza con un botón o con un comando que se puede programar con cron.

## 4. Flujo de datos

### 4.1 Ingesta de la base de conocimiento

```mermaid
sequenceDiagram
    actor A as Admin
    participant BE as Backend
    participant GD as Google Drive
    participant DB as PostgreSQL
    A->>BE: POST /api/admin/conocimiento/sincronizar
    BE->>GD: token (cuenta de servicio) + listar carpeta y subcarpetas
    GD-->>BE: archivos con hash o fecha de cambio
    loop cada archivo nuevo o modificado
        BE->>GD: descargar contenido
        BE->>BE: extraer texto por sección → fragmentar → embeddings
        BE->>DB: documentos_conocimiento + fragmentos_rag (vector + tsvector)
    end
    BE->>DB: desactivar archivos borrados de Google Drive
    BE->>DB: sincronizaciones_conocimiento (resumen)
```

### 4.2 Generar el plan (con RAG y auditoría)

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend
    participant DB as PostgreSQL
    participant IA as ICA (o modo demo)
    FE->>BE: POST /api/plan/formulario (PDI + FODA)
    FE->>BE: POST /api/plan/generar
    BE->>DB: búsqueda híbrida: vectores (pgvector) + texto completo
    DB-->>BE: 6 fragmentos más relevantes
    BE->>IA: agente_plan (nivel, PDI, respuestas FODA, contexto oficial)
    IA-->>BE: JSON del plan + tokens usados
    BE->>DB: interacciones_agente (prompt, respuesta, fragmentos, tokens, costo, latencia)
    BE->>BE: normaliza acciones y completa el cronograma
    BE->>DB: planes (con fuentes) + eventos_uso
    BE-->>FE: plan con fuentes citadas
```

### 4.3 Seguimiento diario, logros, feedback y valoración

- **Metas del día:** al abrir *Commit y seguimiento* se crean en `compromisos_diarios` hasta 3 metas tomadas del cronograma, más las que quedaron pendientes o con «más tiempo» ayer. Al marcar todas, el bot cierra el día con un mensaje.
- **Recordatorios:** el navegador avisa a las horas de `RECORDATORIO_INICIO`, `RECORDATORIO_CIERRE` y `RECORDATORIO_ULTIMO` si la app está abierta y el colaborador dio permiso de notificaciones.
- **Chat:** el mensaje del día (uno por día, garantizado por un índice único) y las respuestas usan el plan, las metas de hoy, la última calificación del jefe, la conversación reciente y 3 fragmentos de la base de conocimiento.
- **Iniciativas:** se guardan en el plan como acción «Iniciativa propia» con 2 semanas en el cronograma.
- **Feedback:** se guarda la calificación y los comentarios; `agente_feedback` devuelve acciones y cronograma replanteados, que reemplazan los del plan (con registro en `ajustes`). Las metas pendientes de hoy se vuelven a elegir.
- **Logros:** la línea de tiempo se arma con evidencias, metas logradas, iniciativas, feedbacks y planes. La evaluación (`agente_evaluacion`, 4 fragmentos del diccionario) se guarda en `evaluaciones_agente`.
- **Valoración:** «Sí / No» sobre cualquier respuesta crea o actualiza una fila en `valoraciones_interaccion`.

Cada uno de estos pasos registra su interacción en `interacciones_agente` y su evento en `eventos_uso`.

El diagrama editable está en [`docs/flujo_datos.drawio`](docs/flujo_datos.drawio) (se abre en [diagrams.net](https://app.diagrams.net)).

## 5. Base de conocimiento y RAG

### 5.1 De dónde sale la información

Los documentos oficiales (PowerPoint, PDF, Excel, Word y archivos nativos de Google) están en una **carpeta de Google Drive** de la empresa. El backend la lee con la API de Drive, en modo solo lectura.

| Entorno | Fuente | Configuración |
|---|---|---|
| Desarrollo (por defecto) | Carpeta local [`base_conocimiento_demo/`](base_conocimiento_demo/) | `FUENTE_CONOCIMIENTO=local` |
| Servidor (Railway) | Carpeta de Google Drive compartida con la cuenta de servicio | `FUENTE_CONOCIMIENTO=drive`, `DRIVE_CARPETA`, `GOOGLE_CREDENCIALES` |

La carpeta local contiene los documentos de referencia de carrera. **No se versionan** (están en `.gitignore`): cada persona los copia a `base_conocimiento_demo/` desde la fuente oficial antes de sincronizar.

| Archivo | Uso en BlueGrow |
|---|---|
| `Carreras 2026.pdf`, `Carreras Bluetab V2026.pdf`, `Carreras 07-01-presentación 2026.pdf` | Rutas y posiciones para el plan |
| `Diccionario de Competencias 2026.pdf` | Competencias, niveles y conductas (plan, feedback y evaluación) |
| `Criterios de cambios de categorías para publicar.xlsx`, `Lineamientos Críterios de Cambios de Categorías.pdf`, `Presentación cambios de categoria Enero 2026.pdf` | Requisitos para cambiar de categoría |
| `Mi PDI 2025.xlsx`, `PDI PER-25.pdf` | Plantilla del PDI, FODA y rueda de la vida (base de los formularios) |

> `Mi PDI 2025.xlsx` solo debe contener la plantilla y el ejemplo: se quitaron las hojas con evaluaciones de personas reales. No agregues a esta carpeta archivos con datos personales: todo lo que esté aquí se indexa y puede citarse en las respuestas.

`scripts/generar_base_conocimiento_demo.py` genera, si se necesita, 4 archivos **sintéticos** (Word, PowerPoint, Excel y PDF) para probar la ingesta sin documentos reales. Las pruebas automáticas crean sus propios archivos y no dependen de esta carpeta.

### 5.2 Extracción de texto (propuesta)

Para el piloto se usan librerías abiertas, ligeras y sin servicios externos. Cada una respeta la estructura del documento para que cada fragmento pueda citar su ubicación:

| Formato | Librería | Unidad de sección | Qué se extrae |
|---|---|---|---|
| PDF (`.pdf`) | `pypdf` | Página | Texto de cada página |
| Word (`.docx`) | `python-docx` | Título (Heading) | Párrafos agrupados bajo cada título; tablas como «encabezado: valor» |
| PowerPoint (`.pptx`) | `python-pptx` | Diapositiva | Título, cuadros de texto, tablas y notas del orador |
| Excel (`.xlsx`) | `openpyxl` | Hoja | Cada fila como «Encabezado: valor; Encabezado: valor» (la primera fila con 2 o más celdas es el encabezado) |

**Limitaciones y evolución propuesta**

- Los formatos antiguos `.doc`, `.ppt` y `.xls` **no se procesan**: se marcan con error y se deben guardar como `.docx`, `.pptx` o `.xlsx`.
- Los **PDF escaneados** (imágenes) no tienen texto: el sistema los marca con error.
- Si la base real tiene PDF escaneados o tablas complejas, se propone reemplazar el extractor de PDF por **[Docling](https://github.com/docling-project/docling)** (código abierto de IBM Research), que hace OCR y reconoce la estructura de tablas. Solo cambia `backend/app/ingesta/extractores.py`. Es más pesado (requiere PyTorch), por eso no se usa en el piloto.

### 5.3 División en fragmentos (propuesta)

Estrategia **estructural + recursiva** ([`ingesta/fragmentador.py`](backend/app/ingesta/fragmentador.py)):

1. Se respeta la sección (página, título, diapositiva u hoja): nunca se mezclan dos secciones en un fragmento.
2. Dentro de la sección se agrupan párrafos hasta **1 000 caracteres** (≈ 250 tokens).
3. Cada fragmento repite los últimos **150 caracteres** del anterior (solape) para no cortar ideas.
4. Un párrafo más largo que el límite se corta por oraciones y, si hace falta, por palabras.
5. Para calcular el embedding se antepone «nombre del documento - ubicación» al texto, lo que mejora la búsqueda.

Por qué estos valores: los documentos de RR. HH. tienen ideas cortas (una competencia, un nivel, un curso). Fragmentos de ~250 tokens dan precisión sin perder contexto, y 6 fragmentos caben de sobra en el prompt. Se ajustan con `FRAGMENTO_TAMANO` y `FRAGMENTO_SOLAPE`.

### 5.4 Modelo de embeddings (propuesta)

| | Propuesta para el piloto |
|---|---|
| **Modelo** | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| **Ejecución** | Local, en CPU, con `fastembed` (ONNX). Sin GPU. |
| **Dimensiones** | 384 |
| **Tamaño** | ~220 MB (se descarga una vez desde Hugging Face y queda en caché) |
| **Idiomas** | Multilingüe, buen desempeño en español |
| **Por qué** | Los textos de la base **no salen de la infraestructura** para calcular vectores, no requiere credenciales y es suficiente para cientos o miles de fragmentos. |

Alternativas (cambiar `EMBEDDINGS_PROVEEDOR`, `EMBEDDINGS_MODELO` y `EMBEDDINGS_DIMENSION`, ajustar la columna `vector(...)` y volver a sincronizar):

| Opción | Dimensiones | Cuándo usarla |
|---|---|---|
| `intfloat/multilingual-e5-large` (local) | 1024 | Si la base crece mucho y se necesita más precisión (2,2 GB, más lento) |
| Embeddings de ICA (`EMBEDDINGS_PROVEEDOR=ica`) | Según el modelo | Si IBM confirma un endpoint `/embeddings` aprobado para el proyecto |
| `ninguno` | — | Solo búsqueda de texto completo (sin vectores) |

### 5.5 Dónde se guardan los embeddings

En **PostgreSQL con la extensión pgvector**, en la misma base de la aplicación:

| Tabla | Columna | Índice | Uso |
|---|---|---|---|
| `fragmentos_rag` | `embedding vector(384)` | HNSW con distancia coseno | Búsqueda semántica |
| `fragmentos_rag` | `busqueda tsvector` (generada en español) | GIN | Búsqueda por palabras |
| `documentos_conocimiento` | metadatos (nombre, ruta, enlace de Drive, versión, estado) | — | Citas y sincronización incremental |

Se descartó una base vectorial separada (Pinecone, Milvus, etc.) porque el volumen del piloto es pequeño y así se mantienen un solo respaldo, transacciones y consultas cruzadas con la auditoría.

### 5.6 Búsqueda híbrida

[`services/rag.py`](backend/app/services/rag.py) hace dos búsquedas y las combina con **Reciprocal Rank Fusion** (puntaje = Σ 1 / (60 + posición)):

- **Semántica (pgvector):** encuentra textos con el mismo significado aunque usen otras palabras.
- **Léxica (texto completo en español):** encuentra términos exactos como «Consultor Senior» o «rango A».

Si los embeddings fallan, sigue funcionando solo con la búsqueda léxica. Solo se consideran documentos activos.

### 5.7 Sincronización

- **Incremental:** compara el hash MD5 de Drive (o la fecha de cambio en archivos nativos de Google; en local, el hash SHA-256) y solo procesa archivos nuevos o modificados. Los borrados en Google Drive se desactivan, igual que los documentos de otra fuente (solo una fuente alimenta el RAG a la vez).
- **Cómo lanzarla:** botón «Sincronizar ahora» en *Base de conocimiento* (admin), o `python -m app.ingesta` (programable con cron).
- **Trazabilidad:** cada ejecución queda en `sincronizaciones_conocimiento`, y cada archivo con error muestra el motivo en pantalla.

## 6. Agentes de IA, ICA y modo demo

| Agente | Operación | Usa RAG | Devuelve |
|---|---|---|---|
| `agente_plan` | `generar_plan` | Sí (6 fragmentos) | JSON: `ruta`, `resumen`, `posicion_actual`, `posicion_futura`, `foda`, `competencias_requeridas` (nivel actual y requerido), `pdi`, `acciones`, `cronograma` |
| `agente_feedback` | `replantear_plan` | No | JSON: `sugerencia`, `cambios`, `acciones`, `cronograma` |
| `agente_evaluacion` | `evaluar_logros` | Sí (4 fragmentos del diccionario) | JSON: `puntajes` (1–5 por competencia) y `justificacion` |
| `agente_commit` | `registrar_commit` | No | JSON: `evidencias` (competencia y resumen) y `respuesta` |
| `agente_release` | `generar_release` | No | JSON: `autoevaluacion`, `oportunidad`, `frase_tarjeta`, `brief` |
| `agente_seguimiento` | `seguimiento_diario` / `seguimiento_respuesta` | Sí en respuestas (3 fragmentos) | Mensaje del bot (recibe las metas de hoy) |

**ICA.** El cliente ([`services/ica_client.py`](backend/app/services/ica_client.py)) usa el formato compatible con OpenAI: `POST {ICA_BASE_URL}/chat/completions` con `Authorization: Bearer`, y lee `choices[0].message.content` y `usage` (tokens). Contrato **verificado el 16/12/2026** con la documentación de ICA (Developer APIs) y una llamada real. Particularidad: aunque se pida `stream: false`, ICA puede devolver en `content` el flujo completo (`data: {…}data: {…}`); el cliente lo une y toma los tokens del último fragmento.

**Proveedor:** si ICA está configurada se usa siempre. Si no y `MODO_DEMO=true`, se usan respuestas simuladas marcadas con «[Modo demo]» ([`services/demo.py`](backend/app/services/demo.py)), con la misma forma JSON que pide cada agente. Si no, la API responde `503`.

**Validación:** si la respuesta del agente no tiene la forma esperada (por ejemplo, un plan sin `acciones` o puntajes fuera de 1–5 o de competencias que no están en el diccionario), la interacción queda con `estado = respuesta_invalida` y la API responde con error, sin guardar datos a medias.

**Versión de prompts:** cada interacción guarda `VERSION_PROMPTS`. Al cambiar las instrucciones de un agente, sube esta versión para comparar resultados antes y después.

## 7. Modelo de datos de interacciones y auditoría

```mermaid
erDiagram
    usuarios ||--o{ sesiones : inicia
    sesiones ||--o{ interacciones_agente : contiene
    sesiones ||--o{ eventos_uso : registra
    usuarios ||--o{ interacciones_agente : recibe
    interacciones_agente ||--o{ valoraciones_interaccion : "es valorada"
    interacciones_agente ||--o| planes : genera
    interacciones_agente ||--o| mensajes_seguimiento : genera
    documentos_conocimiento ||--o{ fragmentos_rag : "se divide en"
    fragmentos_rag }o--o{ interacciones_agente : "se usa en (fragmentos_usados)"

    sesiones {
        uuid id PK
        int usuario_id FK
        timestamp inicio
        timestamp ultimo_evento
        timestamp fin
        string motivo_fin
    }
    interacciones_agente {
        bigint id PK
        uuid sesion_id FK
        string agente
        string operacion
        string proveedor
        string modelo
        string version_prompt
        jsonb mensajes_entrada
        text respuesta
        jsonb fragmentos_usados
        int tokens_entrada
        int tokens_salida
        numeric costo_usd
        int latencia_ms
        string estado
    }
    valoraciones_interaccion {
        int id PK
        bigint interaccion_id FK
        bool util
        string comentario
    }
    eventos_uso {
        bigint id PK
        uuid sesion_id FK
        string evento
        jsonb detalle
    }
```

| Tabla | Qué guarda | Para qué sirve |
|---|---|---|
| `sesiones` | Del login al logout (o vencimiento). Sin IP. | Duración de sesión, usuarios activos, **costo por sesión** |
| `interacciones_agente` | Prompt completo, respuesta, fragmentos RAG usados, modelo, versión del prompt, tokens, costo, latencia, estado y error | **Log de auditoría** del agente y base de todos los KPIs del agente |
| `valoraciones_interaccion` | «Útil / no útil» + comentario, una por persona y respuesta | Calidad percibida; detectar respuestas a mejorar |
| `eventos_uso` | Acciones en la herramienta: `login`, `crear_cuenta`, `aceptar_tc`, `guardar_formulario`, `generar_plan`, `ver_plan`, `registrar_iniciativa`, `abrir_seguimiento`, `actualizar_meta`, `enviar_mensaje`, `registrar_commit`, `ver_juego`, `ver_logros`, `evaluar_logros`, `registrar_feedback`, `ver_avance`, `generar_release`, `valorar_respuesta`, `sincronizar_conocimiento`, `ver_reporte`, `ver_colaboradores`, `logout` | KPIs de uso y embudo de adopción |

Tablas de negocio de BlueGrow ([`sql/006_plan_seguimiento_logros.sql`](backend/sql/006_plan_seguimiento_logros.sql)):

| Tabla | Qué guarda |
|---|---|
| `formularios_plan` | Respuestas del PDI y del FODA (una fila por usuario) |
| `compromisos_diarios` | Metas del día: descripción, estado (`pendiente`, `logrado`, `no_logrado`, `mas_tiempo`) y comentario |
| `evaluaciones_agente` | Puntajes del agente, comparación con el jefe y veredicto (`avanzaste`, `no_avanzaste`, `sin_referencia`) |
| `feedbacks.calificacion` | Letra A–E de la calificación del jefe (columna nueva) |

**Auditoría inmutable.** Un trigger de PostgreSQL rechaza todo `UPDATE` o `DELETE` sobre `interacciones_agente` y `eventos_uso`. Una eliminación por derecho de cancelación (Ley 29733) la ejecuta el DBA con aprobación documentada, desactivando el trigger de forma temporal y dejando constancia.

**Vistas para explotar la data** ([`sql/002_vistas_analitica.sql`](backend/sql/002_vistas_analitica.sql)), listas para Power BI, Looker Studio o Excel:

| Vista | Grano | Contenido |
|---|---|---|
| `v_costo_por_sesion` | Sesión | Usuario, duración, interacciones, tokens, costo |
| `v_costo_por_usuario` | Usuario | Sesiones, interacciones, tokens, costo total y por sesión |
| `v_kpi_agente_diario` | Día × agente | Éxito, errores, latencia media y p95, tokens, costo, valoraciones |
| `v_uso_diario` | Día | Usuarios activos, sesiones, planes, feedbacks, mensajes al bot |
| `v_dataset_mejora_agente` | Interacción | Prompt, respuesta, fuentes, resultado y valoración, **sin nombre ni correo** |

**Cómo usar la data para mejorar el agente**

1. **Respuestas mal valoradas:** filtrar `v_dataset_mejora_agente` por `util = false` y revisar prompt, fragmentos y respuesta.
2. **Comparar versiones de prompts:** agrupar por `version_prompt` la tasa de éxito, la valoración positiva y el costo.
3. **Huecos en la base de conocimiento:** respuestas con `num_fragmentos = 0` o mal valoradas sobre un tema indican documentos que faltan en Google Drive.
4. **Conjunto de evaluación:** las interacciones bien valoradas sirven como casos de prueba de regresión al cambiar modelo o prompts.
5. **Costo:** identificar operaciones o usuarios con más tokens y ajustar el contexto enviado.

## 8. Reporte de seguimiento y KPIs

Pantalla **Reporte del agente** (solo admin). Filtro por periodo (por defecto, últimos 30 días) y descarga del costo por sesión en CSV. La pantalla **Colaboradores** complementa el reporte con el avance de cada persona (ver sección 0).

### KPIs del agente

| KPI | Cálculo |
|---|---|
| Interacciones | Llamadas al agente en el periodo |
| Tasa de éxito / de error | `estado = ok` / `estado = error` ÷ interacciones |
| Respuestas inválidas | `estado = respuesta_invalida` (por ejemplo, plan sin JSON válido) |
| Latencia media y p95 | Promedio y percentil 95 de `latencia_ms` |
| Valoración positiva | Respuestas valoradas «útil» ÷ respuestas valoradas |
| Tasa de valoración | Respuestas valoradas ÷ interacciones |
| Planes con contexto RAG | Planes generados con al menos un fragmento ÷ planes |
| Detalle por agente | Lo anterior + tokens medios y costo por agente; últimos errores |

### KPIs de uso de la herramienta

| KPI | Cálculo |
|---|---|
| Adopción | Colaboradores con cuenta ÷ colaboradores autorizados |
| Usuarios activos | Usuarios con al menos una sesión en el periodo |
| Sesiones y sesiones por usuario activo | Sesiones iniciadas; sesiones ÷ usuarios activos |
| Duración media de sesión | Promedio de (fin o último evento − inicio) |
| Planes generados, feedbacks, mensajes al bot, aperturas de seguimiento | Conteo de eventos |
| Usuarios activos por día | Gráfico diario (con vista de tabla) |

### Costos

| KPI | Cálculo |
|---|---|
| Costo de una interacción | `tokens_entrada × COSTO_ENTRADA_USD_1M / 1 000 000 + tokens_salida × COSTO_SALIDA_USD_1M / 1 000 000` |
| Costo total | Suma de las interacciones del periodo |
| Costo por sesión de cada usuario | Suma de las interacciones de la sesión (`v_costo_por_sesion`) |
| Costo medio por sesión / por usuario / por interacción | Costo total ÷ sesiones / usuarios con sesión / interacciones |
| Tokens estimados | % de interacciones donde el proveedor no informó tokens (se estiman con 1 token ≈ 4 caracteres) |

> La tarifa por defecto (US$ 3 entrada / US$ 15 salida por millón de tokens) es **provisional**. Reemplázala por la tarifa interna de ICA. En modo demo los tokens son estimados.

## 9. Estructura del repositorio

```
bluegrow-plan-carrera/
├── docker-compose.yml          # Base de datos (pgvector), backend y frontend
├── .env.example                # Plantilla de configuración (copiar a .env)
├── base_conocimiento_demo/     # Documentos de carrera, competencias y PDI (fuente local del RAG)
├── scripts/
│   └── generar_base_conocimiento_demo.py
├── backend/                    # Dockerfile y railway.json
│   ├── app/
│   │   ├── main.py, migrar.py, config.py, db.py, models.py, schemas.py, deps.py
│   │   ├── routers/            # auth, registro, plan, seguimiento, commit, logros, feedback, release, valoraciones, admin
│   │   ├── services/
│   │   │   ├── agente.py       # Ejecución auditada de agentes (tokens, costo, latencia)
│   │   │   ├── ica_client.py   # Cliente de ICA (formato OpenAI)
│   │   │   ├── llm.py, demo.py # Elección de proveedor y modo demo
│   │   │   ├── rag.py          # Búsqueda híbrida (pgvector + texto completo)
│   │   │   ├── embeddings.py   # Embeddings locales (fastembed) o ICA
│   │   │   ├── reportes.py     # KPIs del agente, de uso y de costos
│   │   │   ├── telemetria.py   # Sesiones y eventos de uso
│   │   │   ├── carrera.py      # Cronograma, metas del día, línea de tiempo, comparación de evaluaciones
│   │   │   ├── competencias.py # Diccionario de Competencias 2026
│   │   │   ├── juego.py        # XP, racha y competencias completas
│   │   │   └── auth.py, estimador.py, reloj.py
│   │   └── ingesta/
│   │       ├── fuentes.py      # Google Drive y carpeta local
│   │       ├── extractores.py  # PDF, Word, PowerPoint, Excel
│   │       ├── fragmentador.py # División en fragmentos
│   │       ├── sincronizador.py
│   │       └── __main__.py     # python -m app.ingesta
│   ├── sql/
│   │   ├── 001_schema.sql          # Tablas, índices y triggers de auditoría
│   │   ├── 002_vistas_analitica.sql# Vistas para reporte y BI
│   │   ├── 003_datos_demo.sql      # Usuarios sintéticos (incluye un admin)
│   │   ├── 004_commit.sql, 005_demo_commit.sql
│   │   ├── 006_plan_seguimiento_logros.sql # Formularios, metas diarias, evaluaciones
│   │   └── 007_google_drive.sql          # Fuente del RAG: Google Drive
│   └── tests/
├── frontend/                   # Dockerfile, nginx.conf.template y railway.json
│   ├── public/marca/           # Mascota, logo y favicon de BlueGrow
│   └── src/
│       ├── App.jsx, api.js, styles.css
│       ├── components/         # ui.jsx (piezas del diseño), Valoracion.jsx
│       └── pages/              # Acceso, Terminos, MiRepo, Plan, Seguimiento, Logros, Feedback,
│                               # Colaboradores, Reporte, Conocimiento
└── docs/                       # DEPENDENCIAS.md, flujo_datos.drawio e img/ (captura de la app)
```

## 10. Instalación y ejecución paso a paso

Comandos para **PowerShell en Windows**; se indica el equivalente en macOS/Linux cuando cambia.

### Opción A · Todo con Docker (recomendada para probar)

**Requisitos:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) abierto y conexión a internet (la primera sincronización descarga el modelo de embeddings, ~220 MB).

1. **Abrir una terminal en la carpeta del proyecto.**
   ```powershell
   cd "C:\ruta\a\bluegrow-plan-carrera"
   ```
2. **Crear el `.env`** (si no existe) y generar la clave de sesiones:
   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Pega el resultado en `SECRET_KEY=`. Deja `MODO_DEMO=true` y `FUENTE_CONOCIMIENTO=local` si no tienes credenciales de ICA ni de Google Drive.
3. **Levantar los servicios:**
   ```powershell
   docker compose up --build
   ```
   La base crea tablas, vistas, triggers y los usuarios de prueba. Espera a ver `Uvicorn running on http://0.0.0.0:8000`.
4. **Abrir** [http://localhost:8080](http://localhost:8080).
5. **Cargar la base de conocimiento.** Crea la cuenta de administrador (pestaña «Crear cuenta»), acepta los T&C, entra a **Base de conocimiento** y pulsa **Sincronizar ahora**. La primera vez tarda unos minutos por la descarga del modelo. Debe listar los documentos de `base_conocimiento_demo/` sin errores.

   | Rol | Matrícula | Correo |
   |---|---|---|
   | Administrador | `BT0900` | `admin.demo@ejemplo.com` |
   | Colaborador | `BT0001` | `ana.demo@ejemplo.com` |
   | Colaborador | `BT0002` | `luis.demo@ejemplo.com` |
   | Colaborador | `BT0003` | `maria.demo@ejemplo.com` |

   Contraseña: la que elijas (mínimo 8 caracteres).
6. **Probar como colaborador.** Sal y crea la cuenta `BT0001`. En **Plan de carrera** completa el PDI y el FODA y genera el plan (verás acciones, cronograma y fuentes). En **Commit y seguimiento** acepta las notificaciones, marca las metas del día y registra una iniciativa. Registra un **Feedback** con comentarios y revisa cómo cambia el plan. En **Mis logros** pulsa *Generar evaluación*.
7. **Ver los reportes.** Vuelve a entrar como administrador y abre **Colaboradores** y **Reporte del agente**.
8. **Detener:**
   ```powershell
   docker compose down        # conserva los datos
   docker compose down -v     # BORRA la base y el modelo descargado
   ```

| Servicio | URL |
|---|---|
| Aplicación | http://localhost:8080 |
| API y documentación interactiva | http://localhost:8000/docs |
| Estado del backend | http://localhost:8000/healthz |

### Opción B · Desarrollo local

**Requisitos:** Python 3.11+, Node.js 20+ ([descarga](https://nodejs.org/)), Docker Desktop (solo para la base) o un PostgreSQL 16 con pgvector.

1. **Crear el `.env`** (paso 2 de la opción A).
2. **Levantar solo la base de datos:**
   ```powershell
   docker compose up -d db
   ```
3. **Crear el entorno virtual e instalar dependencias** (solo la primera vez):
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend\requirements.txt -r backend\requirements-dev.txt
   ```
   macOS/Linux: `python3.11 -m venv .venv && source .venv/bin/activate` y `pip install -r backend/requirements.txt -r backend/requirements-dev.txt`.
   > Si PowerShell bloquea `Activate.ps1`: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
4. **Arrancar el backend:**
   ```powershell
   cd backend
   uvicorn app.main:app --reload --port 8000
   ```
5. **Sincronizar la base de conocimiento** (otra terminal, con el entorno activado, desde `backend/`):
   ```powershell
   python -m app.ingesta
   ```
6. **Arrancar el frontend** (otra terminal):
   ```powershell
   cd frontend
   npm install       # solo la primera vez
   npm run dev
   ```
7. **Abrir** [http://localhost:5173](http://localhost:5173) y seguir los pasos 5 a 7 de la opción A.

### Conectar ICA

1. Generar la clave en ICA: **Settings → API Keys → Generate ICA API Key**. La clave va solo en `.env` (está en `.gitignore`): nunca en el repositorio, en un chat ni en una captura.
2. En `.env`:
   ```
   ICA_BASE_URL=https://api.servicesessentials.ibm.com/v1/chat-models
   ICA_API_KEY=<tu clave>
   ICA_MODELO=advantage_assist.advantage-assist
   MODO_DEMO=false
   ```
   La lista de modelos disponibles está en `GET {ICA_BASE_URL}/models`. Tarifa real en `COSTO_ENTRADA_USD_1M` y `COSTO_SALIDA_USD_1M` (hoy provisional).
3. Si el contrato difiere del formato OpenAI, ajusta solo [`services/ica_client.py`](backend/app/services/ica_client.py).
4. Reinicia el backend. Con ICA configurada, el modo demo deja de usarse y el Reporte del agente muestra `ica` como proveedor.

## 11. Conectar Google Drive

El backend lee la carpeta con una **cuenta de servicio** de Google Cloud, en modo solo lectura (`drive.readonly`). La cuenta solo ve lo que se comparte con ella.

1. **Crear la cuenta de servicio** (en [Google Cloud Console](https://console.cloud.google.com/), con un proyecto de la empresa):
   - *APIs y servicios → Biblioteca* → habilitar **Google Drive API**.
   - *IAM y administración → Cuentas de servicio* → crear una (por ejemplo, `bluegrow-drive`). No necesita roles del proyecto.
   - En la cuenta: *Claves → Agregar clave → JSON*. Se descarga un archivo: es un **secreto**, no lo subas al repositorio ni lo envíes por chat. Si la organización bloquea la creación de claves, la habilita TI.
2. **Compartir la carpeta** de Drive con el correo de la cuenta (`...@<proyecto>.iam.gserviceaccount.com`) como **Lector**. Si Google Workspace no permite compartir fuera del dominio, TI debe autorizar ese correo o agregarlo a la unidad compartida.
3. **Completar `.env`:**
   ```ini
   FUENTE_CONOCIMIENTO=drive
   DRIVE_CARPETA=<id o enlace de la carpeta>
   GOOGLE_CREDENCIALES=<ruta del archivo JSON, o su contenido en una sola línea>
   ```
   Con Docker, pega el **contenido** en una sola línea: el contenedor no ve los archivos de tu equipo.
4. **Reiniciar el backend y sincronizar** desde *Base de conocimiento*. Si falla, el historial muestra el motivo y los documentos ya indexados se conservan.

Se leen las subcarpetas. Los documentos, hojas y presentaciones nativos de Google se exportan a Word, Excel y PowerPoint (límite de Google: 10 MB por exportación). Los accesos directos se ignoran. Los documentos que salgan de la carpeta, y los de la carpeta local, se retiran del RAG: solo una fuente lo alimenta a la vez.

## 12. Variables de entorno

Plantilla completa y comentada: [`.env.example`](.env.example). **Nunca subas `.env` al repositorio.**

| Grupo | Variables | Notas |
|---|---|---|
| Base de datos | `DATABASE_URL` | Docker Compose la reemplaza por la del contenedor |
| Primer arranque | `ADMIN_MATRICULA`, `ADMIN_EMAIL`, `ADMIN_NOMBRE`, `DATOS_DEMO` | `DATOS_DEMO=false` en un servidor |
| Sesiones | `SECRET_KEY` (obligatoria, ≥ 32 caracteres), `DURACION_SESION_HORAS`, `DOMINIO_PERMITIDO` | |
| ICA | `ICA_BASE_URL`, `ICA_API_KEY`, `ICA_MODELO`, `ICA_RUTA_CHAT`, `ICA_TEMPERATURA`, `ICA_MAX_TOKENS` | Obligatorias en producción |
| Costos | `COSTO_ENTRADA_USD_1M`, `COSTO_SALIDA_USD_1M` | Tarifa provisional |
| Modo demo | `MODO_DEMO` | `false` en producción |
| Base de conocimiento | `FUENTE_CONOCIMIENTO`, `CARPETA_CONOCIMIENTO_LOCAL`, `DRIVE_CARPETA`, `GOOGLE_CREDENCIALES` | Ver secciones 5 y 11 |
| Fragmentos | `FRAGMENTO_TAMANO`, `FRAGMENTO_SOLAPE` | 1000 / 150 caracteres |
| Embeddings | `EMBEDDINGS_PROVEEDOR`, `EMBEDDINGS_MODELO`, `EMBEDDINGS_DIMENSION`, `EMBEDDINGS_CACHE` | La dimensión debe coincidir con `vector(384)` |
| Recordatorios | `RECORDATORIO_INICIO`, `RECORDATORIO_CIERRE`, `RECORDATORIO_ULTIMO` | `09:00`, `17:30`, `20:30` (hora local, formato HH:MM) |
| Otros | `ZONA_HORARIA`, `CORS_ORIGINS`, `VERSION_TC`, `VERSION_PROMPTS` (hoy `2026.12.2`), `UMBRAL_A`, `UMBRAL_B`, `VITE_API_URL` | |

## 13. Pruebas

```powershell
cd backend
pytest
```

Cubren: estimador, contraseñas y tokens, cliente de ICA (simulado), cálculo de costos, fusión de rankings del RAG, extracción de los cuatro formatos con archivos que genera la propia prueba, fragmentación, fuente local, **Google Drive con la API simulada**, los límites de los puntajes de feedback, la respuesta en flujo de ICA, las reglas del juego, el cronograma y las metas diarias, la línea de tiempo y la comparación de evaluaciones, el recorrido de Commit (commit → juego → release) y el recorrido completo de BlueGrow por la API (formulario → plan → metas → iniciativa → feedback con replanteo → logros y evaluación → reporte de colaboradores → auditoría) en modo demo con SQLite en memoria. No necesitan PostgreSQL, ICA ni Google Drive.

## 14. Referencia de la API

Documentación interactiva en http://localhost:8000/docs. Salvo crear cuenta, login y salud, todos requieren `Authorization: Bearer <token>`.

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/api/auth/crear-cuenta` | Público | Crea la cuenta y abre sesión |
| POST | `/api/auth/login` | Público | Abre sesión |
| POST | `/api/auth/logout` | Sesión | Cierra la sesión (el token deja de servir) |
| GET | `/api/auth/perfil` | Sesión | Datos, rol y estado de T&C |
| POST | `/api/registro/aceptar-tc` | Sesión | Acepta los T&C vigentes |
| GET | `/api/plan/formulario` | T&C | Formularios PDI y FODA guardados, competencias y niveles |
| POST | `/api/plan/formulario` | T&C | Guarda PDI y FODA |
| POST | `/api/plan/generar` | T&C | Genera un plan con RAG a partir del formulario |
| GET | `/api/plan/actual` | T&C | Plan activo |
| GET | `/api/plan/avance` | T&C | Avance del plan y posición actual / futura |
| POST | `/api/plan/iniciativa` | T&C | Agrega una iniciativa propia al plan |
| GET | `/api/seguimiento/hoy` | T&C | Metas del día, pendientes y horas de recordatorio |
| POST | `/api/seguimiento/metas/{id}` | T&C | Marca una meta de hoy: `logrado`, `no_logrado` o `mas_tiempo` |
| GET | `/api/seguimiento` | T&C | Conversación; genera el mensaje del día si falta |
| POST | `/api/seguimiento/mensaje` | T&C | Pregunta al bot |
| POST | `/api/commit` · GET `/api/commit` | T&C | Registra el commit semanal · lista evidencias |
| GET | `/api/juego` | T&C | Semanas, racha, XP y competencias |
| GET | `/api/logros` | T&C | Línea de tiempo, hitos, última calificación y última evaluación |
| POST | `/api/logros/evaluar` | T&C | Evaluación del agente y veredicto |
| POST | `/api/feedback` | T&C | Registra calificación y comentarios; replantea el plan |
| GET | `/api/feedback` | T&C | Histórico de feedback |
| GET | `/api/avance` | T&C | Histórico de estimados |
| POST | `/api/release` | T&C | Borrador de autoevaluación (sin pestaña) |
| POST | `/api/agente/valorar` | T&C | Valora una respuesta propia del agente |
| GET | `/api/admin/colaboradores` | Admin | Avance, posiciones, calificación y logros por colaborador |
| GET | `/api/admin/reporte?desde=&hasta=` | Admin | KPIs del agente, de uso y de costos |
| GET | `/api/admin/reporte/costos-por-sesion.csv` | Admin | Costo por sesión en CSV |
| GET | `/api/admin/conocimiento` | Admin | Configuración, documentos y sincronizaciones |
| POST | `/api/admin/conocimiento/sincronizar` | Admin | Sincroniza la base de conocimiento |
| GET | `/healthz` | Público | Estado del servicio |

## 15. Despliegue en Railway

La app está publicada en **[frontend-production-5b3b2231.up.railway.app](https://frontend-production-5b3b2231.up.railway.app)**. El proyecto `bluegrow` de [Railway](https://railway.com) tiene tres servicios: `db`, `backend` y `frontend` (ver [diagrama](#32-despliegue-en-railway)). `backend/` y `frontend/` tienen cada uno su `Dockerfile` y su `railway.json`.

> **No se crean los usuarios de demostración.** Sus matrículas están en este repositorio público y cualquiera podría registrarse como administrador. Deja `DATOS_DEMO=false` en un servidor.

### 15.1 Publicar una versión nueva

Subir a GitHub **no** actualiza Railway. Desde la raíz del repositorio:

```powershell
railway login                     # solo la primera vez
railway link                      # solo la primera vez: elegir el proyecto bluegrow
git push origin main
railway up ./backend --path-as-root --service backend
railway up ./frontend --path-as-root --service frontend
```

Ejecuta solo la línea del servicio que cambió. Cambiar una variable reinicia el servicio con el código ya publicado. Los scripts SQL nuevos se aplican al arrancar el backend.

Para volver a una versión anterior: en Railway, servicio → **Deployments** → menú del despliegue anterior → **Rollback**. Las migraciones de la base no se revierten.

### 15.2 Verificar el despliegue

1. `https://backend-production-8a4e4379.up.railway.app/healthz` responde `"estado":"ok"`.
2. `railway logs --service backend` muestra `SQL aplicado: …` y `Application startup complete`.
3. La app abre y permite ingresar. En **Base de conocimiento**, la última sincronización aparece como *Correcta*.

### 15.3 Crear el proyecto desde cero

1. **CLI y proyecto:**
   ```powershell
   npm install -g @railway/cli
   railway login
   railway init --name bluegrow
   ```
2. **Servicio `db`**, con la imagen `pgvector/pgvector:pg16` y sin dominio público:
   ```powershell
   railway add --service db --image pgvector/pgvector:pg16
   ```
   | Variable | Valor |
   |---|---|
   | `POSTGRES_USER`, `POSTGRES_DB` | `bluegrow` |
   | `POSTGRES_PASSWORD` | Aleatoria, sin caracteres especiales |
   | `PGDATA` | `/var/lib/postgresql/data/pgdata` |
   | `TZ`, `PGTZ` | `America/Lima` |

   Agrega un volumen en `/var/lib/postgresql/data`. Sin él, los datos se pierden en cada despliegue.
3. **Servicio `backend`**, con un volumen en `/modelos` (guarda el modelo de embeddings):
   ```powershell
   railway add --service backend
   railway domain --service backend --port 8000
   ```
   | Variable | Valor |
   |---|---|
   | `DATABASE_URL` | `postgresql://${{db.POSTGRES_USER}}:${{db.POSTGRES_PASSWORD}}@${{db.RAILWAY_PRIVATE_DOMAIN}}:5432/${{db.POSTGRES_DB}}` |
   | `PORT` | `8000` |
   | `SECRET_KEY` | Nueva, de 48 caracteres o más |
   | `CORS_ORIGINS` | `https://${{frontend.RAILWAY_PUBLIC_DOMAIN}}` |
   | `ADMIN_MATRICULA`, `ADMIN_EMAIL`, `ADMIN_NOMBRE` | Primer administrador (matrícula difícil de adivinar) |
   | `FUENTE_CONOCIMIENTO` | `drive` |
   | `DRIVE_CARPETA`, `GOOGLE_CREDENCIALES` | Ver [Conectar Google Drive](#11-conectar-google-drive) |
   | `EMBEDDINGS_CACHE` | `/modelos` |
   | `DATOS_DEMO` | `false` |
   | `MODO_DEMO` | `true` mientras no haya credenciales de ICA; después `false` con `ICA_*` |

4. **Servicio `frontend`:**
   ```powershell
   railway add --service frontend
   railway domain --service frontend --port 8080
   ```
   | Variable | Valor |
   |---|---|
   | `PORT` | `8080` |
   | `VITE_API_URL` | `https://${{backend.RAILWAY_PUBLIC_DOMAIN}}` (se incrusta al compilar: si cambia, vuelve a desplegar) |

5. **Subir el código** con los dos comandos `railway up` de [15.1](#151-publicar-una-versión-nueva).
6. **Primer ingreso:** en la app, **Crear cuenta** con la matrícula y el correo del administrador. Hazlo enseguida, acepta los T&C y sincroniza la base de conocimiento.

Los volúmenes y las variables se crean en el panel de Railway o con `railway volume` y `railway variable set`. Guarda las claves fuera del repositorio; `.env.railway` está en `.gitignore`.

### 15.4 Autorizar colaboradores

RR. HH. los carga en la base; después cada persona crea su cuenta:

```sql
INSERT INTO colaboradores_autorizados (matricula, email, nombre, nivel, rol)
VALUES ('BT1234', 'nombre@empresa.com', 'Nombre Apellido', 'Consultor', 'colaborador');
```

### 15.5 Antes de usar datos reales

- `MODO_DEMO=false` con las credenciales de ICA, y `DOMINIO_PERMITIDO` con el dominio de la empresa.
- Carpeta oficial de la empresa en `DRIVE_CARPETA`.
- Copias de seguridad de `db-volume` y sincronización programada (`python -m app.ingesta`).
- Retención definida para los logs de auditoría.

## 16. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| «No se pudo conectar con el servidor» | Backend apagado | `docker compose logs backend` |
| `503 El agente de IA no está disponible` | ICA sin configurar y `MODO_DEMO=false` | Configura ICA o activa el modo demo en desarrollo |
| La sincronización tarda o falla la primera vez | Descarga del modelo de embeddings | Revisa la conexión a internet; el RAG sigue funcionando con búsqueda léxica si falla |
| Archivo con «Formato antiguo .ppt» | `.doc`, `.ppt` o `.xls` | Guárdalo como `.docx`, `.pptx` o `.xlsx` y vuelve a sincronizar |
| Archivo con «no contiene texto extraíble» | PDF escaneado | Usa un PDF con texto o incorpora OCR (Docling) |
| «Drive no encuentra la carpeta» | No está compartida con la cuenta de servicio | Compártela como Lector con el correo que muestra el mensaje |
| «Drive rechazó la lectura (403)» | Google Drive API sin habilitar u organización que bloquea el acceso | Habilita la API en Google Cloud o consulta a TI |
| El plan no cita fuentes | Base de conocimiento vacía | Sincroniza desde *Base de conocimiento* |
| Error de CORS | URL del frontend no permitida | Agrégala a `CORS_ORIGINS` |
| «Matrícula y correo no autorizados» en Railway | Los usuarios demo no existen en el servidor, o los datos no coinciden | Usa `ADMIN_MATRICULA` y `ADMIN_EMAIL`, o autoriza al colaborador (15.4) |
| Subí cambios a GitHub y la app no cambió | Railway no está conectado a GitHub | `railway up` del servicio que cambió (15.1) |
| Cambié un `.sql` y no se aplica | El backend los aplica al arrancar | `docker compose up -d --build backend` |
| Error `relation "formularios_plan" does not exist` o falta la columna `calificacion` | La base se creó antes de la versión BlueGrow | Reconstruye el backend (`docker compose up -d --build backend`): aplica los scripts al arrancar |
| No llegan los recordatorios | Permiso de notificaciones denegado o app cerrada | Permite las notificaciones del sitio; con la app cerrada no hay avisos (ver Pendientes) |

## 17. Pendientes antes de producción

- [ ] **ICA:** confirmar con IBM URL base, modelo, contrato de `chat/completions`, endpoint de embeddings, límites y **tarifa** (reemplazar la provisional).
- [ ] **Google Drive:** crear la cuenta de servicio y compartirle la carpeta oficial como Lector.
- [ ] **Base de conocimiento:** confirmar que los documentos oficiales tienen texto (no escaneados) y formatos modernos; si no, incorporar Docling.
- [ ] **Agentes:** validar con RR. HH. las instrucciones de los agentes (plan, seguimiento, feedback, evaluación, commit) y el umbral de avance (0,25).
- [ ] **Recordatorios fuera de la app:** hoy son notificaciones del navegador con la app abierta; para correo o Teams se necesita un planificador en el backend.
- [ ] **Legal:** texto de T&C, base legal, inscripción del banco de datos ante la ANPD (Ley 29733), **retención de los logs de auditoría** y procedimiento de cancelación.
- [ ] **Evaluación:** validar la fórmula y los umbrales A/B/C del estimado.
- [ ] **Seguridad:** recuperación de contraseña, límite de intentos de login, HTTPS y copias de seguridad.

## 18. Seguridad y privacidad

- Solo matrículas autorizadas por RR. HH.; contraseñas con PBKDF2-SHA256 (600 000 iteraciones).
- Tokens JWT de 8 horas ligados a una sesión; el logout invalida el token.
- Roles: las pantallas y endpoints de administración exigen `rol = admin`.
- Cada colaborador solo ve y valora sus propias respuestas.
- Google Drive se lee con permiso mínimo (`drive.readonly`, solo lo compartido con la cuenta de servicio).
- Los embeddings se calculan localmente: el texto de la base no sale de la infraestructura para indexarse.
- Logs de auditoría inmutables (trigger) y vista de análisis sin nombre ni correo.
- Las respuestas del agente se muestran como texto plano (nunca como HTML).
- Secretos solo en variables de entorno; el repositorio no contiene credenciales.
- Usuarios sintéticos en desarrollo y pruebas; la base de conocimiento no debe contener evaluaciones ni datos personales de colaboradores.
- La evaluación del agente y los puntos del juego no son calificaciones oficiales y no se comparten con el jefe.
