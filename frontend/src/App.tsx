import AudioConverter from "./features/audio/AudioConverter";
import DocumentConverter from "./features/documents/DocumentConverter";
import ImageBackgroundRemover from "./features/images/ImageBackgroundRemover";
import PdfTools from "./features/pdf/PdfTools";
import ImagesConverter from "./features/images/ImagesConverter";
import MarkdownConverter from "./features/markdown/MarkdownConverter";
import {
  FileTextIcon,
  LockIcon,
  MusicIcon,
  ShieldIcon,
  TimerIcon,
  WandSparklesIcon,
  ZapIcon,
} from "./components/icons";

export default function App() {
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
          <span className="topbar__badge">Gratis · sin registro</span>
        </div>
      </header>

      <section className="hero">
        <div className="container">
          <span className="hero__eyebrow">
            <span className="hero__eyebrow-dot" aria-hidden="true" />
            Todo en un solo lugar
          </span>
          <h1 className="hero__title">
            Conversor de archivos <span className="hero__title-accent">al instante</span>
          </h1>
          <p className="hero__subtitle">
            Audio, documentos e imágenes, procesados en segundo plano y listos para
            descargar. Sin cuentas, sin complicaciones.
          </p>
          <div className="hero__pills">
            <span className="pill">
              <MusicIcon />
              Audio
            </span>
            <span className="pill">
              <FileTextIcon />
              Documentos
            </span>
            <span className="pill">
              <WandSparklesIcon />
              Imágenes
            </span>
            <span className="pill">
              <FileTextIcon />
              PDF
            </span>
            <span className="pill">
              <FileTextIcon />
              Markdown
            </span>
          </div>
        </div>
      </section>

      <main className="container">
        <div className="tools">
          <AudioConverter />
          <DocumentConverter />
          <ImageBackgroundRemover />
          <PdfTools />
          <ImagesConverter />
          <MarkdownConverter />
        </div>
      </main>

      <footer className="site-footer">
        <div className="container site-footer__inner">
          <span>© {new Date().getFullYear()} Zuapi</span>
          <div className="site-footer__points">
            <span>
              <ShieldIcon />
              Privado
            </span>
            <span>
              <TimerIcon />
              Procesado en segundo plano
            </span>
            <span>
              <LockIcon />
              Archivos eliminados automáticamente
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
