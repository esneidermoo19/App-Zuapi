import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import AudioConverter from "./AudioConverter";

function reply(status: number, body: unknown) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

function chooseFileAndConvert() {
  const input = screen.getByLabelText("Archivo de audio");
  const file = new File(["datos"], "ejemplo.mp3", { type: "audio/mpeg" });
  fireEvent.change(input, { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));
}

function stuckJobFetch() {
  const fn = vi.fn(async (url: RequestInfo | URL) => {
    if (String(url).endsWith("/api/v1/audio/convert")) {
      return reply(202, { job_id: "lento", status: "queued" });
    }
    return reply(200, { job_id: "lento", status: "processing" });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

const esperar = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

afterEach(() => {
  vi.unstubAllGlobals();
});

test("deja de consultar y avisa cuando el job tarda demasiado", async () => {
  const fetchMock = stuckJobFetch();
  render(<AudioConverter pollIntervalMs={5} maxPollAttempts={3} />);
  chooseFileAndConvert();

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/demasiado/i);

  const llamadas = fetchMock.mock.calls.length;
  await esperar(80);
  expect(fetchMock.mock.calls.length).toBe(llamadas);
  expect(llamadas).toBeLessThanOrEqual(4);
});

test("no sigue consultando despues de desmontar el componente", async () => {
  const fetchMock = stuckJobFetch();
  const { unmount } = render(
    <AudioConverter pollIntervalMs={5} maxPollAttempts={1000} />,
  );
  chooseFileAndConvert();

  await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(3));
  unmount();

  const llamadas = fetchMock.mock.calls.length;
  await esperar(80);
  expect(fetchMock.mock.calls.length).toBeLessThanOrEqual(llamadas + 1);
});

test("muestra un error cuando no hay conexion con el servidor", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }),
  );
  render(<AudioConverter pollIntervalMs={5} />);
  chooseFileAndConvert();

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/servidor/i);
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Convertir" })).toBeEnabled(),
  );
});