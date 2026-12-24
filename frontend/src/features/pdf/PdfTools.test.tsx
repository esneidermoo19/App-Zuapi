import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import PdfTools from "./PdfTools";

type Reply = { status: number; body: unknown };

function mockFetch(handler: (url: string, init?: RequestInit) => Reply) {
  const fn = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    const { status, body } = handler(String(url), init);
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function addMergeFiles(...names: string[]) {
  const input = screen.getByLabelText("Archivos para unir");
  const files = names.map((name) => new File(["datos"], name));
  fireEvent.change(input, { target: { files } });
}

function chooseSplitFile(name = "informe.pdf") {
  fireEvent.click(screen.getByRole("radio", { name: "Dividir" }));
  const input = screen.getByLabelText("PDF para dividir");
  fireEvent.change(input, { target: { files: [new File(["datos"], name)] } });
}

function listedNames(): string[] {
  const list = screen.getByRole("list", { name: "Orden de los archivos" });
  return within(list)
    .getAllByRole("listitem")
    .map((item) => item.textContent?.replace(/[↑↓×✓]/g, "").trim() ?? "");
}

function doneJob(endpoint: string) {
  return mockFetch((url) => {
    if (url.endsWith(endpoint)) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    return { status: 200, body: { job_id: "abc", status: "done" } };
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("muestra las opciones Unir y Dividir", () => {
  render(<PdfTools pollIntervalMs={10} />);
  expect(screen.getByRole("radio", { name: "Unir" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Dividir" })).not.toBeChecked();
});

test("unir: boton deshabilitado con menos de dos archivos", () => {
  render(<PdfTools pollIntervalMs={10} />);
  addMergeFiles("a.pdf");
  expect(screen.getByRole("button", { name: "Unir" })).toBeDisabled();
});

test("unir: ordenar los archivos y enviarlos en ese orden", async () => {
  const fetchMock = doneJob("/api/v1/pdf/merge");
  render(<PdfTools pollIntervalMs={10} />);
  addMergeFiles("a.pdf", "b.pdf", "foto.jpg");

  fireEvent.click(screen.getByRole("button", { name: "Subir foto.jpg" }));
  fireEvent.click(screen.getByRole("button", { name: "Subir foto.jpg" }));
  expect(listedNames()).toEqual(["foto.jpg", "a.pdf", "b.pdf"]);

  fireEvent.click(screen.getByRole("button", { name: "Unir" }));
  await screen.findByRole("link", { name: "Descargar" });

  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/pdf/merge");
  expect(init?.method).toBe("POST");
  const sent = (init?.body as FormData).getAll("files") as File[];
  expect(sent.map((file) => file.name)).toEqual(["foto.jpg", "a.pdf", "b.pdf"]);
});

test("unir: quitar un archivo de la lista", () => {
  render(<PdfTools pollIntervalMs={10} />);
  addMergeFiles("a.pdf", "b.pdf", "c.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Quitar b.pdf" }));
  expect(listedNames()).toEqual(["a.pdf", "c.pdf"]);
  expect(screen.getByRole("button", { name: "Unir" })).toBeEnabled();
});

test("dividir por cada pagina: envia el archivo sin rangos", async () => {
  const fetchMock = doneJob("/api/v1/pdf/split");
  render(<PdfTools pollIntervalMs={10} />);
  chooseSplitFile();
  fireEvent.click(screen.getByRole("button", { name: "Dividir" }));
  await screen.findByRole("link", { name: "Descargar" });

  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/pdf/split");
  const body = init?.body as FormData;
  expect(body.get("file")).toBeInstanceOf(File);
  expect(body.has("ranges")).toBe(false);
});

test("dividir por rangos: envia el archivo y los rangos", async () => {
  const fetchMock = doneJob("/api/v1/pdf/split");
  render(<PdfTools pollIntervalMs={10} />);
  chooseSplitFile();
  fireEvent.change(screen.getByLabelText("Rangos"), { target: { value: "1-3,4-10" } });
  fireEvent.click(screen.getByRole("button", { name: "Dividir" }));

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  expect((fetchMock.mock.calls[0][1]?.body as FormData).get("ranges")).toBe("1-3,4-10");
});

test("rangos invalidos: muestra el mensaje del servidor", async () => {
  mockFetch(() => ({
    status: 422,
    body: { detail: { code: "invalid_ranges", message: "Rangos no validos: '3-1'." } },
  }));
  render(<PdfTools pollIntervalMs={10} />);
  chooseSplitFile();
  fireEvent.change(screen.getByLabelText("Rangos"), { target: { value: "3-1" } });
  fireEvent.click(screen.getByRole("button", { name: "Dividir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("Rangos no validos: '3-1'.");
});

test("rango fuera del documento: muestra un mensaje claro", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/pdf/split")) {
      return { status: 202, body: { job_id: "x", status: "queued" } };
    }
    return { status: 200, body: { job_id: "x", status: "failed", error: "page_out_of_range" } };
  });
  render(<PdfTools pollIntervalMs={10} />);
  chooseSplitFile();
  fireEvent.click(screen.getByRole("button", { name: "Dividir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "El rango incluye paginas que no existen",
  );
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});

test("avisa que el PDF tiene contrasena", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/pdf/split")) {
      return { status: 202, body: { job_id: "x", status: "queued" } };
    }
    return { status: 200, body: { job_id: "x", status: "failed", error: "password_protected" } };
  });
  render(<PdfTools pollIntervalMs={10} />);
  chooseSplitFile();
  fireEvent.click(screen.getByRole("button", { name: "Dividir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/tiene contraseña/);
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});

test("sin conexion con el servidor", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }),
  );
  render(<PdfTools pollIntervalMs={10} />);
  addMergeFiles("a.pdf", "b.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Unir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/servidor/);
  expect(screen.getByRole("button", { name: "Unir" })).toBeEnabled();
});
