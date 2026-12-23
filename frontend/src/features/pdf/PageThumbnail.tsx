import { useEffect, useRef, useState } from "react";
import type { PdfPreview } from "./pdfThumbnails";

interface PageThumbnailProps {
  preview: PdfPreview;
  number: number;
  rotation: number;
}

/** Miniatura de una pagina. Se dibuja al acercarse a la pantalla, por si el PDF es largo. */
export default function PageThumbnail({ preview, number, rotation }: PageThumbnailProps) {
  const boxRef = useRef<HTMLDivElement>(null);
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    const draw = () => {
      preview.renderPage(number).then(
        (url) => active && setSrc(url),
        () => active && setFailed(true),
      );
    };

    if (typeof IntersectionObserver === "undefined" || !boxRef.current) {
      draw();
      return () => {
        active = false;
      };
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        observer.disconnect();
        draw();
      },
      { rootMargin: "400px" },
    );
    observer.observe(boxRef.current);
    return () => {
      active = false;
      observer.disconnect();
    };
  }, [preview, number]);

  return (
    <div className="page-thumb" ref={boxRef}>
      {src ? (
        <img
          src={src}
          alt={`Página ${number}`}
          draggable={false}
          style={{ transform: `rotate(${rotation}deg)` }}
        />
      ) : (
        <span className="page-thumb__empty">{failed ? "Sin vista previa" : ""}</span>
      )}
    </div>
  );
}
