<#
 screenshot.ps1 - screenshot of the primary display WITHOUT the Windows taskbar.
 Captures Screen.WorkingArea (the screen minus the taskbar) after a delay and saves
 docs/lab_3/img/shot_<yyyyMMdd_HHmmss>.png. Run as the VS Code task "LR3: screenshot".
#>
param([int]$Delay = 3, [string]$Name = '')
Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public static class Dpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
[void][Dpi]::SetProcessDPIAware()          # real pixels, not DPI-scaled
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Start-Sleep -Seconds $Delay
$wa = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$bmp = New-Object System.Drawing.Bitmap $wa.Width, $wa.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($wa.Location, [System.Drawing.Point]::Empty, $wa.Size)
$dir = Join-Path (Split-Path -Parent $PSScriptRoot) 'docs\lab_3\img'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
if (-not $Name) { $Name = 'shot_' + (Get-Date -Format 'yyyyMMdd_HHmmss') }
$out = Join-Path $dir ($Name + '.png')
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Host ("saved {0} ({1}x{2}, taskbar excluded)" -f $out, $wa.Width, $wa.Height)
