"""Offline Windows OCR. Pixels are passed on stdin, never as command arguments."""
import base64
import io
import json
import os
import subprocess
from functools import lru_cache

_INIT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (!$engine) {exit 3}
"""
_SCRIPT = _INIT + r"""
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$method = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 } | Select-Object -First 1
function Wait-Operation($op,$type) {
    $task=$method.MakeGenericMethod($type).Invoke($null,@($op))
    $task.GetAwaiter().GetResult()
}
$bytes=[Convert]::FromBase64String([Console]::In.ReadToEnd())
$stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
$output=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($stream)
$output.Write($bytes,0,$bytes.Length)
$output.Flush()
$stream.Seek(0)
$decoder=Wait-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap=Wait-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$result=Wait-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$words=foreach ($line in $result.Lines) {
    foreach ($word in $line.Words) {
        $b=$word.BoundingRect
        ,@($b.X,$b.Y,($b.X+$b.Width),($b.Y+$b.Height),$word.Text)
    }
}
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
ConvertTo-Json -InputObject @($words) -Compress -Depth 4
"""


def _run(script,data=b""):
    shell=os.path.join(os.environ["SystemRoot"],"System32","WindowsPowerShell","v1.0","powershell.exe")
    return subprocess.run([shell,"-NoProfile","-NonInteractive","-Command",script],
                          input=data,capture_output=True,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW,check=True).stdout


@lru_cache(maxsize=1)
def installed():
    if os.name!="nt":
        return False
    try:
        _run(_INIT)
        return True
    except (OSError,subprocess.SubprocessError,KeyError):
        return False


def words(image):
    buf=io.BytesIO()
    image.convert("RGB").save(buf,format="PNG")
    return json.loads(_run(_SCRIPT,base64.b64encode(buf.getvalue())).decode("utf-8-sig"))
