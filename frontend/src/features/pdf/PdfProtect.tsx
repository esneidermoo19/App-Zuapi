import { useState } from "react";
import Dropzone from "../../components/Dropzone";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import { AlertCircleIcon, CheckIcon, DownloadIcon, LockIcon } from "../../components/icons";
import { useConversionJob } from "../../hooks/useConversionJob";
import WatermarkPreview, { type WatermarkLayout } from "./WatermarkPreview";

type Mode = "protect" | "unlock" | "watermark";

const MODES: { id: Mode; label: string; action: string }[] = [
  { id: "protect", label: "Poner contraseña", action: "Poner contraseña" },
  { id: "unlock", label: "Quitar contraseña", action: "Quitar contraseña" },
  { id: "watermark", label: "Marca de agua", action: "Agregar marca" },
];

const LAYOUTS: { id: WatermarkLayout; label: string }[] = [
  { id: "center", label: "Centro" },
  { id: "tile", label: "Repetida" },
  { id: "corner", label: "Esquina" },
];

const FAILURES: Record<string, string> = {
  wrong_password: "La contraseña no es correcta. Revísala e inténtalo de nuevo.",
  not_protected: "Este PDF no tiene contraseña, ya puedes usarlo tal como está.",
  pdf_protected: "Este PDF ya está protegido. Quítale primero la contraseña.",
  invalid_file: "El archivo no es un PDF válido.",
};

function failureMessage(code: string | null | undefined): string {
  if (code && FAILURES[code]) return FAILURES[code];
  return code ? `La operación falló (${code}).` : "La operación no se pudo completar.";
}

interface PdfProtectProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

export default function PdfProtect({ pollIntervalMs, maxPollAttempts }: PdfProtectProps) {
  const [mode, setMode] = useState<Mode>("protect");
  const [file, setFile] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [text, setText] = useState("");
  const [icon, setIcon] = useState(true);
  const [layout, setLayout] = useState<WatermarkLayout>("center");
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  /** Aplica un cambio y descarta el resultado anterior, que ya no corresponde. */
  const change = (apply: () => void) => {
    apply();
    job.reset();
  };

  const changeMode = (next: Mode) =>
    change(() => {
      setMode(next);
      setPassword("");
      setShowPassword(false);
    });

  const mark = text.trim();
  const ready = mode === "watermark" ? icon || mark !== "" : password !== "";
  const canSubmit = !job.busy && file !== null && ready;

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit || !file) return;

    const formData = new FormData();
    formData.append("file", file);
    if (mode === "watermark") {
      if (mark) formData.append("text", mark);
      formData.append("icon", String(icon));
      formData.append("layout", layout);
    } else {
      formData.append("password", password);
    }
    void job.submit(`/api/v1/pdf/${mode}`, formData);
  };

  return (
    <section className="tool-card" aria-label="Proteger PDF">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--pdf">
          <LockIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Proteger PDF</h2>
          <p>Ponle o quítale la contraseña, o agrégale una marca de agua.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <fieldset className="segmented segmented--three">
          <legend className="visually-hidden">Operación</legend>
          {MODES.map((option) => (
            <label
              key={option.id}
              className={`segmented__option${mode === option.id ? " segmented__option--active" : ""}`}
            >
              <input
                className="visually-hidden"
                type="radio"
                name="pdf-protect-mode"
                value={option.id}
                checked={mode === option.id}
                onChange={() => changeMode(option.id)}
              />
              {option.label}
            </label>
          ))}
        </fieldset>

        <div className="field">
          <Dropzone
            id="pdf-protect-file"
            label="Archivo PDF"
            hint="PDF · hasta 50 MB"
            accept=".pdf,application/pdf"
            onFile={(next) => change(() => setFile(next))}
          />
          {file && (
            <p className="field__file">
              <CheckIcon />
              {file.name}
            </p>
          )}
        </div>

        {mode === "watermark" ? (
          <div className="watermark-options">
            <div className="watermark-options__fields">
              <label className="check">
                <input
                  type="checkbox"
                  checked={icon}
                  onChange={(event) => change(() => setIcon(event.target.checked))}
                />
                Icono de Zuapi
              </label>
              <div className="field">
                <label className="field__label" htmlFor="pdf-watermark-text">
                  Texto (opcional)
                </label>
                <input
                  id="pdf-watermark-text"
                  className="select text-input"
                  type="text"
                  maxLength={60}
                  placeholder="Ej. Confidencial"
                  value={text}
                  onChange={(event) => change(() => setText(event.target.value))}
                />
              </div>
              <fieldset className="segmented segmented--three">
                <legend className="visually-hidden">Posición</legend>
                {LAYOUTS.map((option) => (
                  <label
                    key={option.id}
                    className={`segmented__option${layout === option.id ? " segmented__option--active" : ""}`}
                  >
                    <input
                      className="visually-hidden"
                      type="radio"
                      name="pdf-watermark-layout"
                      value={option.id}
                      checked={layout === option.id}
                      onChange={() => change(() => setLayout(option.id))}
                    />
                    {option.label}
                  </label>
                ))}
              </fieldset>
            </div>
            <WatermarkPreview text={mark} icon={icon} layout={layout} />
          </div>
        ) : (
          <div className="field">
            <label className="field__label" htmlFor="pdf-password">
              {mode === "protect" ? "Contraseña nueva" : "Contraseña actual"}
            </label>
            <div className="password-row">
              <input
                id="pdf-password"
                className="select text-input"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "protect" ? "new-password" : "off"}
                maxLength={40}
                value={password}
                onChange={(event) => change(() => setPassword(event.target.value))}
              />
              <button
                type="button"
                className="password-row__toggle"
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? "Ocultar" : "Mostrar"}
              </button>
            </div>
            <p className="field__note">
              {mode === "protect"
                ? "Guárdala bien: no la conservamos y sin ella el PDF no se puede abrir."
                : "Escribe la contraseña con la que abres el PDF."}
            </p>
          </div>
        )}

        <button className="btn btn--primary" type="submit" disabled={!canSubmit}>
          {job.busy && <Spinner />}
          {MODES.find((option) => option.id === mode)?.action}
        </button>
      </form>

      <div className="tool-card__footer">
        {job.busy && job.status && (
          <div className="status-row" role="status">
            <Spinner />
            <StatusBadge status={job.status} />
          </div>
        )}
        {job.error && (
          <p className="alert" role="alert">
            <AlertCircleIcon />
            <span>{job.error}</span>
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
