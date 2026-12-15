import { useState } from "react";
import { UploadIcon } from "./icons";

interface DropzoneProps {
  id: string;
  label: string;
  hint: string;
  accept: string;
  onFile: (file: File | null) => void;
}

export default function Dropzone({ id, label, hint, accept, onFile }: DropzoneProps) {
  const [dragging, setDragging] = useState(false);

  return (
    <>
      <label
        className={`dropzone${dragging ? " dropzone--drag" : ""}`}
        data-hint={hint}
        htmlFor={id}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          onFile(event.dataTransfer.files?.[0] ?? null);
        }}
      >
        <span className="dropzone__icon" aria-hidden="true">
          <UploadIcon />
        </span>
        <span className="dropzone__label">{label}</span>
      </label>
      <input
        className="visually-hidden"
        id={id}
        type="file"
        accept={accept}
        onChange={(event) => onFile(event.target.files?.[0] ?? null)}
      />
    </>
  );
}
