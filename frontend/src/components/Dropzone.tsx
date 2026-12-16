import { useState } from "react";
import { UploadIcon } from "./icons";

interface DropzoneProps {
  id: string;
  label: string;
  hint: string;
  accept: string;
  onFile?: (file: File | null) => void;
  /** Con multiple, recibe todos los archivos soltados o elegidos, en orden. */
  onFiles?: (files: File[]) => void;
  multiple?: boolean;
}

export default function Dropzone({
  id,
  label,
  hint,
  accept,
  onFile,
  onFiles,
  multiple = false,
}: DropzoneProps) {
  const [dragging, setDragging] = useState(false);

  const deliver = (list: FileList | null | undefined) => {
    const files = Array.from(list ?? []);
    if (multiple) {
      onFiles?.(files);
    } else {
      onFile?.(files[0] ?? null);
    }
  };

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
          deliver(event.dataTransfer.files);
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
        multiple={multiple}
        onChange={(event) => {
          deliver(event.target.files);
          if (multiple) event.target.value = "";
        }}
      />
    </>
  );
}
