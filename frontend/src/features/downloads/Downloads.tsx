import type { ReactNode } from "react";
import { DownloadIcon, MonitorIcon, ShareIcon, SmartphoneIcon } from "../../components/icons";
import { detectPlatform, type Platform } from "./platform";

interface CardProps {
  platform: Platform;
  current: Platform | null;
  title: string;
  requirement: string;
  icon: ReactNode;
  children: ReactNode;
}

function DownloadCard({ platform, current, title, requirement, icon, children }: CardProps) {
  const titleId = `descarga-${platform}`;
  const isCurrent = platform === current;
  return (
    <article
      className={`download-card${isCurrent ? " download-card--current" : ""}`}
      aria-labelledby={titleId}
    >
      <div className="download-card__head">
        <span className="download-card__icon">{icon}</span>
        <div>
          <h3 className="download-card__title" id={titleId}>
            {title}
          </h3>
          <p className="download-card__requirement">{requirement}</p>
        </div>
        {isCurrent && <span className="download-card__tag">Tu dispositivo</span>}
      </div>
      {children}
    </article>
  );
}

export default function Downloads() {
  const current = detectPlatform();

  return (
    <section className="downloads" id="descargar" aria-labelledby="descargar-titulo">
      <div className="container">
        <h2 className="downloads__title" id="descargar-titulo">
          Descarga Zuapi
        </h2>
        <p className="downloads__subtitle">
          Las mismas herramientas, con su propio icono en tu PC o en tu móvil. Necesita internet y
          se mantiene al día sola.
        </p>

        <div className="downloads__grid">
          <DownloadCard
            platform="windows"
            current={current}
            title="Windows"
            requirement="Windows 10 u 11"
            icon={<MonitorIcon />}
          >
            <a className="btn btn--primary" href="/descargas/Zuapi-Setup.exe" download>
              <DownloadIcon />
              Descargar para Windows
            </a>
            <ol className="download-card__steps">
              <li>Abre el archivo descargado.</li>
              <li>
                Si Windows muestra un aviso, pulsa «Más información» y «Ejecutar de todas formas».
              </li>
            </ol>
            <p className="download-card__note">
              ¿Mac o Linux? Abre Zuapi en Chrome o Edge y elige «Instalar Zuapi» en el menú.
            </p>
          </DownloadCard>

          <DownloadCard
            platform="android"
            current={current}
            title="Android"
            requirement="Android 8 o posterior"
            icon={<SmartphoneIcon />}
          >
            <a className="btn btn--primary" href="/descargas/Zuapi.apk" download>
              <DownloadIcon />
              Descargar APK
            </a>
            <ol className="download-card__steps">
              <li>Abre el APK descargado.</li>
              <li>Si te lo pide, permite instalar aplicaciones desde tu navegador.</li>
              <li>Pulsa «Instalar».</li>
            </ol>
          </DownloadCard>

          <DownloadCard
            platform="ios"
            current={current}
            title="iPhone y iPad"
            requirement="Se instala desde Safari, sin archivo"
            icon={<ShareIcon />}
          >
            <ol className="download-card__steps">
              <li>Abre zuapi.ttr.lat en Safari.</li>
              <li>Pulsa el botón Compartir.</li>
              <li>Elige «Añadir a pantalla de inicio» y confirma.</li>
            </ol>
            <p className="download-card__note">Apple no permite instalar archivos APK.</p>
          </DownloadCard>
        </div>
      </div>
    </section>
  );
}
