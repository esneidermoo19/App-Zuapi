import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import MarkdownConverter from "./MarkdownConverter";

type Reply = { status: number; body: unknown };

function mockFetch(handler: (url: string) => Reply) {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const { status, body } = handler(String(url));
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function chooseFile(name = "datos.xlsx") {
  fireEvent.change(screen.getByLabelText("Archivo (Excel, PDF o Word)"), {
    target: { files: [new File(["datos"], name)] },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("el boton esta deshabilitado sin archivo", () => {
  render(<MarkdownConverter pollIntervalMs={10} />);
  expect(screen.getByRole("button", { name: "Convertir a Markdown" })).toBeDisabled();
});

test("conversion exitosa: envia el archivo y muestra Descargar", async () => {
  const fetchMock = mockFetch((url) =>
    url.endsWith("/api/v1/markdown/convert")
      ? { status: 202, body: { job_id: "abc", status: "queued" } }
      : { status: 200, body: { job_id: "abc", status: "done" } },
  );
  render(<MarkdownConverter pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Convertir a Markdown" }));

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/markdown/convert");
  expect((init?.body as FormData).get("file")).toBeInstanceOf(File);
});

test("PDF sin texto: muestra un mensaje claro", async () => {
  mockFetch((url) =>
    url.endsWith("/api/v1/markdown/convert")
      ? { status: 202, body: { job_id: "x", status: "queued" } }
      : { status: 200, body: { job_id: "x", status: "failed", error: "no_text_found" } },
  );
  render(<MarkdownConverter pollIntervalMs={10} />);
  chooseFile("escaneo.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir a Markdown" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "El PDF no tiene texto (puede ser un escaneo)",
  );
});

test("avisa que el PDF tiene contrasena", async () => {
  mockFetch((url) =>
    url.endsWith("/api/v1/markdown/convert")
      ? { status: 202, body: { job_id: "x", status: "queued" } }
      : { status: 200, body: { job_id: "x", status: "failed", error: "password_protected" } },
  );
  render(<MarkdownConverter pollIntervalMs={10} />);
  chooseFile("privado.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir a Markdown" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/tiene contraseña/);
});

test("sin conexion con el servidor", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }),
  );
  render(<MarkdownConverter pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Convertir a Markdown" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/servidor/);
});
