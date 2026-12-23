//go:build windows

// Zuapi para Windows: una ventana propia (WebView2) que abre zuapi.ttr.lat.
package main

import (
	"os"
	"path/filepath"

	webview2 "github.com/jchv/go-webview2"
	"github.com/jchv/go-webview2/webviewloader"
	"golang.org/x/sys/windows"
)

const (
	appURL = "https://zuapi.ttr.lat/"
	// Tamano de la ventana a escala 100 %.
	width, height       = 1200, 820
	minWidth, minHeight = 420, 560
	baseDPI             = 96
)

func main() {
	// Windows 11 y Windows 10 al dia traen WebView2. Si falta, se usa el navegador.
	if version, err := webviewloader.GetInstalledVersion(); err != nil || version == "" {
		openInBrowser()
		return
	}

	scale := systemScale()
	screenWidth, screenHeight := screenSize()
	w := webview2.NewWithOptions(webview2.WebViewOptions{
		DataPath:  filepath.Join(os.Getenv("LOCALAPPDATA"), "Zuapi", "WebView2"),
		AutoFocus: true,
		WindowOptions: webview2.WindowOptions{
			Title:  "Zuapi",
			Width:  uint(min(scale(width), screenWidth*9/10)),
			Height: uint(min(scale(height), screenHeight*17/20)),
			IconId: 1,
			Center: true,
		},
	})
	if w == nil {
		openInBrowser()
		return
	}
	defer w.Destroy()

	w.SetSize(scale(minWidth), scale(minHeight), webview2.HintMin)
	// La web oculta la seccion de descargas cuando ya esta dentro de la app.
	w.Init("window.__ZUAPI_APP__ = true;")
	w.Navigate(appURL)
	w.Run()
}

func systemScale() func(int) int {
	dpi := uintptr(baseDPI)
	getDPI := windows.NewLazySystemDLL("user32.dll").NewProc("GetDpiForSystem")
	if getDPI.Find() == nil {
		if value, _, _ := getDPI.Call(); value != 0 {
			dpi = value
		}
	}
	return func(size int) int { return size * int(dpi) / baseDPI }
}

// screenSize evita que la ventana salga mas grande que la pantalla en portatiles pequenos.
func screenSize() (int, int) {
	const smCXScreen, smCYScreen = 0, 1
	metrics := windows.NewLazySystemDLL("user32.dll").NewProc("GetSystemMetrics")
	cx, _, _ := metrics.Call(smCXScreen)
	cy, _, _ := metrics.Call(smCYScreen)
	return int(cx), int(cy)
}

func openInBrowser() {
	verb, _ := windows.UTF16PtrFromString("open")
	url, _ := windows.UTF16PtrFromString(appURL)
	_ = windows.ShellExecute(0, verb, url, nil, nil, windows.SW_SHOWNORMAL)
}
