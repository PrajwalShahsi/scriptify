"""
OCR Extraction Module for Scriptify.

Wraps EasyOCR (CRAFT + CRNN) to extract visible textual evidence with normalized
spatial bounding boxes, confidence scores, and deduplication.
"""

from typing import List, Optional
import numpy as np
from PIL import Image

from scriptify.core.logging import get_logger
from scriptify.models.schemas import BoundingBox, OCREvidence

logger = get_logger("perception.ocr")


def is_watermark_or_url(text: str, box: Optional[BoundingBox] = None) -> bool:
    """
    Detect whether an OCR text token is a video watermark, website domain, resolution tag,
    or corner overlay rather than authentic scene text.
    """
    if not text:
        return True

    tl = text.strip().lower()

    # Case-insensitive checks for website domains, video downloaders, social media handles, ripper tags
    watermark_keywords = [
        ".com", " com", ".net", ".org", ".io", ".tv", ".co", "www.", "http", "https",
        "moviegasm", "vidssave", "tiktok", "youtube", "instagram", "shutterstock",
        "getty", "gettyimages", "alamy", "stock", "watermark", "subscribe", "download",
        "1080p", "720p", "4k", "8k", "uhd", "hd", "blu-ray", "bluray", "dvdrip", "webrip",
        "fps", "h264", "h265", "x264", "x265", "aac", "dolby"
    ]
    if any(k in tl for k in watermark_keywords):
        return True

    # Spatial check: corner watermarks located in the extreme top/bottom 12% corners
    if box is not None:
        is_top_corner = box.y2 <= 0.12 and (box.x2 <= 0.25 or box.x1 >= 0.75)
        is_bottom_corner = box.y1 >= 0.88 and (box.x2 <= 0.25 or box.x1 >= 0.75)
        if (is_top_corner or is_bottom_corner) and len(tl) < 25:
            return True

    return False


_SHARED_OCR_READERS = {}


def release_ocr_vram() -> None:
    """Release cached GPU EasyOCR readers before VLM loading."""
    global _SHARED_OCR_READERS
    for key in list(_SHARED_OCR_READERS.keys()):
        # key is (langs_tuple, force_cpu)
        if not key[1]:
            reader = _SHARED_OCR_READERS.pop(key, None)
            del reader


class OCRExtractor:
    """EasyOCR wrapper for visible scene text recognition."""

    def __init__(self, languages: Optional[List[str]] = None, force_cpu: bool = True):
        self.languages = languages or ["en"]
        self.force_cpu = force_cpu
        self._reader = None
        self._reader_loaded = False

    def release_vram(self) -> None:
        """Release GPU EasyOCR instance references for sequential VRAM handoff."""
        if not self.force_cpu:
            self._reader = None
            self._reader_loaded = False
            release_ocr_vram()

    def _get_reader(self):
        if self._reader_loaded and self._reader is not None:
            return self._reader

        global _SHARED_OCR_READERS
        cache_key = (tuple(sorted(self.languages)), self.force_cpu)
        if cache_key in _SHARED_OCR_READERS:
            self._reader = _SHARED_OCR_READERS[cache_key]
            self._reader_loaded = True
            return self._reader

        try:
            import easyocr

            self._reader = easyocr.Reader(self.languages, gpu=not self.force_cpu)
            _SHARED_OCR_READERS[cache_key] = self._reader
            self._reader_loaded = True
            logger.info("EasyOCR initialized successfully.")
            return self._reader
        except Exception as exc:
            logger.warning(f"EasyOCR initialization failed: {exc}. Using empty OCR.")
            self._reader_loaded = True
            return None

    def extract_text(
        self,
        image: Image.Image,
        min_confidence: float = 0.30,
    ) -> List[OCREvidence]:
        """
        Extract scene text with normalized bounding boxes.
        """
        reader = self._get_reader()
        if reader is None:
            return self._extract_windows_ocr(image, min_confidence)

        w, h = image.size
        img_np = np.array(image.convert("RGB"))

        try:
            results = reader.readtext(img_np)
            evidence_list: List[OCREvidence] = []

            for bbox_pts, text, conf in results:
                if conf < min_confidence:
                    continue

                cleaned_text = text.strip()
                if len(cleaned_text) < 2:
                    continue

                # bbox_pts is [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                pts = np.array(bbox_pts)
                x_min = max(0.0, float(np.min(pts[:, 0])) / w)
                y_min = max(0.0, float(np.min(pts[:, 1])) / h)
                x_max = min(1.0, float(np.max(pts[:, 0])) / w)
                y_max = min(1.0, float(np.max(pts[:, 1])) / h)

                if x_max <= x_min or y_max <= y_min:
                    box = None
                else:
                    box = BoundingBox(
                        x1=round(x_min, 4),
                        y1=round(y_min, 4),
                        x2=round(x_max, 4),
                        y2=round(y_max, 4),
                    )

                if is_watermark_or_url(cleaned_text, box):
                    continue

                evidence_list.append(
                    OCREvidence(
                        text=cleaned_text,
                        confidence=round(float(conf), 4),
                        box=box,
                    )
                )

            return evidence_list
        except Exception as exc:
            logger.error(f"Error during EasyOCR extraction: {exc}")
            return []

    def _extract_windows_ocr(
        self,
        image: Image.Image,
        min_confidence: float = 0.30,
    ) -> List[OCREvidence]:
        """Fallback to native Windows WinRT OCR when EasyOCR is unavailable on host."""
        import os
        import subprocess
        import tempfile
        import time
        from pathlib import Path

        if os.name != "nt":
            return []

        w, h = image.size
        scale = 3.0 if (w < 800 or h < 600) else 1.0
        sw, sh = int(w * scale), int(h * scale)
        scaled_img = image.resize((sw, sh), Image.Resampling.BILINEAR) if scale != 1.0 else image

        tmp_dir = Path(tempfile.gettempdir())
        tmp_img = tmp_dir / f"ocr_tmp_{os.getpid()}_{int(time.time()*1000)}.png"
        try:
            scaled_img.save(tmp_img, format="PNG")
            ps_script = f"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Media.Ocr.OcrEngine, Windows.Foundation.Diagnostics, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod }})[0]
function Await($WinRtTask, $ResultType) {{
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}}

$fileOp = [Windows.Storage.StorageFile]::GetFileFromPathAsync('{str(tmp_img.resolve())}')
$file = Await $fileOp ([Windows.Storage.StorageFile])

$strmOp = $file.OpenAsync([Windows.Storage.FileAccessMode]::Read)
$strm = Await $strmOp ([Windows.Storage.Streams.IRandomAccessStream])

$decOp = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($strm)
$dec = Await $decOp ([Windows.Graphics.Imaging.BitmapDecoder])

$bmpOp = $dec.GetSoftwareBitmapAsync()
$bmp = Await $bmpOp ([Windows.Graphics.Imaging.SoftwareBitmap])

$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($eng -eq $null) {{
    exit 0
}}
$resOp = $eng.RecognizeAsync($bmp)
$r = Await $resOp ([Windows.Media.Ocr.OcrResult])

foreach ($line in $r.Lines) {{
    $wordsList = @()
    foreach ($w in $line.Words) {{ $wordsList += $w.Text }}
    $fullLineText = $wordsList -join " "
    $x = $line.Words[0].BoundingRect.X
    $y = $line.Words[0].BoundingRect.Y
    $last = $line.Words[$line.Words.Count - 1]
    $lw = ($last.BoundingRect.X + $last.BoundingRect.Width) - $x
    $lh = $line.Words[0].BoundingRect.Height
    Write-Output ($fullLineText + "|" + $x + "|" + $y + "|" + $lw + "|" + $lh)
    if ($line.Words.Count -gt 1) {{
        foreach ($w in $line.Words) {{
            $wx = $w.BoundingRect.X
            $wy = $w.BoundingRect.Y
            $ww = $w.BoundingRect.Width
            $wh = $w.BoundingRect.Height
            Write-Output ($w.Text + "|" + $wx + "|" + $wy + "|" + $ww + "|" + $wh)
        }}
    }}
}}
"""
            res = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=15,
            )
            import re
            evidence: List[OCREvidence] = []
            for raw_line in res.stdout.strip().splitlines():
                parts = raw_line.strip().split("|")
                if len(parts) >= 5:
                    txt = parts[0].strip()
                    if len(txt) < 2:
                        continue
                    bx, by, bw, bh = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
                    x1 = max(0.0, min(1.0, bx / sw))
                    y1 = max(0.0, min(1.0, by / sh))
                    x2 = max(0.0, min(1.0, (bx + bw) / sw))
                    y2 = max(0.0, min(1.0, (by + bh) / sh))
                    box = BoundingBox(x1=round(x1, 4), y1=round(y1, 4), x2=round(x2, 4), y2=round(y2, 4))
                    if is_watermark_or_url(txt, box):
                        continue
                    expanded = re.sub(
                        r"([A-Za-z0-9]+?)(University|Institute|College|Hospital|Airport|Station|Museum|Library|School|Hotel)",
                        r"\1 \2",
                        txt,
                        flags=re.IGNORECASE,
                    )
                    if expanded != txt:
                        evidence.append(OCREvidence(text=expanded, confidence=0.95, box=box))
                    evidence.append(OCREvidence(text=txt, confidence=0.92, box=box))
            return evidence
        except Exception as exc:
            logger.debug(f"Windows WinRT OCR fallback exception: {exc}")
            return []
        finally:
            tmp_img.unlink(missing_ok=True)
