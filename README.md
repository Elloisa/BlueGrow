# Commit · Agente de crecimiento Bluetaber (equipo BlueGrow)

> **Hackathon LATAM GenAI 2026.** *Tu carrera merece control de versiones.* Cada semana el colaborador le cuenta al agente qué logró («commit»); el agente, sobre **ICA**, lo ordena por competencia, le dice qué le falta para su siguiente nivel según el plan de carrera y, al cierre del semestre, arma el borrador de su autoevaluación («release»). Ver [Commit: registro semanal, juego y release](#0-commit-registro-semanal-juego-y-release).


Aplicación web piloto que usa agentes de IA para acompañar a cada **Bluetaber** en su desarrollo profesional. El agente propone planes de carrera basados en la **base de conocimiento oficial** (archivos PowerPoint, PDF, Excel y Word en SharePoint), hace seguimiento diario dentro de la web y deja trazabilidad completa para auditoría, KPIs y costos.

> **Estado:** piloto en desarrollo (300 colaboradores). La base de conocimiento incluida es **sintética** (contenido ficticio). Las piezas provisionales están marcadas con `TODO` y listadas en [Pendientes](#17-pendientes-antes-de-producción).

## Contenido

0. [Commit: registro semanal, juego y release](#0-commit-registro-semanal-juego-y-release)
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
11. [Conectar SharePoint](#11-conectar-sharepoint)
12. [Variables de entorno](#12-variables-de-entorno)
13. [Pruebas](#13-pruebas)
14. [Referencia de la API](#14-referencia-de-la-api)
15. [Despliegue en un servidor](#15-despliegue-en-un-servidor)
16. [Solución de problemas](#16-solución-de-problemas)
17. [Pendientes antes de producción](#17-pendientes-antes-de-producción)
18. [Seguridad y privacidad](#18-seguridad-y-privacidad)

---

## 0. Commit: registro semanal, juego y release

| Pantalla | Qué hace | API |
|---|---|---|
| **Mi repo** | El semestre de un vistazo: 26 semanas, racha, XP y competencias (3 evidencias completan una). | `GET /api/juego` |
| **Commit semanal** | El colaborador escribe su semana; `agente_commit` (ICA) la clasifica en hasta 3 logros por competencia, sin datos del cliente. | `POST /api/commit`, `GET /api/commit` |
| **Plan de carrera** | Plan con RAG sobre la base de conocimiento oficial (ya existente). | `POST /api/plan/generar` |
| **Release** | `agente_release` (ICA) redacta el borrador de autoevaluación solo con las evidencias registradas, una frase para la tarjeta y un brief para el one to one. | `POST /api/release` |
| **Reporte del agente** (admin) | Auditoría: cada llamada a ICA con operación, proveedor, tokens, costo y valoración. | `GET /api/admin/reporte` |

**Reglas del juego** ([`services/juego.py`](backend/app/services/juego.py)): +20 XP por semana con commit, +20 XP por competencia completa, las vacaciones (tabla `pausas`) no rompen la racha y la meta de equipo solo muestra conteos agregados. No hay ranking individual.

**Política de Uso de IA de Bluetab:** los puntos y la racha no se usan para evaluar desempeño; el release no asigna notas ni rangos y no se envía a nadie: el colaborador lo revisa y decide (punto 7 y aprobación humana). Todos los datos de la demo son ficticios.

**Demo (usuaria sintética Valeria):**

1. Crear la cuenta en la pantalla de acceso: matrícula `BT0004`, correo `valeria.demo@ejemplo.com`.
2. Cargar su semestre de ejemplo (14 commits, 23 evidencias, racha 5): `docker compose exec backend python -m app.demo_semestre valeria.demo@ejemplo.com` (o, en local, desde `backend/`: `python -m app.demo_semestre valeria.demo@ejemplo.com`). Las fechas son relativas al día en que se ejecuta; con `--forzar` se vuelve a cargar.
3. Recorrido: **Mi repo** → **Commit semanal** («Esta semana guié a un compañero nuevo durante todo el sprint»: completa Liderazgo, 3 de 3) → **Release** → con el usuario admin, **Reporte del agente**.

Si la base ya existía antes de esta versión, aplicar a mano `backend/sql/004_commit.sql` y `005_demo_commit.sql`.

**Ciudad del semestre (opcional):** `frontend/public/ciudad/<nombre>.webp` es una imagen pre-renderizada con Blender a partir de datos sintéticos. No interviene en ninguna respuesta; si se borra la carpeta, la pantalla de Release funciona igual.

**Herramientas de desarrollo declaradas:** parte del código y de las pruebas se escribió con asistencia de IA (Claude) y fue revisado por el equipo. El motor de la solución en ejecución es ICA.

## 1. Qué hace la aplicación

| Función | Descripción |
|---|---|
| **Acceso seguro** | Cuenta propia con matrícula, correo y contraseña. Solo pueden registrarse las matrículas que RR. HH. cargó antes. |
| **Términos y condiciones** | Aceptación obligatoria con versión y fecha como evidencia. |
| **Plan de carrera** | El agente propone ruta (lateral o ascendente), PDI, FODA, competencias y acciones, usando fragmentos de la base de conocimiento. El plan **cita sus fuentes** (documento y diapositiva, página u hoja). |
| **Bot de seguimiento** | Chat dentro de la web. Cada día muestra las acciones del día y responde preguntas apoyándose en la base de conocimiento. |
| **Feedback y avance** | Puntajes por competencia, estimado A/B/C (no oficial), sugerencia del agente e histórico. |
| **Valoración de respuestas** | Cada respuesta del agente tiene botones «¿Te sirvió? Sí / No». Es la señal principal para mejorar el agente. |
| **Base de conocimiento** *(admin)* | Sincroniza los archivos de SharePoint: extrae el texto, lo divide en fragmentos, calcula embeddings y los indexa. |
| **Reporte del agente** *(admin)* | KPIs del agente, KPIs de uso, costo por sesión de cada usuario y exportación a CSV. |
| **Auditoría** | Cada llamada al agente queda registrada en la base de datos (prompt, respuesta, fuentes, tokens, costo, latencia, estado) y no se puede modificar ni borrar. |

> Los estimados de calificación son **no oficiales**. La calificación oficial la define la evaluación de desempeño.

## 2. Recorrido del colaborador

```mermaid
flowchart LR
    A[Crear cuenta] --> B[Aceptar T&C]
    B --> C[Generar plan<br/>con fuentes oficiales]
    C --> D[Seguimiento diario<br/>chat con el bot]
    D --> E[Registrar feedback]
    E --> F[Ver avance]
    F --> D
    C -.-> V[Valorar respuestas<br/>Sí / No]
    D -.-> V
```

El administrador además sincroniza la base de conocimiento y revisa el reporte del agente.

## 3. Arquitectura

```mermaid
flowchart LR
    U([Bluetaber / Admin<br/>navegador]) --> FE[Frontend<br/>React + nginx :8080]
    FE -->|JSON + JWT| BE[Backend FastAPI :8000]
    BE -->|SQL| DB[(PostgreSQL 16<br/>+ pgvector)]
    BE -->|HTTPS| ICA[ICA de IBM<br/>chat/completions]
    BE -.->|MODO_DEMO| DEMO[Respuestas simuladas]
    SP[(SharePoint<br/>PPT · PDF · Excel · Word)] -->|Microsoft Graph<br/>solo lectura| ING[Ingesta<br/>extracción · fragmentos · embeddings]
    ING --> DB
    BE --- ING
```

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| Frontend | React 18 + Vite, nginx | Pantallas del colaborador y del administrador. |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2 | API, autenticación, reglas de negocio, ejecución auditada de agentes, reportes. |
| Ingesta | `pypdf`, `python-docx`, `python-pptx`, `openpyxl`, `fastembed` | Lee SharePoint, extrae texto, fragmenta y calcula embeddings. |
| Base de datos | PostgreSQL 16 + pgvector | Datos de negocio, vectores del RAG, auditoría y analítica (vistas para BI). |
| Agentes | ICA de IBM (API compatible con OpenAI) | Generan planes, sugerencias y mensajes de seguimiento. |

**Decisiones de diseño**

- **Una sola base de datos.** Negocio, vectores, auditoría y analítica viven en PostgreSQL: un solo respaldo y consultas que cruzan todo (por ejemplo, costo por sesión).
- **La base de conocimiento no se sube a ICA.** El backend busca los fragmentos y los envía como contexto en cada llamada. Así no se depende de funciones de ICA no documentadas y cada respuesta cita sus fuentes.
- **Todo pasa por un punto auditado.** Ningún router llama al modelo directamente: usan `services/agente.py`, que mide, calcula el costo y registra cada interacción.
- **Sin Google ni tareas programadas obligatorias.** El seguimiento se genera al abrir la pantalla; la sincronización se lanza con un botón o con un comando que se puede programar con cron.

## 4. Flujo de datos

### 4.1 Ingesta de la base de conocimiento

```mermaid
sequenceDiagram
    actor A as Admin
    participant BE as Backend
    participant SP as SharePoint (Graph)
    participant DB as PostgreSQL
    A->>BE: POST /api/admin/conocimiento/sincronizar
    BE->>SP: token (Entra ID) + listar carpeta y subcarpetas
    SP-->>BE: archivos con eTag
    loop cada archivo nuevo o modificado
        BE->>SP: descargar contenido
        BE->>BE: extraer texto por sección → fragmentar → embeddings
        BE->>DB: documentos_conocimiento + fragmentos_rag (vector + tsvector)
    end
    BE->>DB: desactivar archivos borrados de SharePoint
    BE->>DB: sincronizaciones_conocimiento (resumen)
```

### 4.2 Generar el plan (con RAG y auditoría)

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend
    participant DB as PostgreSQL
    participant IA as ICA (o modo demo)
    FE->>BE: POST /api/plan/generar
    BE->>DB: búsqueda híbrida: vectores (pgvector) + texto completo
    DB-->>BE: 6 fragmentos más relevantes
    BE->>IA: agente_plan (nivel, ruta, contexto oficial)
    IA-->>BE: JSON del plan + tokens usados
    BE->>DB: interacciones_agente (prompt, respuesta, fragmentos, tokens, costo, latencia)
    BE->>DB: planes (con fuentes) + eventos_uso
    BE-->>FE: plan con fuentes citadas
```

### 4.3 Seguimiento diario, feedback y valoración

- **Seguimiento:** al abrir la pantalla, si no hay mensaje de hoy, el agente lo genera (uno por día, garantizado por un índice único). Las preguntas del colaborador se responden con su plan, su último estimado, la conversación reciente y 3 fragmentos de la base de conocimiento.
- **Feedback:** se guardan los puntajes, se calcula el estimado y el agente sugiere un ajuste.
- **Valoración:** «Sí / No» sobre cualquier respuesta crea o actualiza una fila en `valoraciones_interaccion`.

Cada uno de estos pasos registra su interacción en `interacciones_agente` y su evento en `eventos_uso`.

El diagrama editable está en [`docs/flujo_datos.drawio`](docs/flujo_datos.drawio) (se abre en [diagrams.net](https://app.diagrams.net)).

## 5. Base de conocimiento y RAG

### 5.1 De dónde sale la información

Los documentos oficiales (PowerPoint, PDF, Excel y Word) se descargan del site de origen y se **suben a una carpeta de SharePoint**. El backend lee esa carpeta con Microsoft Graph, en modo solo lectura.

| Entorno | Fuente | Configuración |
|---|---|---|
| Desarrollo (por defecto) | Carpeta local [`base_conocimiento_demo/`](base_conocimiento_demo/) con 4 archivos **sintéticos** | `FUENTE_CONOCIMIENTO=local` |
| Pruebas con SharePoint | Ruta de prueba `https://contoso.sharepoint.com/sites/BlueGrow-Demo` → biblioteca `Documentos` → carpeta `BaseConocimiento/PlanCarrera` | `FUENTE_CONOCIMIENTO=sharepoint` |
| Producción | Ruta oficial (reemplaza la de prueba en `.env`) | `SHAREPOINT_SITIO`, `SHAREPOINT_BIBLIOTECA`, `SHAREPOINT_CARPETA` |

Los archivos sintéticos se regeneran con `python scripts/generar_base_conocimiento_demo.py`. Contienen un diccionario de competencias (Word), el path de carrera (PowerPoint), la matriz de niveles y cursos (Excel) y una política de evaluación (PDF). **Todo su contenido es ficticio.**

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
| `documentos_conocimiento` | metadatos (nombre, ruta, URL de SharePoint, eTag, estado) | — | Citas y sincronización incremental |

Se descartó una base vectorial separada (Pinecone, Milvus, etc.) porque el volumen del piloto es pequeño y así se mantienen un solo respaldo, transacciones y consultas cruzadas con la auditoría.

### 5.6 Búsqueda híbrida

[`services/rag.py`](backend/app/services/rag.py) hace dos búsquedas y las combina con **Reciprocal Rank Fusion** (puntaje = Σ 1 / (60 + posición)):

- **Semántica (pgvector):** encuentra textos con el mismo significado aunque usen otras palabras.
- **Léxica (texto completo en español):** encuentra términos exactos como «Consultor Senior» o «rango A».

Si los embeddings fallan, sigue funcionando solo con la búsqueda léxica. Solo se consideran documentos activos.

### 5.7 Sincronización

- **Incremental:** compara el eTag de SharePoint (o el hash SHA-256 en local) y solo procesa archivos nuevos o modificados. Los borrados en SharePoint se desactivan, igual que los documentos de otra fuente (solo una fuente alimenta el RAG a la vez).
- **Cómo lanzarla:** botón «Sincronizar ahora» en *Base de conocimiento* (admin), o `python -m app.ingesta` (programable con cron).
- **Trazabilidad:** cada ejecución queda en `sincronizaciones_conocimiento`, y cada archivo con error muestra el motivo en pantalla.

## 6. Agentes de IA, ICA y modo demo

| Agente | Operación | Usa RAG | Devuelve |
|---|---|---|---|
| `agente_plan` | `generar_plan` | Sí (6 fragmentos) | JSON: `ruta`, `resumen`, `pdi`, `foda`, `competencias_requeridas`, `acciones` |
| `agente_feedback` | `sugerir_feedback` | No | Sugerencia de ajuste |
| `agente_commit` | `registrar_commit` | No | JSON: `evidencias` (competencia y resumen) y `respuesta` |
| `agente_release` | `generar_release` | No | JSON: `autoevaluacion`, `oportunidad`, `frase_tarjeta`, `brief` |
| `agente_seguimiento` | `seguimiento_diario` / `seguimiento_respuesta` | Sí en respuestas (3 fragmentos) | Mensaje del bot |

**ICA.** El cliente ([`services/ica_client.py`](backend/app/services/ica_client.py)) usa el formato compatible con OpenAI: `POST {ICA_BASE_URL}/chat/completions` con `Authorization: Bearer`, y lee `choices[0].message.content` y `usage` (tokens). Contrato **verificado el 16/12/2026** con la documentación de ICA (Developer APIs) y una llamada real. Particularidad: aunque se pida `stream: false`, ICA puede devolver en `content` el flujo completo (`data: {…}data: {…}`); el cliente lo une y toma los tokens del último fragmento.

**Proveedor:** si ICA está configurada se usa siempre. Si no y `MODO_DEMO=true`, se usan respuestas simuladas marcadas con «[Modo demo]». Si no, la API responde `503`.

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
| `eventos_uso` | Acciones en la herramienta: `login`, `crear_cuenta`, `aceptar_tc`, `generar_plan`, `ver_plan`, `registrar_feedback`, `ver_avance`, `abrir_seguimiento`, `enviar_mensaje`, `valorar_respuesta`, `sincronizar_conocimiento`, `ver_reporte`, `logout` | KPIs de uso y embudo de adopción |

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
3. **Huecos en la base de conocimiento:** respuestas con `num_fragmentos = 0` o mal valoradas sobre un tema indican documentos que faltan en SharePoint.
4. **Conjunto de evaluación:** las interacciones bien valoradas sirven como casos de prueba de regresión al cambiar modelo o prompts.
5. **Costo:** identificar operaciones o usuarios con más tokens y ajustar el contexto enviado.

## 8. Reporte de seguimiento y KPIs

Pantalla **Reporte del agente** (solo admin). Filtro por periodo (por defecto, últimos 30 días) y descarga del costo por sesión en CSV.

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
├── base_conocimiento_demo/     # 4 archivos SINTÉTICOS: .docx, .pptx, .xlsx, .pdf
├── scripts/
│   └── generar_base_conocimiento_demo.py
├── backend/
│   ├── app/
│   │   ├── main.py, config.py, db.py, models.py, schemas.py, deps.py
│   │   ├── routers/            # auth, registro, plan, feedback, seguimiento, valoraciones, admin
│   │   ├── services/
│   │   │   ├── agente.py       # Ejecución auditada de agentes (tokens, costo, latencia)
│   │   │   ├── ica_client.py   # Cliente de ICA (formato OpenAI)
│   │   │   ├── llm.py, demo.py # Elección de proveedor y modo demo
│   │   │   ├── rag.py          # Búsqueda híbrida (pgvector + texto completo)
│   │   │   ├── embeddings.py   # Embeddings locales (fastembed) o ICA
│   │   │   ├── reportes.py     # KPIs del agente, de uso y de costos
│   │   │   ├── telemetria.py   # Sesiones y eventos de uso
│   │   │   └── auth.py, estimador.py
│   │   └── ingesta/
│   │       ├── fuentes.py      # SharePoint (Microsoft Graph) y carpeta local
│   │       ├── extractores.py  # PDF, Word, PowerPoint, Excel
│   │       ├── fragmentador.py # División en fragmentos
│   │       ├── sincronizador.py
│   │       └── __main__.py     # python -m app.ingesta
│   ├── sql/
│   │   ├── 001_schema.sql          # Tablas, índices y triggers de auditoría
│   │   ├── 002_vistas_analitica.sql# Vistas para reporte y BI
│   │   └── 003_datos_demo.sql      # Usuarios sintéticos (incluye un admin)
│   └── tests/
├── frontend/src/
│   ├── App.jsx, api.js
│   ├── components/Valoracion.jsx
│   └── pages/                  # Acceso, Terminos, Seguimiento, Plan, Feedback, Avance, Reporte, Conocimiento
└── docs/                       # DEPENDENCIAS.md y flujo_datos.drawio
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
   Pega el resultado en `SECRET_KEY=`. Deja `MODO_DEMO=true` y `FUENTE_CONOCIMIENTO=local` si no tienes credenciales de ICA ni de SharePoint.
3. **Levantar los servicios:**
   ```powershell
   docker compose up --build
   ```
   La base crea tablas, vistas, triggers y los usuarios de prueba. Espera a ver `Uvicorn running on http://0.0.0.0:8000`.
4. **Abrir** [http://localhost:8080](http://localhost:8080).
5. **Cargar la base de conocimiento.** Crea la cuenta de administrador (pestaña «Crear cuenta»), acepta los T&C, entra a **Base de conocimiento** y pulsa **Sincronizar ahora**. La primera vez tarda unos minutos por la descarga del modelo. Debe mostrar 4 documentos y 15 fragmentos.

   | Rol | Matrícula | Correo |
   |---|---|---|
   | Administrador | `BT0900` | `admin.demo@ejemplo.com` |
   | Colaborador | `BT0001` | `ana.demo@ejemplo.com` |
   | Colaborador | `BT0002` | `luis.demo@ejemplo.com` |
   | Colaborador | `BT0003` | `maria.demo@ejemplo.com` |

   Contraseña: la que elijas (mínimo 8 caracteres).
6. **Probar como colaborador.** Sal, crea la cuenta `BT0001`, genera tu plan (verás las fuentes citadas), entra a Seguimiento, pregunta algo al bot y valora las respuestas.
7. **Ver el reporte.** Vuelve a entrar como administrador y abre **Reporte del agente**.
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

## 11. Conectar SharePoint

1. **Crear la carpeta y subir los archivos.** Para probar, usa la ruta de prueba (ver 5.1) y sube los archivos de `base_conocimiento_demo/`. **No subas archivos propios de la compañía en el piloto.**
2. **Registrar una aplicación en Microsoft Entra ID** (lo hace TI):
   - Permiso de aplicación de Microsoft Graph: **`Sites.Selected`** (con consentimiento de administrador).
   - Crear un secreto de cliente.
   - Otorgar a la aplicación permiso de **lectura** solo sobre el sitio de la base de conocimiento (`POST /sites/{site-id}/permissions` con rol `read`).
3. **Completar `.env`:**
   ```ini
   FUENTE_CONOCIMIENTO=sharepoint
   SHAREPOINT_TENANT_ID=<id del tenant>
   SHAREPOINT_CLIENT_ID=<id de la aplicación>
   SHAREPOINT_CLIENT_SECRET=<secreto>
   SHAREPOINT_SITIO=https://<empresa>.sharepoint.com/sites/<sitio>
   SHAREPOINT_BIBLIOTECA=Documentos
   SHAREPOINT_CARPETA=BaseConocimiento/PlanCarrera
   ```
   `SHAREPOINT_BIBLIOTECA` es el nombre de la biblioteca tal como aparece en SharePoint (en tenants en inglés suele ser `Documents` o `Shared Documents`). Se leen también las subcarpetas.
4. **Reiniciar el backend y sincronizar** desde *Base de conocimiento*. Si falla, el historial de sincronizaciones muestra el motivo (credenciales, permiso o ruta).
5. **Para pasar a la ruta oficial**, cambia solo `SHAREPOINT_SITIO`, `SHAREPOINT_BIBLIOTECA` y `SHAREPOINT_CARPETA` y vuelve a sincronizar. Los documentos que ya no estén en la ruta configurada, y los de la carpeta local sintética, se desactivan y sus fragmentos se borran: solo una fuente alimenta el RAG a la vez.

## 12. Variables de entorno

Plantilla completa y comentada: [`.env.example`](.env.example). **Nunca subas `.env` al repositorio.**

| Grupo | Variables | Notas |
|---|---|---|
| Base de datos | `DATABASE_URL` | Docker Compose la reemplaza por la del contenedor |
| Sesiones | `SECRET_KEY` (obligatoria, ≥ 32 caracteres), `DURACION_SESION_HORAS`, `DOMINIO_PERMITIDO` | |
| ICA | `ICA_BASE_URL`, `ICA_API_KEY`, `ICA_MODELO`, `ICA_RUTA_CHAT`, `ICA_TEMPERATURA`, `ICA_MAX_TOKENS` | Obligatorias en producción |
| Costos | `COSTO_ENTRADA_USD_1M`, `COSTO_SALIDA_USD_1M` | Tarifa provisional |
| Modo demo | `MODO_DEMO` | `false` en producción |
| Base de conocimiento | `FUENTE_CONOCIMIENTO`, `CARPETA_CONOCIMIENTO_LOCAL`, `SHAREPOINT_*` | Ver secciones 5 y 11 |
| Fragmentos | `FRAGMENTO_TAMANO`, `FRAGMENTO_SOLAPE` | 1000 / 150 caracteres |
| Embeddings | `EMBEDDINGS_PROVEEDOR`, `EMBEDDINGS_MODELO`, `EMBEDDINGS_DIMENSION`, `EMBEDDINGS_CACHE` | La dimensión debe coincidir con `vector(384)` |
| Otros | `ZONA_HORARIA`, `CORS_ORIGINS`, `VERSION_TC`, `VERSION_PROMPTS`, `UMBRAL_A`, `UMBRAL_B`, `VITE_API_URL` | |

## 13. Pruebas

```powershell
cd backend
pytest
```

Cubren: estimador, contraseñas y tokens, cliente de ICA (simulado), cálculo de costos, fusión de rankings del RAG, extracción de los cuatro formatos con los archivos sintéticos, fragmentación, fuente local, **SharePoint con Microsoft Graph simulado**, la respuesta en flujo de ICA, las reglas del juego y el recorrido completo de Commit por la API (commit → juego → release → auditoría) en modo demo con SQLite en memoria. No necesitan PostgreSQL, ICA ni SharePoint.

## 14. Referencia de la API

Documentación interactiva en http://localhost:8000/docs. Salvo crear cuenta, login y salud, todos requieren `Authorization: Bearer <token>`.

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/api/auth/crear-cuenta` | Público | Crea la cuenta y abre sesión |
| POST | `/api/auth/login` | Público | Abre sesión |
| POST | `/api/auth/logout` | Sesión | Cierra la sesión (el token deja de servir) |
| GET | `/api/auth/perfil` | Sesión | Datos, rol y estado de T&C |
| POST | `/api/registro/aceptar-tc` | Sesión | Acepta los T&C vigentes |
| POST | `/api/plan/generar` | T&C | Genera un plan con RAG |
| GET | `/api/plan/actual` | T&C | Plan activo |
| GET | `/api/seguimiento` | T&C | Conversación; genera el mensaje del día si falta |
| POST | `/api/seguimiento/mensaje` | T&C | Pregunta al bot |
| POST | `/api/feedback` | T&C | Registra feedback y devuelve el estimado |
| GET | `/api/avance` | T&C | Histórico de estimados |
| POST | `/api/agente/valorar` | T&C | Valora una respuesta propia del agente |
| GET | `/api/admin/reporte?desde=&hasta=` | Admin | KPIs del agente, de uso y de costos |
| GET | `/api/admin/reporte/costos-por-sesion.csv` | Admin | Costo por sesión en CSV |
| GET | `/api/admin/conocimiento` | Admin | Configuración, documentos y sincronizaciones |
| POST | `/api/admin/conocimiento/sincronizar` | Admin | Sincroniza la base de conocimiento |
| GET | `/healthz` | Público | Estado del servicio |

## 15. Despliegue en un servidor

1. `.env` de producción: `MODO_DEMO=false`, credenciales de ICA y SharePoint, `SECRET_KEY` nueva, `CORS_ORIGINS` y `DOMINIO_PERMITIDO`.
2. En `docker-compose.yml`: URL pública del backend en `VITE_API_URL`, contraseña de PostgreSQL nueva y quitar la publicación del puerto `5432`.
3. Borrar `backend/sql/003_datos_demo.sql` antes del primer arranque y cargar a los colaboradores reales y sus roles:
   ```sql
   INSERT INTO colaboradores_autorizados (matricula, email, nombre, nivel, rol)
   VALUES ('BT1234', 'nombre@empresa.com', 'Nombre Apellido', 'Consultor', 'colaborador');
   ```
   (conexión: `docker compose exec db psql -U bluegrow -d bluegrow`)
4. `docker compose up --build -d`, con un proxy **HTTPS** delante (nginx o Caddy).
5. Programar la sincronización (por ejemplo, cada noche): `docker compose exec backend python -m app.ingesta`.
6. Copias de seguridad de la base con `pg_dump`. Definir la retención de los logs de auditoría.

## 16. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| «No se pudo conectar con el servidor» | Backend apagado | `docker compose logs backend` |
| `503 El agente de IA no está disponible` | ICA sin configurar y `MODO_DEMO=false` | Configura ICA o activa el modo demo en desarrollo |
| La sincronización tarda o falla la primera vez | Descarga del modelo de embeddings | Revisa la conexión a internet; el RAG sigue funcionando con búsqueda léxica si falla |
| Archivo con «Formato antiguo .ppt» | `.doc`, `.ppt` o `.xls` | Guárdalo como `.docx`, `.pptx` o `.xlsx` y vuelve a sincronizar |
| Archivo con «no contiene texto extraíble» | PDF escaneado | Usa un PDF con texto o incorpora OCR (Docling) |
| «Sin permiso para leer el sitio» | Falta el permiso `Sites.Selected` sobre el sitio | Pide a TI otorgar lectura sobre el sitio |
| «No existe la biblioteca …» | Nombre de biblioteca distinto | Usa uno de los nombres que muestra el mensaje |
| El plan no cita fuentes | Base de conocimiento vacía | Sincroniza desde *Base de conocimiento* |
| Error de CORS | URL del frontend no permitida | Agrégala a `CORS_ORIGINS` |
| Cambié un `.sql` y no se aplica | Solo corren al crear la base | `docker compose down -v` (borra los datos) |

## 17. Pendientes antes de producción

- [ ] **ICA:** confirmar con IBM URL base, modelo, contrato de `chat/completions`, endpoint de embeddings, límites y **tarifa** (reemplazar la provisional).
- [ ] **SharePoint:** registrar la aplicación en Entra ID con `Sites.Selected`, definir la ruta oficial y reemplazar la de prueba.
- [ ] **Base de conocimiento:** confirmar que los documentos oficiales tienen texto (no escaneados) y formatos modernos; si no, incorporar Docling.
- [ ] **Agentes:** definir con RR. HH. las instrucciones de los tres agentes y su versión inicial.
- [ ] **Legal:** texto de T&C, base legal, inscripción del banco de datos ante la ANPD (Ley 29733), **retención de los logs de auditoría** y procedimiento de cancelación.
- [ ] **Evaluación:** validar fórmula y umbrales A/B/C; reemplazar las competencias de ejemplo de `Feedback.jsx`.
- [ ] **Seguridad:** recuperación de contraseña, límite de intentos de login, HTTPS y copias de seguridad.

## 18. Seguridad y privacidad

- Solo matrículas autorizadas por RR. HH.; contraseñas con PBKDF2-SHA256 (600 000 iteraciones).
- Tokens JWT de 8 horas ligados a una sesión; el logout invalida el token.
- Roles: las pantallas y endpoints de administración exigen `rol = admin`.
- Cada colaborador solo ve y valora sus propias respuestas.
- SharePoint se lee con permiso mínimo (`Sites.Selected`, solo lectura de un sitio).
- Los embeddings se calculan localmente: el texto de la base no sale de la infraestructura para indexarse.
- Logs de auditoría inmutables (trigger) y vista de análisis sin nombre ni correo.
- Las respuestas del agente se muestran como texto plano (nunca como HTML).
- Secretos solo en variables de entorno; el repositorio no contiene credenciales.
- Solo datos sintéticos en desarrollo y pruebas.
