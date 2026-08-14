# fynkus-facturas

Aplicación de escritorio (en Python) que revisa tu correo de Gmail (Google
Workspace), detecta qué adjuntos son facturas y las descarga automáticamente
en tu ordenador, ya renombradas y listas para subir.

## ¿Qué hace exactamente?

1. Recorre los correos con adjuntos que hayan entrado en la bandeja desde una
   fecha concreta (`--desde`) o en los últimos N días (`--dias`). Si no se
   indica nada, revisa **los últimos 7 días** por defecto.
2. Para cada adjunto (PDF o imagen), usa Claude (IA de Anthropic) para
   comprobar si es una factura de verdad y, si lo es, extraer:
   - **Comunidad**: la comunidad de propietarios / cliente al que va dirigida.
   - **Proveedor**: quién emite la factura.
   - **Número de factura**: el identificador de la factura.
3. Si un mismo PDF contiene **varias facturas distintas** (por ejemplo, un
   escaneo con varias facturas juntas), las separa en **archivos
   independientes**, uno por factura.
4. Si la factura es una **imagen** (foto o captura), la convierte a **PDF**.
5. Guarda cada factura en `~/Desktop/FACTURAS_SUBIR_FYNKUS` con el nombre:

   ```
   Comunidad-Proveedor-NumeroFactura.pdf
   ```

   Cada archivo tiene un nombre distinto porque comunidad, proveedor y
   número de factura son distintos en cada caso. Si por cualquier motivo el
   nombre resultante coincidiera con uno ya existente, se añade
   automáticamente `(2)`, `(3)`, etc. para no sobrescribir nada.
6. Marca en Gmail los correos ya revisados con la etiqueta
   `Fynkus/Procesado`, y además con `Fynkus/Facturas-Descargadas` si se
   encontró alguna factura en ese correo. **Los correos que ya tengan la
   etiqueta `Fynkus/Facturas-Descargadas` no se vuelven a revisar nunca**,
   ni siquiera con `--forzar`, para evitar descargar la misma factura dos
   veces.
7. **La aplicación nunca elimina ni mueve a la papelera ningún correo.**
   Solo lee adjuntos y añade etiquetas.

La aplicación funciona en dos modos, elegidos automáticamente según las
variables de entorno presentes — no hay que indicar ningún flag:

- **Local (desarrollo)**: autentica con Gmail mediante `credentials.json` +
  `token.json` (abriendo el navegador la primera vez) y guarda las facturas
  en `~/Desktop/FACTURAS_SUBIR_FYNKUS`.
- **Producción (Vercel)**: autentica con Gmail mediante variables de entorno
  (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`) y
  guarda las facturas en **Vercel Blob**, sin tocar ningún archivo ni
  depender de disco local. Se ejecuta mediante un Vercel Cron Job. Ver la
  sección [Despliegue en Vercel](#despliegue-en-vercel-producción) más abajo
  para la guía completa.

## Requisitos

- Python 3.10 o superior.
- Una cuenta de Google Workspace con Gmail.
- Una clave de API de Anthropic (Claude) — se usa para leer y clasificar las
  facturas.

## Instalación

```bash
git clone <este-repositorio>
cd fynkus-facturas
python3 -m venv .venv
source .venv/bin/activate      # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 1. Credenciales de Google (Gmail API)

1. Ve a [Google Cloud Console](https://console.cloud.google.com/) y crea un
   proyecto (o usa uno existente).
2. Activa la **Gmail API** en "APIs y servicios" → "Biblioteca".
3. Configura la "Pantalla de consentimiento OAuth" (tipo "Externo" está bien
   si es solo para ti; añade tu propio email como usuario de prueba).
4. En "Credenciales", crea unas credenciales de tipo **"ID de cliente de
   OAuth"** → tipo de aplicación **"Aplicación de escritorio"**.
5. Descarga el JSON generado y guárdalo en la carpeta del proyecto como
   `credentials.json`.

La primera vez que ejecutes la aplicación se abrirá el navegador para que
inicies sesión y autorices el acceso; después se guardará un `token.json`
local y no se te volverá a pedir (hasta que caduque).

### 2. Clave de la API de Anthropic

Consigue tu clave en [console.anthropic.com](https://console.anthropic.com/).

### 3. Configuración

```bash
cp .env.example .env
```

Edita `.env` y rellena al menos `ANTHROPIC_API_KEY`. El resto de valores
tienen valores por defecto razonables (puedes dejarlos vacíos).

## Despliegue en Vercel (producción)

En Vercel el sistema de archivos del proyecto es de solo lectura (salvo
`/tmp`, que es temporal y no persiste entre invocaciones), así que no se
puede depender de `credentials.json`/`token.json` para Gmail, ni de escribir
directamente en `~/Desktop`. La aplicación resuelve ambas cosas:

- **Autenticación con Gmail** → variables de entorno (`GOOGLE_CLIENT_ID`,
  `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`), sin tocar disco.
- **Guardado de facturas y del registro de duplicados** → **Vercel Blob**
  en vez del Escritorio local.
- **Ejecución periódica** → un **Vercel Cron Job** que llama al endpoint
  `/api/procesar` (definido en `vercel.json`), que a su vez ejecuta el mismo
  `Procesador` que usa `run.py` en local.

### Paso 1: genera el refresh token de Gmail (una sola vez, en tu ordenador)

1. Sigue la sección ["Credenciales de Google"](#1-credenciales-de-google-gmail-api)
   de arriba para obtener tu `credentials.json`.
2. Con las dependencias instaladas (`pip install -r requirements.txt`),
   ejecuta:

   ```bash
   python scripts/obtener_refresh_token.py
   ```

3. Se abrirá el navegador para que inicies sesión con la cuenta de Gmail que
   quieras que use la aplicación en producción. Al terminar, el script
   imprime algo así:

   ```
   GOOGLE_CLIENT_ID=1234567890-abcxyz.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxxxxxxxxx
   GOOGLE_REFRESH_TOKEN=1//0abcxyzDEF...
   ```

### Paso 2: crea un Blob Store en Vercel

1. En el [panel de Vercel](https://vercel.com/dashboard), abre tu proyecto →
   pestaña **Storage** → **Create Database** → **Blob**.
2. Conéctalo a este proyecto. Al conectarlo, Vercel añade automáticamente la
   variable de entorno `BLOB_READ_WRITE_TOKEN` — no hace falta copiarla a
   mano.

### Paso 3: genera un `CRON_SECRET`

Genera una cadena aleatoria larga, por ejemplo con:

```bash
openssl rand -hex 32
```

Esto evita que cualquiera con la URL del endpoint pueda disparar el análisis
de tu correo (y gastar tus créditos de la API de Anthropic).

### Paso 4: variables de entorno exactas que debes crear en Vercel

En el proyecto de Vercel, ve a **Settings → Environment Variables** y crea:

| Variable | Valor |
|---|---|
| `GOOGLE_CLIENT_ID` | El `client_id` impreso por el script del paso 1. |
| `GOOGLE_CLIENT_SECRET` | El `client_secret` impreso por el script del paso 1. |
| `GOOGLE_REFRESH_TOKEN` | El `refresh_token` impreso por el script del paso 1. |
| `BLOB_READ_WRITE_TOKEN` | La añade Vercel solo al conectar el Blob Store (paso 2); no la escribas a mano salvo que Vercel no la haya creado. |
| `CRON_SECRET` | La cadena aleatoria generada en el paso 3. |
| `ANTHROPIC_API_KEY` | Tu clave de la API de Anthropic. |
| `ANTHROPIC_MODEL` | (Opcional) por defecto `claude-sonnet-5`. |
| `BLOB_FOLDER` | (Opcional) carpeta dentro del Blob Store; por defecto `facturas`. |
| `PROCESSED_LABEL` | (Opcional) por defecto `Fynkus/Procesado`. |
| `INVOICE_LABEL` | (Opcional) por defecto `Fynkus/Facturas-Descargadas`. |
| `MIN_ATTACHMENT_BYTES` | (Opcional) por defecto `8192`. |

No definas `GOOGLE_CREDENTIALS_FILE`, `GMAIL_TOKEN_FILE`, `OUTPUT_DIR` ni
`STATE_FILE` en Vercel: solo aplican al modo local por archivos/disco. En
cuanto `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` + `GOOGLE_REFRESH_TOKEN`
están las tres presentes, la app autentica por entorno; en cuanto
`BLOB_READ_WRITE_TOKEN` está presente, guarda en Vercel Blob. Ninguno de los
dos casos toca el disco.

No subas nunca `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` ni
`CRON_SECRET` a git: dan acceso de lectura/etiquetado a Gmail o permiten
disparar el proceso. Guárdalos únicamente como variables de entorno (en
Vercel y en tu `.env` local, que ya está en `.gitignore`).

Si necesitas revocar el acceso en algún momento, ve a
[myaccount.google.com/permissions](https://myaccount.google.com/permissions),
quita el acceso de la app y genera un `refresh_token` nuevo con el script del
paso 1.

### Paso 5: despliega y comprueba el cron job

Al desplegar (`vercel deploy` o vía Git), Vercel lee `vercel.json` y crea
automáticamente el Cron Job que llama a `GET /api/procesar` según el
`schedule` indicado (por defecto, todos los días a las 06:00 UTC — ajústalo
editando `vercel.json`).

Para probarlo manualmente sin esperar al cron:

```bash
curl -X POST "https://<tu-proyecto>.vercel.app/api/procesar?simular=true" \
  -H "Authorization: Bearer <tu CRON_SECRET>"
```

Quita `?simular=true` cuando quieras que descargue de verdad. El endpoint
admite los mismos parámetros que la CLI local (`desde`, `dias`,
`max_mensajes`, `forzar`, `simular`, `confianza_minima`) como query params,
y devuelve un JSON con el resumen de la ejecución.

### Límites a tener en cuenta en Vercel

- **Duración máxima de la función**: `vercel.json` fija `maxDuration: 60`
  (el máximo del plan Hobby estándar). Si tienes muchos correos con
  adjuntos pendientes, la primera ejecución puede no llegar a procesarlos
  todos antes de agotar el tiempo — **esto es seguro**: como los correos ya
  revisados quedan etiquetados en Gmail, la siguiente ejecución continúa
  donde lo dejó la anterior, sin reprocesar nada. Si tu plan permite
  duraciones mayores (Pro/Fluid Compute), sube `maxDuration` en
  `vercel.json` y el límite `LIMITE_MENSAJES_POR_DEFECTO` en
  `api/procesar.py` (o pásalo por `?max_mensajes=N`).
- **Frecuencia del cron**: el plan Hobby de Vercel solo permite cron jobs
  como mucho una vez al día; el plan Pro permite programaciones más
  frecuentes (hasta cada minuto). Ajusta el `schedule` de `vercel.json` a lo
  que permita tu plan.
- **Visibilidad de los archivos**: por cómo funciona Vercel Blob en su modo
  público (el único soportado por la librería que usamos), cualquiera que
  conozca la URL exacta de un archivo puede descargarlo — no hay control de
  acceso por usuario. Las URLs no son públicas ni están indexadas en
  ningún sitio, pero tampoco son secretas: si te preocupa por tratarse de
  facturas con datos de proveedores y comunidades, no compartas el dominio
  del Blob Store ni lo enlaces desde páginas públicas.

## Uso

Primera ejecución de prueba, en modo simulación (no descarga ni etiqueta
nada, solo te dice qué haría). Sin más opciones, revisa la última semana:

```bash
python run.py --simular -v
```

Cuando estés conforme, ejecútalo "de verdad":

```bash
python run.py
```

Para revisar desde una fecha concreta de entrada en la bandeja (por ejemplo,
desde que empezaste a usar esta aplicación, para no descargar facturas
antiguas ya subidas a mano):

```bash
python run.py --desde 2026-01-01
```

Para revisar un número de días distinto al de por defecto (7):

```bash
python run.py --dias 30
```

Las siguientes ejecuciones son incrementales: los correos que ya tengan la
etiqueta `Fynkus/Procesado` no se vuelven a analizar, y los que tengan
`Fynkus/Facturas-Descargadas` no se revisan **nunca más**, aunque estén
dentro del rango de fechas indicado.

### Opciones disponibles

| Opción | Descripción |
|---|---|
| `--desde AAAA-MM-DD` | Revisa los correos entrados en la bandeja desde esta fecha en adelante. Tiene prioridad sobre `--dias`. |
| `--dias N` | Solo revisa correos de los últimos N días (por defecto: 7 si no se indica `--desde`). |
| `--max-mensajes N` | Límite de correos a revisar en esta ejecución. |
| `--forzar` | Vuelve a analizar correos y adjuntos aunque ya estén marcados/guardados. **No afecta** a los correos con la etiqueta `Fynkus/Facturas-Descargadas`, que nunca se reprocesan. |
| `--simular` | No descarga archivos ni etiqueta correos; solo muestra qué haría. |
| `--confianza-minima {alta,media,baja}` | Nivel de confianza mínimo del modelo para guardar una factura (por defecto `media`). |
| `-v`, `--verbose` | Muestra logs detallados. |

### Ejecutarlo automáticamente cada día

**macOS/Linux (cron)**, por ejemplo todos los días a las 8:00:

```
0 8 * * * cd /ruta/a/fynkus-facturas && .venv/bin/python run.py >> fynkus.log 2>&1
```

**Windows**: crea una tarea programada con el "Programador de tareas" que
ejecute `run.py` con el intérprete de `.venv\Scripts\python.exe`.

## Notas y limitaciones

- Las fotos en formato **HEIC/HEIF** (típicas de iPhone) requieren una
  dependencia opcional: `pip install pillow-heif`.
- Los campos "comunidad", "proveedor" y "número de factura" se extraen del
  texto de la factura; si alguno no aparece claramente en el documento,
  puede llegar a aparecer como `DESCONOCIDO` o `SIN-NUMERO`.
- La detección de facturas la hace un modelo de IA: revisa de vez en cuando
  la carpeta de destino para confirmar que no se ha colado ningún archivo
  que no sea factura, o que no se haya asignado mal algún dato.
- **No se elimina ni modifica ningún correo** bajo ninguna circunstancia;
  solo se añaden etiquetas y se leen los adjuntos.
- En modo producción (variables de entorno), cada ejecución solicita un
  token de acceso nuevo a Google usando el `refresh_token`; no se escribe ni
  se cachea nada en disco. Esto es intencional y normal en un entorno
  serverless como Vercel.
- El registro de adjuntos ya procesados (`state.json`) es una protección
  extra contra duplicados; el mecanismo principal para no reprocesar
  correos son las etiquetas de Gmail, que ya persisten correctamente tanto
  en local como en Vercel.

## Estructura del proyecto

```
fynkus_facturas/
  config.py            Configuración (variables de entorno)
  gmail_client.py       Autenticación (por entorno o por archivos) y lectura de Gmail
  invoice_analyzer.py    Detección/extracción de facturas con Claude
  image_utils.py        Apertura y conversión de imágenes (incl. HEIC)
  pdf_utils.py           División de PDFs con varias facturas
  file_naming.py         Nombres de archivo seguros y sin colisiones
  storage.py              Dónde se guarda todo: disco local o Vercel Blob
  state.py                Registro de adjuntos ya procesados (usa storage.py)
  processor.py             Orquestación de todo el flujo
  cli.py                   Interfaz de línea de comandos
run.py                    Punto de entrada rápido (local)
api/
  procesar.py           Endpoint de Vercel Functions (producción)
vercel.json             Configuración del Cron Job y de la función de Vercel
scripts/
  obtener_refresh_token.py  Utilidad de un solo uso para configurar Vercel
tests/                    Pruebas unitarias
```
