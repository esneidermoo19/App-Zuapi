import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import ImagesConverter from "./ImagesConverter";

type Reply = { status: number; body: unknown };

function mockFetch(handler: (url: string) => Reply) {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const { status, body } = handler(String(url));
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function doneJob(endpoint: string) {
  return mockFetch((url) =>
    url.endsWith(endpoint)
      ? { status: 202, body: { job_id: "abc", status: "queued" } }
      : { status: 200, body: { job_id: "abc", status: "done" } },
  );
}

function addPhotos(...names: string[]) {
  const files = names.map((name) => new File(["datos"], name, { type: "image/jpeg" }));
  fireEvent.change(screen.getByLabelText("Fotos"), { target: { files } });
}

function chooseTarget(value: "pdf" | "docx") {
  fireEvent.change(screen.getByLabelText("Formato de salida"), { target: { value } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("el boton Convertir esta deshabilitado sin fotos", () => {
  render(<ImagesConverter pollIntervalMs={10} />);
  expect(screen.getByRole("button", { name: "Convertir" })).toBeDisabled();
});

test("ordenar las fotos cambia el orden de envio", async () => {
  const fetchMock = doneJob("/api/v1/images/to-pdf");
  render(<ImagesConverter pollIntervalMs={10} />);
  addPhotos("1.jpg", "2.jpg");
  fireEvent.click(screen.getByRole("button", { name: "Subir 2.jpg" }));

  const list = screen.getByRole("list", { name: "Orden de las fotos" });
  expect(within(list).getAllByRole("listitem")[0]).toHaveTextContent("2.jpg");

  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));
  await screen.findByRole("link", { name: "Descargar" });
  const sent = (fetchMock.mock.calls[0][1]?.body as FormData).getAll("files") as File[];
  expect(sent.map((file) => file.name)).toEqual(["2.jpg", "1.jpg"]);
});

test("fotos a PDF: envia a /images/to-pdf y muestra Descargar", async () => {
  const fetchMock = doneJob("/api/v1/images/to-pdf");
  render(<ImagesConverter pollIntervalMs={10} />);
  addPhotos("foto.jpg");
  chooseTarget("pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  expect(String(fetchMock.mock.calls[0][0])).toBe("/api/v1/images/to-pdf");
});

test("fotos a Word: envia a /images/to-docx y muestra el aviso de OCR", async () => {
  const fetchMock = doneJob("/api/v1/images/to-docx");
  render(<ImagesConverter pollIntervalMs={10} />);
  addPhotos("pagina.jpg");
  chooseTarget("docx");
  expect(
    screen.getByText("Funciona mejor con fotos nitidas de texto impreso."),
  ).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));
  await screen.findByRole("link", { name: "Descargar" });
  expect(String(fetchMock.mock.calls[0][0])).toBe("/api/v1/images/to-docx");
});

test("foto sin texto: muestra un mensaje claro", async () => {
  mockFetch((url) =>
    url.endsWith("/api/v1/images/to-docx")
      ? { status: 202, body: { job_id: "x", status: "queued" } }
      : { status: 200, body: { job_id: "x", status: "failed", error: "no_text_found" } },
  );
  render(<ImagesConverter pollIntervalMs={10} />);
  addPhotos("paisaje.jpg");
  chooseTarget("docx");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "No se encontro texto en las fotos",
  );
});

test("sin conexion con el servidor", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }),
  );
  render(<ImagesConverter pollIntervalMs={10} />);
  addPhotos("foto.jpg");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/servidor/);
});
