"""Bounded text extraction; optional OCR of pages without an embedded text layer."""
from dataclasses import dataclass
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from pypdf import PdfReader

MAX_PAGES=50
MAX_OCR_PAGES=5
MAX_PAGE_PIXELS=4_000_000
MAX_TEXT=200_000
OCR_TIMEOUT_SECONDS=12


class DocumentError(ValueError):
    pass


@dataclass(frozen=True)
class PageText:
    number:int
    text:str
    method:str


def ocr_enabled():
    return os.getenv("XPORTREADY_OCR","false") == "true"


def ocr_page(pdf,index):
    import pypdfium2 as pdfium
    if not shutil.which("tesseract"):
        raise DocumentError("OCR belum tersedia: Tesseract tidak terpasang.")
    doc=pdfium.PdfDocument(pdf)
    try:
        page=doc[index]
        try:
            w,h=page.get_size()
            if w<=0 or h<=0:
                raise DocumentError("Ukuran halaman tidak valid.")
            scale=min(2.5,(MAX_PAGE_PIXELS/(w*h))**0.5)
            bitmap=page.render(scale=scale)
            try:
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/"page.png"
                    bitmap.to_pil().save(path)
                    result=subprocess.run(
                        ["tesseract",str(path),"stdout","-l","eng+ind","--psm","6"],
                        capture_output=True,timeout=OCR_TIMEOUT_SECONDS,check=True
                    )
                    return result.stdout.decode("utf-8",errors="replace")[:MAX_TEXT]
            finally:
                bitmap.close()
        finally:
            page.close()
    except subprocess.TimeoutExpired as exc:
        raise DocumentError("OCR melebihi batas waktu per halaman.") from exc
    except subprocess.CalledProcessError as exc:
        raise DocumentError("OCR gagal. Periksa instalasi bahasa eng dan ind.") from exc
    finally:
        doc.close()


def read_pages(data,suffix):
    if suffix==".txt":
        try:
            return [PageText(1,data.decode("utf-8")[:MAX_TEXT],"text")]
        except UnicodeDecodeError as exc:
            raise DocumentError("TXT harus menggunakan UTF-8.") from exc
    if suffix!=".pdf" or not data.startswith(b"%PDF"):
        raise DocumentError("Gunakan PDF atau TXT.")
    reader=PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise DocumentError("PDF terenkripsi tidak didukung.")
    if len(reader.pages)>MAX_PAGES:
        raise DocumentError("Maksimum 50 halaman.")
    pages=[]
    ocr_count=0
    total=0
    for i,page in enumerate(reader.pages):
        text=(page.extract_text() or "").strip()
        method="text"
        if not text and ocr_enabled():
            ocr_count+=1
            if ocr_count>MAX_OCR_PAGES:
                raise DocumentError("Maksimum 5 halaman OCR per dokumen.")
            text=ocr_page(data,i).strip()
            method="ocr"
        if not text and not ocr_enabled():
            method="unreadable"
        total+=len(text)
        if total>MAX_TEXT:
            raise DocumentError("Teks dokumen melebihi batas ekstraksi.")
        pages.append(PageText(i+1,text,method))
    if not any(p.text for p in pages):
        raise DocumentError("Tidak ada teks yang dapat dibaca. Aktifkan profil OCR untuk PDF scan.")
    return pages
