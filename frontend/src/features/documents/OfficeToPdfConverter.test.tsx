import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import OfficeToPdfConverter from "./OfficeToPdfConverter";

function mockJob(result: { status: string; error?: string }) {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const created = String(url).endsWith("/convert");
    return {
      ok: true,
      status: created ? 202 : 200,
      json: async () => ({ job_id: "abc", ...(created ? { status: "queued" } : result) }),
    };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function chooseAndConvert(name: string) {
  render(<OfficeToPdfConverter pollIntervalMs={5} />);
  fireEvent.change(screen.getByLabelText("Archivo de Word o Excel"), {
    target: { files: [new File(["datos"], name)] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Convertir a PDF" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("el boton esta deshabilitado sin archivo", () => {
  render(<OfficeToPdfConverter />);
  expect(screen.getByRole("button", { name: "Convertir a PDF" })).toBeDisabled();
});

test("acepta los formatos nuevos y antiguos de Word y Excel", () => {
  render(<OfficeToPdfConverter />);
  const accept = screen.getByLabelText("Archivo de Word o Excel").getAttribute("accept");
  expect(accept?.split(",")).toEqual(
    expect.arrayContaining([".docx", ".doc", ".xlsx", ".xls"]),
  );
});

test("conversion exitosa: envia el archivo y muestra Descargar", async () => {
  const fetchMock = mockJob({ status: "done" });
  chooseAndConvert("ventas.xlsx");

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/documents/convert");
  expect((init?.body as FormData).get("file")).toBeInstanceOf(File);
});

test.each([
  ["invalid_file", /no es un Word o Excel válido/],
  ["password_protected", /tiene contraseña/],
  ["file_too_complex", /demasiado grande/],
  ["timeout", /tardo demasiado/],
])("explica el fallo %s", async (error, message) => {
  mockJob({ status: "failed", error });
  chooseAndConvert("ventas.xlsx");

  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});
