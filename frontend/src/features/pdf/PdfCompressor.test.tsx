import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import PdfCompressor from "./PdfCompressor";

const MB = 1024 * 1024;

function mockJob(result: Record<string, unknown>) {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const created = String(url).endsWith("/api/v1/pdf/compress");
    const body = created ? { job_id: "abc", status: "queued" } : { job_id: "abc", ...result };
    return { ok: true, status: created ? 202 : 200, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function chooseFile(size = 10 * MB) {
  const file = new File(["datos"], "escaneo.pdf");
  Object.defineProperty(file, "size", { value: size });
  fireEvent.change(screen.getByLabelText("PDF para comprimir"), { target: { files: [file] } });
}

function compress(size?: number) {
  render(<PdfCompressor pollIntervalMs={10} />);
  chooseFile(size);
  fireEvent.click(screen.getByRole("button", { name: "Comprimir" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("sin archivo: boton deshabilitado y nivel Recomendada elegido", () => {
  render(<PdfCompressor />);
  expect(screen.getByRole("button", { name: "Comprimir" })).toBeDisabled();
  expect(screen.getAllByRole("radio")).toHaveLength(3);
  expect(screen.getByRole("radio", { name: "Mejor calidad" })).not.toBeChecked();
  expect(screen.getByRole("radio", { name: "Recomendada" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Menor peso" })).not.toBeChecked();
});

test("envia el archivo y el nivel elegido", async () => {
  const fetchMock = mockJob({ status: "done", result_size: MB });
  render(<PdfCompressor pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("radio", { name: "Menor peso" }));
  fireEvent.click(screen.getByRole("button", { name: "Comprimir" }));
  await screen.findByRole("link", { name: "Descargar" });

  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/pdf/compress");
  expect(init?.method).toBe("POST");
  const body = init?.body as FormData;
  expect(body.get("file")).toBeInstanceOf(File);
  expect(body.get("level")).toBe("high");
});

test("compresion exitosa: muestra cuanto bajo y el enlace de descarga", async () => {
  mockJob({ status: "done", result_size: 2.5 * MB });
  compress();
  expect(await screen.findByText("De 10 MB a 2,5 MB (75 % menos)")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Descargar" })).toHaveAttribute(
    "href",
    "/api/v1/jobs/abc/download",
  );
  expect(screen.queryByText(/más de 25 MB/)).not.toBeInTheDocument();
});

test("el PDF no se puede reducir", async () => {
  mockJob({ status: "done", result_size: 10 * MB });
  compress();
  expect(await screen.findByText(/ya estaba optimizado/)).toBeInTheDocument();
});

test("avisa si el resultado sigue siendo pesado para el correo", async () => {
  mockJob({ status: "done", result_size: 30 * MB });
  compress(45 * MB);
  expect(await screen.findByText(/más de 25 MB/)).toBeInTheDocument();
});

test("PDF protegido con contrasena", async () => {
  mockJob({ status: "failed", error: "password_protected" });
  compress();
  expect(await screen.findByRole("alert")).toHaveTextContent(/contraseña/);
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});

test("sin conexion con el servidor", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }),
  );
  compress();
  expect(await screen.findByRole("alert")).toHaveTextContent(/servidor/);
});
