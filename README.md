# fynkus-facturas

Aplicación de escritorio (en Python) que revisa tu correo de Gmail (Google
Workspace), detecta qué adjuntos son facturas y las descarga automáticamente
en tu ordenador, ya renombradas y listas para subir.

## ¿Qué hace exactamente?

1. Recorre tus correos con adjuntos (todo el histórico, o solo los últimos
   N días si lo prefieres).
2. Para cada adjunto (PDF o imagen), usa Claude (IA de Anthropic) para
   comprobar si es una factura de verdad y, si lo es, extraer:
   - **Proveedor**: quién emite la factura.
   - **Comunidad**: la comunidad de propietarios / cliente al que va dirigida.
3. Si un mismo PDF contiene **varias facturas distintas** (por ejemplo, un
   escaneo con varias facturas juntas), las separa en **archivos
   independientes**, uno por factura.
4. Si la factura es una **imagen** (foto o captura), la convierte a **PDF**.
5. Guarda cada factura en `~/Desktop/FACTURAS_SUBIR_FYNKUS` con el nombre:

   ```
   NombreProveedor-NombreComunidad.pdf
   ```

   Si ya existe un archivo con ese nombre, añade automáticamente `(2)`,
   `(3)`, etc. para no sobrescribir nada.
6. Marca en Gmail los correos ya revisados con la etiqueta
   `Fynkus/Procesado` (y `Fynkus/Facturas-Descargadas` si se encontró alguna
   factura), para no volver a analizarlos en la siguiente ejecución.

Esta aplicación está pensada para ejecutarse **en tu propio ordenador**
(no en la nube), porque necesita escribir archivos en tu Escritorio y abrir
el navegador para iniciar sesión con tu cuenta de Google.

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

## Uso

Primera ejecución de prueba, limitada y en modo simulación (no descarga ni
etiqueta nada, solo te dice qué haría):

```bash
python run.py --dias 30 --simular -v
```

Cuando estés conforme, ejecútalo "de verdad":

```bash
python run.py --dias 30
```

Para revisar **todo el histórico de correo** (puede tardar y consumir más
créditos de la API, ya que se analiza cada adjunto con Claude):

```bash
python run.py
```

Las siguientes ejecuciones son incrementales: solo se revisan los correos
nuevos que no tengan ya la etiqueta `Fynkus/Procesado`.

### Opciones disponibles

| Opción | Descripción |
|---|---|
| `--dias N` | Solo revisa correos de los últimos N días (por defecto: todo el histórico). |
| `--max-mensajes N` | Límite de correos a revisar en esta ejecución. |
| `--forzar` | Vuelve a analizar correos y adjuntos aunque ya estén marcados/guardados. |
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
- El campo "comunidad" se extrae del texto de la factura (destinatario);
  si una factura no indica claramente a qué comunidad va dirigida, revisa
  el resultado — puede aparecer como `DESCONOCIDO`.
- Por defecto, si un proveedor te envía facturas mensuales a la misma
  comunidad, los archivos no se sobrescriben: se añade `(2)`, `(3)`, etc.
  Si prefieres que el nombre incluya la fecha del día de descarga, activa
  `INCLUIR_FECHA_EN_NOMBRE=true` en `.env`.
- La detección de facturas la hace un modelo de IA: revisa de vez en cuando
  la carpeta de destino para confirmar que no se ha colado ningún archivo
  que no sea factura, o que no se haya asignado mal el proveedor/comunidad.
- No se elimina ni modifica ningún correo; solo se añaden etiquetas y se
  leen los adjuntos.

## Estructura del proyecto

```
fynkus_facturas/
  config.py            Configuración (variables de entorno)
  gmail_client.py       Autenticación y lectura de Gmail
  invoice_analyzer.py    Detección/extracción de facturas con Claude
  image_utils.py        Apertura y conversión de imágenes (incl. HEIC)
  pdf_utils.py           División de PDFs con varias facturas
  file_naming.py         Nombres de archivo seguros y sin colisiones
  state.py               Registro local de adjuntos ya procesados
  processor.py            Orquestación de todo el flujo
  cli.py                  Interfaz de línea de comandos
run.py                    Punto de entrada rápido
tests/                    Pruebas unitarias
```
