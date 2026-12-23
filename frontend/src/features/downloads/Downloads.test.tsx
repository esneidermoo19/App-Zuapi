import { fireEvent, render, screen, within } from "@testing-library/react";
import App from "../../App";

const originalUserAgent = navigator.userAgent;

function setUserAgent(value: string) {
  Object.defineProperty(navigator, "userAgent", { value, configurable: true });
}

afterEach(() => {
  setUserAgent(originalUserAgent);
  delete window.__ZUAPI_APP__;
  window.history.replaceState(null, "", "/");
});

test("la tarjeta de Windows enlaza al instalador", () => {
  render(<App />);
  const card = screen.getByRole("article", { name: "Windows" });
  expect(within(card).getByRole("link", { name: /descargar para windows/i })).toHaveAttribute(
    "href",
    "/descargas/Zuapi-Setup.exe",
  );
});

test("la tarjeta de Android enlaza al APK", () => {
  render(<App />);
  const card = screen.getByRole("article", { name: "Android" });
  expect(within(card).getByRole("link", { name: /descargar apk/i })).toHaveAttribute(
    "href",
    "/descargas/Zuapi.apk",
  );
});

test("la tarjeta de iPhone explica la instalacion desde Safari y no ofrece archivo", () => {
  render(<App />);
  const card = screen.getByRole("article", { name: "iPhone y iPad" });
  expect(within(card).getByText(/en safari\./i)).toBeInTheDocument();
  expect(within(card).getByText(/añadir a pantalla de inicio/i)).toBeInTheDocument();
  expect(within(card).queryByRole("link")).toBeNull();
});

test.each([
  ["Android", "Mozilla/5.0 (Linux; Android 14; Pixel 8) Chrome/130 Mobile"],
  ["Windows", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130"],
  ["iPhone y iPad", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1"],
])("destaca solo la tarjeta de %s segun el dispositivo", (name, userAgent) => {
  setUserAgent(userAgent);
  render(<App />);
  const tags = screen.getAllByText("Tu dispositivo");
  expect(tags).toHaveLength(1);
  expect(screen.getByRole("article", { name })).toContainElement(tags[0]);
});

test("ir a las descargas no cambia la herramienta elegida", () => {
  render(<App />);
  fireEvent.click(screen.getByRole("tab", { name: /unir o dividir pdf/i }));
  expect(screen.getByRole("link", { name: /descargar la app/i })).toHaveAttribute(
    "href",
    "#descargar",
  );

  window.history.replaceState(null, "", "#descargar");
  fireEvent(window, new HashChangeEvent("hashchange"));

  expect(screen.getByRole("tab", { name: /unir o dividir pdf/i })).toHaveAttribute(
    "aria-selected",
    "true",
  );
});

test.each([
  ["Android", () => setUserAgent("Mozilla/5.0 (Linux; Android 14) ZuapiApp/1.0")],
  ["Windows", () => void (window.__ZUAPI_APP__ = true)],
])("dentro de la app de %s no se ofrece la descarga", (_name, openInApp) => {
  openInApp();
  render(<App />);
  expect(screen.queryByRole("region", { name: "Descarga Zuapi" })).toBeNull();
  expect(screen.queryByRole("link", { name: /descargar la app/i })).toBeNull();
});
