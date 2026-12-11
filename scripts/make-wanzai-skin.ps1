# Builds the WanZai (顽崽) sprite skin pack from a transparent PNG source.
# Usage: pwsh -File scripts/make-wanzai-skin.ps1 -Source <png> [-OutDir <dir>]
param(
  [Parameter(Mandatory = $true)][string]$Source,
  [string]$OutDir = (Join-Path $PSScriptRoot '..\skin-pack'),
  [int]$Size = 512
)

Add-Type -AssemblyName System.Drawing

$src = [System.Drawing.Bitmap]::FromFile((Resolve-Path $Source))
$w = $src.Width; $h = $src.Height
$rect = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
$lock = $src.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$stride = $lock.Stride
$buf = New-Object byte[] ($stride * $h)
[System.Runtime.InteropServices.Marshal]::Copy($lock.Scan0, $buf, 0, $buf.Length)
$src.UnlockBits($lock)

$minX = $w; $minY = $h; $maxX = -1; $maxY = -1
for ($y = 0; $y -lt $h; $y++) {
  $row = $y * $stride
  for ($x = 0; $x -lt $w; $x++) {
    if ($buf[$row + $x * 4 + 3] -gt 8) {
      if ($x -lt $minX) { $minX = $x }
      if ($x -gt $maxX) { $maxX = $x }
      if ($y -lt $minY) { $minY = $y }
      if ($y -gt $maxY) { $maxY = $y }
    }
  }
}
if ($maxX -lt 0) { throw 'Source image is fully transparent' }
"bbox: x=$minX..$maxX  y=$minY..$maxY  (${w}x${h})"

$bw = $maxX - $minX + 1
$bh = $maxY - $minY + 1
$side = [Math]::Max($bw, $bh)

$canvas = New-Object System.Drawing.Bitmap($side, $side, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($canvas)
$g.Clear([System.Drawing.Color]::Transparent)
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality

$dstX = [int](($side - $bw) / 2)
$dstY = $side - $bh   # keep feet on the bottom edge
$g.DrawImage($src, (New-Object System.Drawing.Rectangle($dstX, $dstY, $bw, $bh)), (New-Object System.Drawing.Rectangle($minX, $minY, $bw, $bh)), [System.Drawing.GraphicsUnit]::Pixel)
$g.Dispose()

$out = New-Object System.Drawing.Bitmap($Size, $Size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g2 = [System.Drawing.Graphics]::FromImage($out)
$g2.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g2.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$g2.DrawImage($canvas, 0, 0, $Size, $Size)
$g2.Dispose()
$canvas.Dispose()
$src.Dispose()

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$pngPath = Join-Path $OutDir 'wanzai-base.png'
$out.Save($pngPath, [System.Drawing.Imaging.ImageFormat]::Png)
$out.Dispose()

$bytes = [System.IO.File]::ReadAllBytes($pngPath)
$b64 = [Convert]::ToBase64String($bytes)
"wrote: $pngPath  ($([math]::Round($bytes.Length / 1KB, 0)) KB, base64 $([math]::Round($b64.Length / 1KB, 0)) KB)"
$b64 | Set-Content -Path (Join-Path $OutDir 'wanzai-base.base64.txt') -NoNewline -Encoding ascii