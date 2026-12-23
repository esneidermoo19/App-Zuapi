# Constitucion del proyecto

## Alcance (v1)
- Audio: convertir entre mp3, wav, ogg, flac, m4a.
- Documentos: PDF a DOCX y DOCX a PDF.
- Imagenes: quitar fondo (salida PNG con transparencia).

## Alcance (v2)
- PDF: unir varios PDF y fotos en un solo PDF; dividir un PDF por paginas o por rangos (salida .zip).
- Imagenes: fotos a PDF (una foto por pagina); fotos a DOCX con el texto editable reconocido por OCR.
- Markdown: convertir XLSX, PDF o DOCX a Markdown (.md).

## Alcance (v3)
- PDF: poner contrasena (AES-256), quitar la contrasena que el usuario ya conoce y agregar marca de agua
  (icono de Zuapi, texto o ambos).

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

## Fuera de alcance (por ahora)
- Cuentas de usuario y pagos.
- OCR de PDFs escaneados (el OCR solo aplica a fotos).
- Averiguar o saltarse contrasenas de PDF que el usuario no conoce.
- Reconocer letra manuscrita o conservar el diseno (columnas, tablas) en el OCR.
- Procesamiento por lotes (varias conversiones independientes en un mismo envio).

## Estados de un job
queued, processing, done, failed
