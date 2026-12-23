# Instala Zuapi en silencio, lo abre, comprueba que la ventana sigue abierta, guarda una captura
# y lo desinstala.
$ErrorActionPreference = "Stop"

Start-Process "frontend\public\descargas\Zuapi-Setup.exe" -ArgumentList "/S" -Wait
$dir = Join-Path $env:LOCALAPPDATA "Programs\Zuapi"
$app = Start-Process (Join-Path $dir "Zuapi.exe") -PassThru
Start-Sleep -Seconds 20
$app.Refresh()
if ($app.HasExited) { throw "Zuapi se cerro solo (codigo $($app.ExitCode))" }
if ($app.MainWindowTitle -ne "Zuapi") { throw "No aparecio la ventana de Zuapi" }

Add-Type -Namespace Win32 -Name Window -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, int[] rect);
"@
$rect = New-Object int[] 4
[Win32.Window]::GetWindowRect($app.MainWindowHandle, $rect) | Out-Null

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bitmap.Save((Join-Path $PWD "captura-windows.png"))

if ($rect[0] -lt 0 -or $rect[1] -lt 0 -or $rect[2] -gt $bounds.Width -or $rect[3] -gt $bounds.Height) {
  throw "La ventana no cabe en la pantalla: $rect"
}

$app.CloseMainWindow() | Out-Null
$app.WaitForExit(10000) | Out-Null
Start-Process (Join-Path $dir "Desinstalar.exe") -ArgumentList "/S" -Wait
Start-Sleep -Seconds 5
if (Test-Path (Join-Path $dir "Zuapi.exe")) { throw "La desinstalacion dejo Zuapi.exe" }
