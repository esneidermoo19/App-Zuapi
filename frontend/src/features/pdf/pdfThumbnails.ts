/**
 * Lee un PDF en el navegador con pdf.js para dibujar sus paginas en miniatura.
 * pdf.js se descarga solo cuando hace falta, para no cargar la pagina inicial.
 */
export interface PdfPreview {
  pageCount: number;
  /** Devuelve la URL de una imagen con la pagina indicada (base 1). */
  renderPage: (number: number) => Promise<string>;
  close: () => void;
}

export class PdfPasswordError extends Error {}

/** Lado mayor de la miniatura en pixeles; se ve nitida en pantallas de alta densidad. */
const THUMBNAIL_SIZE = 360;

export async function openPdf(file: File): Promise<PdfPreview> {
  // La version "legacy" funciona tambien en navegadores que no estan al dia.
  const [pdfjs, { default: PdfWorker }] = await Promise.all([
    import("pdfjs-dist/legacy/build/pdf.mjs"),
    import("pdfjs-dist/legacy/build/pdf.worker.min.mjs?worker"),
  ]);
  const port = new PdfWorker();
  const worker = pdfjs.PDFWorker.fromPort({ port });
  const close = () => {
    worker.destroy();
    port.terminate();
  };

  try {
    const data = new Uint8Array(await file.arrayBuffer());
    const pdf = await pdfjs.getDocument({ data, worker, isEvalSupported: false }).promise;
    return {
      pageCount: pdf.numPages,
      close,
      renderPage: async (number) => {
        const page = await pdf.getPage(number);
        const natural = page.getViewport({ scale: 1 });
        const scale = THUMBNAIL_SIZE / Math.max(natural.width, natural.height);
        const viewport = page.getViewport({ scale });
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(viewport.width));
        canvas.height = Math.max(1, Math.round(viewport.height));
        const canvasContext = canvas.getContext("2d");
        if (!canvasContext) throw new Error("El navegador no permite dibujar la miniatura.");
        await page.render({ canvasContext, viewport }).promise;
        page.cleanup();
        return canvas.toDataURL("image/jpeg", 0.85);
      },
    };
  } catch (error) {
    close();
    if (error instanceof Error && error.name === "PasswordException") {
      throw new PdfPasswordError();
    }
    throw error;
  }
}
