import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import Dropzone from "../../components/Dropzone";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import {
  AlertCircleIcon,
  CheckIcon,
  DownloadIcon,
  GripIcon,
  PagesIcon,
  RotateIcon,
} from "../../components/icons";
import { useConversionJob } from "../../hooks/useConversionJob";
import PageThumbnail from "./PageThumbnail";
import { openPdf, PdfPasswordError, type PdfPreview } from "./pdfThumbnails";

interface PageItem {
  /** Numero de la pagina en el archivo original, base 1. */
  number: number;
  /** Giro acumulado a la derecha; puede pasar de 360 para que la animacion no retroceda. */
  rotation: number;
}

interface PdfOrganizerProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

/** Distancia al borde de la ventana, en pixeles, a la que arrastrar desplaza la pagina. */
const SCROLL_EDGE = 70;
const SCROLL_STEP = 12;

function failureMessage(code: string | null | undefined): string {
  if (code === "invalid_file") {
    return "El PDF no es válido o está dañado.";
  }
  return code ? `La operación falló (${code}).` : "La operación no se pudo completar.";
}

function originalPages(count: number): PageItem[] {
  return Array.from({ length: count }, (_, index) => ({ number: index + 1, rotation: 0 }));
}

function toParam(pages: PageItem[]): string {
  return pages
    .map(({ number, rotation }) => (rotation % 360 ? `${number}:${rotation % 360}` : `${number}`))
    .join(",");
}

function move(pages: PageItem[], from: number, to: number): PageItem[] {
  const next = [...pages];
  const [page] = next.splice(from, 1);
  next.splice(to, 0, page);
  return next;
}

export default function PdfOrganizer({ pollIntervalMs, maxPollAttempts }: PdfOrganizerProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<PdfPreview | null>(null);
  const [readError, setReadError] = useState<string | null>(null);
  const [pages, setPages] = useState<PageItem[]>([]);
  const [history, setHistory] = useState<PageItem[][]>([]);
  const [dragged, setDragged] = useState<number | null>(null);
  const listRef = useRef<HTMLOListElement>(null);
  const focusAfterRemove = useRef<number | null>(null);
  const pagesRef = useRef(pages);
  pagesRef.current = pages;
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  useEffect(() => {
    if (!file) return;
    let active = true;
    let opened: PdfPreview | null = null;
    openPdf(file).then(
      (result) => {
        if (!active) {
          result.close();
          return;
        }
        opened = result;
        setPages(originalPages(result.pageCount));
        setPreview(result);
      },
      (error: unknown) => {
        if (!active) return;
        setReadError(
          error instanceof PdfPasswordError
            ? "Este PDF está protegido con contraseña. Quítasela y vuelve a intentarlo."
            : "No se pudo leer el PDF. Comprueba que el archivo no esté dañado.",
        );
      },
    );
    return () => {
      active = false;
      opened?.close();
    };
  }, [file]);

  // Al quitar una pagina con el teclado, el foco pasa a la que ocupa su lugar.
  useEffect(() => {
    if (focusAfterRemove.current === null) return;
    const card = listRef.current?.children[Math.min(focusAfterRemove.current, pages.length - 1)];
    card?.querySelector<HTMLButtonElement>("[data-action=remove]")?.focus({ preventScroll: true });
    focusAfterRemove.current = null;
  }, [pages]);

  const chooseFile = (next: File | null) => {
    if (!next) return;
    setPreview(null);
    setPages([]);
    setHistory([]);
    setReadError(null);
    setFile(next);
    job.reset();
  };

  const change = (next: PageItem[]) => {
    setHistory((previous) => [...previous, pages]);
    setPages(next);
    job.reset();
  };

  const undo = () => {
    setPages(history[history.length - 1]);
    setHistory(history.slice(0, -1));
    job.reset();
  };

  const rotate = (number?: number) =>
    change(
      pages.map((page) =>
        number === undefined || page.number === number
          ? { ...page, rotation: page.rotation + 90 }
          : page,
      ),
    );

  const remove = (index: number) => {
    focusAfterRemove.current = index;
    change(pages.filter((_, position) => position !== index));
  };

  /**
   * Arrastre con eventos de puntero: funciona igual con raton y con el dedo.
   * Con el dedo solo empieza en el asa, para no impedir el desplazamiento.
   */
  const startDrag = (event: ReactPointerEvent<HTMLLIElement>, number: number) => {
    const target = event.target as Element;
    const onHandle = target.closest(".page-card__grip") !== null;
    if (event.button !== 0 || target.closest("button")) return;
    if (event.pointerType !== "mouse" && !onHandle) return;
    event.preventDefault();

    const { pointerId } = event;
    const before = pagesRef.current;
    let x = event.clientX;
    let y = event.clientY;
    let moved = false;
    let frame = 0;
    setDragged(number);

    const dropAtPointer = () => {
      const card = document.elementFromPoint(x, y)?.closest<HTMLElement>("[data-page]");
      if (!card || !listRef.current?.contains(card)) return;
      const current = pagesRef.current;
      const from = current.findIndex((page) => page.number === number);
      const to = current.findIndex((page) => page.number === Number(card.dataset.page));
      if (from < 0 || to < 0 || from === to) return;
      if (!moved) {
        moved = true;
        setHistory((previous) => [...previous, before]);
        job.reset();
      }
      pagesRef.current = move(current, from, to);
      setPages(pagesRef.current);
    };

    const scrollNearEdge = () => {
      if (y < SCROLL_EDGE) window.scrollBy(0, -SCROLL_STEP);
      else if (y > window.innerHeight - SCROLL_EDGE) window.scrollBy(0, SCROLL_STEP);
      frame = requestAnimationFrame(scrollNearEdge);
    };
    frame = requestAnimationFrame(scrollNearEdge);

    const onMove = (moveEvent: PointerEvent) => {
      if (moveEvent.pointerId !== pointerId) return;
      x = moveEvent.clientX;
      y = moveEvent.clientY;
      dropAtPointer();
    };
    const onEnd = (endEvent: PointerEvent) => {
      if (endEvent.pointerId !== pointerId) return;
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);
      setDragged(null);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  };

  const param = toParam(pages);
  const changed = preview !== null && param !== toParam(originalPages(preview.pageCount));
  const canSubmit = changed && !job.busy;

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit || !file) return;
    const formData = new FormData();
    formData.append("file", file);
    formData.append("pages", param);
    void job.submit("/api/v1/pdf/organize", formData);
  };

  const error = readError ?? job.error;

  return (
    <section className="tool-card" aria-label="Organizar páginas de un PDF">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--pdf">
          <PagesIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Organizar páginas</h2>
          <p>Reordena, gira o quita páginas de un PDF.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="pdf-organize-file"
            label="PDF para organizar"
            hint="PDF · hasta 50 MB"
            accept=".pdf,application/pdf"
            onFile={chooseFile}
          />
          {file && (
            <p className="field__file">
              <CheckIcon />
              {file.name}
            </p>
          )}
        </div>

        {file && !preview && !readError && (
          <div className="status-row" role="status">
            <Spinner />
            Leyendo las páginas…
          </div>
        )}

        {preview && (
          <div className="field">
            <div className="page-toolbar">
              <p className="page-toolbar__count" aria-live="polite">
                {pages.length === preview.pageCount
                  ? `${pages.length} ${pages.length === 1 ? "página" : "páginas"}`
                  : `${pages.length} de ${preview.pageCount} páginas`}
              </p>
              <button type="button" className="btn-quiet" onClick={() => rotate()}>
                Girar todas
              </button>
              <button
                type="button"
                className="btn-quiet"
                disabled={history.length === 0}
                onClick={undo}
              >
                Deshacer
              </button>
              <button
                type="button"
                className="btn-quiet"
                disabled={!changed}
                onClick={() => change(originalPages(preview.pageCount))}
              >
                Restablecer
              </button>
            </div>

            <ol className="page-grid" aria-label="Páginas" ref={listRef}>
              {pages.map((page, index) => (
                <li
                  key={page.number}
                  data-page={page.number}
                  className={`page-card${dragged === page.number ? " page-card--dragged" : ""}`}
                  onPointerDown={(event) => startDrag(event, page.number)}
                >
                  <div className="page-card__top">
                    <span className="page-card__number">{page.number}</span>
                    <span className="page-card__grip" aria-hidden="true">
                      <GripIcon />
                    </span>
                  </div>
                  <PageThumbnail
                    preview={preview}
                    number={page.number}
                    rotation={page.rotation}
                  />
                  <div className="page-card__actions">
                    <button
                      type="button"
                      className="file-list__btn"
                      aria-label={`Mover página ${page.number} hacia atrás`}
                      disabled={index === 0}
                      onClick={() => change(move(pages, index, index - 1))}
                    >
                      ←
                    </button>
                    <button
                      type="button"
                      className="file-list__btn"
                      aria-label={`Mover página ${page.number} hacia adelante`}
                      disabled={index === pages.length - 1}
                      onClick={() => change(move(pages, index, index + 1))}
                    >
                      →
                    </button>
                    <button
                      type="button"
                      className="file-list__btn"
                      aria-label={`Girar página ${page.number}`}
                      onClick={() => rotate(page.number)}
                    >
                      <RotateIcon size={15} />
                    </button>
                    <button
                      type="button"
                      className="file-list__btn"
                      data-action="remove"
                      aria-label={`Quitar página ${page.number}`}
                      disabled={pages.length === 1}
                      onClick={() => remove(index)}
                    >
                      ×
                    </button>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        )}

        <button className="btn btn--primary" type="submit" disabled={!canSubmit}>
          {job.busy && <Spinner />}
          Guardar PDF
        </button>
      </form>

      <div className="tool-card__footer">
        {job.busy && job.status && (
          <div className="status-row" role="status">
            <Spinner />
            <StatusBadge status={job.status} />
          </div>
        )}
        {error && (
          <p className="alert" role="alert">
            <AlertCircleIcon />
            <span>{error}</span>
          </p>
        )}
        {job.status === "done" && job.jobId && (
          <a className="btn btn--download" href={`/api/v1/jobs/${job.jobId}/download`}>
            <DownloadIcon />
            Descargar
          </a>
        )}
      </div>
    </section>
  );
}
