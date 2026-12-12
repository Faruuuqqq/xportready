import io
import pytest
from pypdf import PdfWriter
from app import document_text as dt


def blank_pdf(count=1):
    stream=io.BytesIO()
    writer=PdfWriter()
    for _ in range(count):
        writer.add_blank_page(width=595,height=842)
    writer.write(stream)
    return stream.getvalue()


def test_text():
    result=dt.read_pages(b"Exporter: Coffee"," .txt".strip())
    assert result==[dt.PageText(1,"Exporter: Coffee","text")]


def test_scanned_requires_opt_in(monkeypatch):
    monkeypatch.delenv("XPORTREADY_OCR",raising=False)
    with pytest.raises(dt.DocumentError,match="OCR"):
        dt.read_pages(blank_pdf(),".pdf")


def test_ocr_provenance(monkeypatch):
    monkeypatch.setenv("XPORTREADY_OCR","true")
    monkeypatch.setattr(dt,"ocr_page",lambda data,i:"Exporter: Demo Coffee")
    result=dt.read_pages(blank_pdf(2),".pdf")
    assert result[1]==dt.PageText(2,"Exporter: Demo Coffee","ocr")


def test_ocr_page_limit(monkeypatch):
    monkeypatch.setenv("XPORTREADY_OCR","true")
    monkeypatch.setattr(dt,"ocr_page",lambda data,i:"text")
    with pytest.raises(dt.DocumentError,match="5 halaman"):
        dt.read_pages(blank_pdf(6),".pdf")


def test_actual_ocr_if_installed(monkeypatch):
    import os
    if os.getenv("XPORTREADY_TEST_REAL_OCR")!="true":
        pytest.skip("Requires OCR dependencies and Tesseract")
    from PIL import Image, ImageDraw, ImageFont
    image=Image.new("RGB",(1200,400),"white")
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",44)
    ImageDraw.Draw(image).text((80,90),"Exporter: Demo Coffee",font=font,fill="black")
    stream=io.BytesIO()
    image.save(stream,format="PDF")
    monkeypatch.setenv("XPORTREADY_OCR","true")
    result=dt.read_pages(stream.getvalue(),".pdf")
    assert result[0].method=="ocr"
    assert "Demo Coffee" in result[0].text
