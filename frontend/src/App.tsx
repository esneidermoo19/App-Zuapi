import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import ThemeToggle from "./theme/ThemeToggle";
import AudioConverter from "./features/audio/AudioConverter";
import DocumentConverter from "./features/documents/DocumentConverter";
import OfficeToPdfConverter from "./features/documents/OfficeToPdfConverter";
import ImageBackgroundRemover from "./features/images/ImageBackgroundRemover";
import PdfTools from "./features/pdf/PdfTools";
import PdfOrganizer from "./features/pdf/PdfOrganizer";
import PdfCompressor from "./features/pdf/PdfCompressor";
import PdfProtect from "./features/pdf/PdfProtect";
import ImagesConverter from "./features/images/ImagesConverter";
import MarkdownConverter from "./features/markdown/MarkdownConverter";
import Downloads from "./features/downloads/Downloads";
import { isInstalledApp } from "./features/downloads/platform";
import { DownloadIcon, LockIcon, ShieldIcon, TimerIcon, ZapIcon } from "./components/icons";

interface Tool {
  id: string;
  name: string;
  /** Formatos de entrada y salida; "→" y "⇄" separan unos de otros. */
  flow: string[];
  panel: ReactNode;
}

const TOOLS: Tool[] = [
  {
    id: "audio",
    name: "Convertir audio",
    flow: ["mp3", "⇄", "wav", "ogg", "flac", "m4a"],
    panel: <AudioConverter />,
  },
  {
    id: "documentos",
    name: "PDF a Word",
    flow: ["pdf", "→", "docx"],
    panel: <DocumentConverter />,
  },
  {
    id: "a-pdf",
    name: "Word y Excel a PDF",
    flow: ["docx", "xlsx", "→", "pdf"],
    panel: <OfficeToPdfConverter />,
  },
  {
    id: "fondo",
    name: "Quitar fondo",
    flow: ["jpg", "webp", "→", "png"],
    panel: <ImageBackgroundRemover />,
  },
  {
    id: "pdf",
    name: "Unir o dividir PDF",
    flow: ["pdf", "jpg", "→", "pdf", "zip"],
    panel: <PdfTools />,
  },
  {
    id: "organizar",
    name: "Organizar páginas",
    flow: ["pdf", "→", "pdf"],
    panel: <PdfOrganizer />,
  },
  {
    id: "comprimir",
    name: "Comprimir PDF",
    flow: ["pdf", "→", "pdf"],
    panel: <PdfCompressor />,
  },
  {
    id: "proteger",
    name: "Proteger PDF",
    flow: ["pdf", "→", "pdf"],
    panel: <PdfProtect />,
  },
  {
    id: "fotos",
    name: "Fotos a PDF o Word",
    flow: ["jpg", "png", "→", "pdf", "docx"],
    panel: <ImagesConverter />,
  },
  {
    id: "markdown",
    name: "Pasar a Markdown",
    flow: ["xlsx", "pdf", "docx", "→", "md"],
    panel: <MarkdownConverter />,
  },
];

const DOWNLOADS_HASH = "#descargar";

function toolFromHash(): string {
  const id = window.location.hash.replace(/^#/, "");
  return TOOLS.some((tool) => tool.id === id) ? id : TOOLS[0].id;
}

function Ext({ name }: { name: string }) {
  return <span className={`ext ext--${name}`}>{name}</span>;
}

export default function App() {
  const [active, setActive] = useState(toolFromHash);
  const [installed] = useState(isInstalledApp);
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const pickerRef = useRef<HTMLDivElement | null>(null);
  const firstRender = useRef(true);

  // En el celular el selector es un carrusel: la herramienta elegida se desliza
  // hasta quedar de primera. En escritorio (lista vertical) no hace nada.
  useEffect(() => {
    const picker = pickerRef.current;
    const tab = tabRefs.current[active];
    const instant = firstRender.current;
    firstRender.current = false;
    if (!picker || !tab || picker.scrollWidth <= picker.clientWidth) return;
    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const paddingLeft = parseFloat(getComputedStyle(picker).paddingLeft) || 0;
    const offset = tab.getBoundingClientRect().left - picker.getBoundingClientRect().left;
    picker.scrollTo?.({
      left: picker.scrollLeft + offset - paddingLeft,
      behavior: instant || reduceMotion ? "auto" : "smooth",
    });
  }, [active]);

  useEffect(() => {
    // Al abrir un enlace directo, el navegador busca la seccion antes de que React la pinte.
    if (window.location.hash === DOWNLOADS_HASH) {
      document.getElementById("descargar")?.scrollIntoView?.();
    }
    const onHashChange = () => {
      if (window.location.hash !== DOWNLOADS_HASH) setActive(toolFromHash());
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const select = (id: string, focus = false) => {
    setActive(id);
    window.history.replaceState(null, "", `#${id}`);
    if (focus) tabRefs.current[id]?.focus();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const index = TOOLS.findIndex((tool) => tool.id === active);
    let next: number | null = null;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      next = (index + 1) % TOOLS.length;
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      next = (index - 1 + TOOLS.length) % TOOLS.length;
    } else if (event.key === "Home") {
      next = 0;
    } else if (event.key === "End") {
      next = TOOLS.length - 1;
    }
    if (next === null) return;
    event.preventDefault();
    select(TOOLS[next].id, true);
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="container topbar__inner">
          <a className="brand" href="/">
            <span className="brand__mark">
              <ZapIcon />
            </span>
            <span className="brand__name">Zuapi</span>
          </a>
          <div className="topbar__end">
            <span className="topbar__note">Gratis y sin registro</span>
            {!installed && (
              <a className="topbar__download" href={DOWNLOADS_HASH}>
                <DownloadIcon />
                Descargar la app
              </a>
            )}
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="container workspace">
        <div className="intro">
          <h1 className="intro__title">Conversor de archivos</h1>
          <p className="intro__subtitle">
            Elige qué quieres hacer, suelta tu archivo y descarga el resultado.
          </p>
        </div>

        <div
          ref={pickerRef}
          className="picker"
          role="tablist"
          aria-label="Herramientas"
          aria-orientation="vertical"
          onKeyDown={handleKeyDown}
        >
          {TOOLS.map((tool) => {
            const selected = tool.id === active;
            return (
              <button
                key={tool.id}
                ref={(node) => {
                  tabRefs.current[tool.id] = node;
                }}
                type="button"
                role="tab"
                id={`tab-${tool.id}`}
                aria-selected={selected}
                aria-controls={`panel-${tool.id}`}
                tabIndex={selected ? 0 : -1}
                className={`picker__item${selected ? " picker__item--active" : ""}`}
                onClick={() => select(tool.id)}
              >
                <span className="picker__name">{tool.name}</span>
                <span className="picker__flow" aria-hidden="true">
                  {tool.flow.map((part, index) =>
                    part === "→" || part === "⇄" ? (
                      <span key={index} className="picker__arrow">
                        {part}
                      </span>
                    ) : (
                      <Ext key={index} name={part} />
                    ),
                  )}
                </span>
              </button>
            );
          })}
        </div>

        {TOOLS.map((tool) => (
          <div
            key={tool.id}
            className="panel"
            role="tabpanel"
            id={`panel-${tool.id}`}
            aria-labelledby={`tab-${tool.id}`}
            hidden={tool.id !== active}
          >
            {tool.panel}
          </div>
        ))}
      </main>

      {!installed && <Downloads />}

      <footer className="site-footer">
        <div className="container site-footer__inner">
          <span>© {new Date().getFullYear()} Zuapi</span>
          <ul className="site-footer__points">
            <li>
              <ShieldIcon />
              No guardamos el contenido de tus archivos
            </li>
            <li>
              <TimerIcon />
              Se procesan en segundo plano
            </li>
            <li>
              <LockIcon />
              Se borran solos al poco tiempo
            </li>
          </ul>
        </div>
      </footer>
    </div>
  );
}
