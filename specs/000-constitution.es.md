# Constitucion del proyecto

[English](000-constitution.md) | **Español**

## Alcance (v1)
- Audio: convertir entre mp3, wav, ogg, flac, m4a.
- Documentos: PDF a DOCX y DOCX a PDF.
- Imagenes: quitar fondo (salida PNG con transparencia).

## Alcance (v2)
- PDF: unir varios PDF y fotos en un solo PDF; dividir un PDF por paginas o por rangos (salida .zip).
- Imagenes: fotos a PDF (una foto por pagina); fotos a DOCX con el texto editable reconocido por OCR.
- PDF: comprimir un PDF para que pese menos, sin perder el texto ni los enlaces.
- Markdown: convertir XLSX, PDF o DOCX a Markdown (.md).
- Documentos: convertir Word (DOC, DOCX) y Excel (XLS, XLSX) a PDF.

## Alcance (v3)
- PDF: reordenar, girar y quitar paginas viendo miniaturas (salida PDF).
- PDF: poner contrasena (AES-256) y quitar la contrasena que el usuario ya conoce.

## Alcance (v4)
- Aplicaciones instalables: instalador para Windows, APK para Android y acceso desde la pantalla de
  inicio en iPhone y iPad. Son ventanas que abren zuapi.ttr.lat; no convierten nada sin internet.
- La clave que firma el APK nunca se guarda en el repositorio.
- Tema claro y tema oscuro, con el amarillo como color de marca en los dos.

## Principios
1. Privacidad: los archivos se borran automaticamente; no se registran contenidos ni contrasenas.
2. Asincronia: toda conversion es un job (subir, consultar estado, descargar).
3. Limites explicitos: tamano maximo y formatos permitidos por modulo.
4. Errores claros: respuestas con codigo y mensaje legibles.
5. Un job, un resultado: un job puede recibir varios archivos (unir, fotos a PDF o DOCX),
   pero siempre produce un unico archivo descargable. El orden de los archivos es el orden de subida.

## Limites de jobs con varios archivos
- Maximo de archivos por job: `settings.max_files_per_job` (20 por defecto).
- La suma de los tamanos no supera `settings.max_upload_mb`.

## Seguridad de archivos subidos
Los archivos subidos nunca se ejecutan: solo los leen ffmpeg, LibreOffice, PyMuPDF, Pillow,
Tesseract y markitdown. El riesgo real es un archivo preparado para explotar un fallo de esos
lectores o para agotar recursos. Por eso:
1. Contenido real: antes de procesar, se comprueba la firma del archivo (magic bytes) contra su
   extension. Si no coincide, el job falla con `invalid_file` y el archivo no llega al lector.
2. Bombas: se rechazan con `file_too_complex` las imagenes de mas de `settings.max_image_pixels`
   pixeles, los DOCX/XLSX cuyo contenido descomprimido supere `settings.max_unpacked_mb` o una
   relacion de compresion sospechosa, y los PDF de mas de `settings.max_pdf_pages` paginas.
3. Tiempo maximo: cada herramienta externa tiene `settings.tool_timeout_seconds`; si lo supera
   se detiene y el job falla con `timeout`.
4. Concurrencia: como maximo `settings.max_concurrent_jobs` jobs se procesan a la vez; el resto
   espera en estado `queued`.
5. Aislamiento: el backend corre sin root, sin capacidades de Linux, con limite de CPU, memoria y
   procesos, y no se expone a internet (solo nginx, con limite de peticiones y de tamano).

## Fuera de alcance (por ahora)
- Cuentas de usuario y pagos.
- OCR de PDFs escaneados (el OCR solo aplica a fotos).
- Averiguar o saltarse contrasenas de PDF que el usuario no conoce.
- Reconocer letra manuscrita o conservar el diseno (columnas, tablas) en el OCR.
- Procesamiento por lotes (varias conversiones independientes en un mismo envio).

## Estados de un job
queued, processing, done, failed
