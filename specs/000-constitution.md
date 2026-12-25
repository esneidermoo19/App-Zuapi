# Project constitution

**English** | [Español](000-constitution.es.md)

## Scope (v1)
- Audio: convert between mp3, wav, ogg, flac, m4a.
- Documents: PDF to DOCX and DOCX to PDF.
- Images: remove the background (PNG output with transparency).

## Scope (v2)
- PDF: merge several PDFs and photos into a single PDF; split a PDF by pages or by ranges (.zip output).
- Images: photos to PDF (one photo per page); photos to DOCX with the editable text recognized by OCR.
- PDF: compress a PDF so that it weighs less, without losing the text or the links.
- Markdown: convert XLSX, PDF or DOCX to Markdown (.md).
- Documents: convert Word (DOC, DOCX) and Excel (XLS, XLSX) to PDF.

## Scope (v3)
- PDF: reorder, rotate and remove pages while seeing thumbnails (PDF output).
- PDF: add a password (AES-256) and remove a password that the user already knows.

## Scope (v4)
- Installable apps: Windows installer, Android APK and home screen access on iPhone and iPad. They are
  windows that open zuapi.ttr.lat; they convert nothing without internet.
- The key that signs the APK is never stored in the repository.
- Light theme and dark theme, with yellow as the brand color in both.

## Principles
1. Privacy: files are deleted automatically; neither contents nor passwords are logged.
2. Asynchrony: every conversion is a job (upload, check status, download).
3. Explicit limits: maximum size and allowed formats per module.
4. Clear errors: responses with a readable code and message.
5. One job, one result: a job can receive several files (merge, photos to PDF or DOCX),
   but it always produces a single downloadable file. The order of the files is the upload order.

## Limits for jobs with several files
- Maximum files per job: `settings.max_files_per_job` (20 by default).
- The sum of the sizes does not exceed `settings.max_upload_mb`.

## Security of uploaded files
Uploaded files are never executed: only ffmpeg, LibreOffice, PyMuPDF, Pillow, Tesseract and markitdown
read them. The real risk is a file crafted to exploit a flaw in those readers or to exhaust resources.
That is why:
1. Real content: before processing, the file signature (magic bytes) is checked against its
   extension. If they do not match, the job fails with `invalid_file` and the file never reaches the reader.
2. Bombs: these are rejected with `file_too_complex`: images with more than `settings.max_image_pixels`
   pixels, DOCX/XLSX files whose unpacked content exceeds `settings.max_unpacked_mb` or has a suspicious
   compression ratio, and PDFs with more than `settings.max_pdf_pages` pages.
3. Maximum time: each external tool has `settings.tool_timeout_seconds`; if it goes over, it is
   stopped and the job fails with `timeout`.
4. Concurrency: at most `settings.max_concurrent_jobs` jobs are processed at a time; the rest
   wait in the `queued` status.
5. Isolation: the backend runs without root, without Linux capabilities, with CPU, memory and
   process limits, and is not exposed to the internet (only nginx is, with request and size limits).

## Out of scope (for now)
- User accounts and payments.
- OCR of scanned PDFs (OCR only applies to photos).
- Finding out or bypassing PDF passwords that the user does not know.
- Recognizing handwriting or preserving the layout (columns, tables) in the OCR.
- Batch processing (several independent conversions in a single upload).

## Job statuses
queued, processing, done, failed
