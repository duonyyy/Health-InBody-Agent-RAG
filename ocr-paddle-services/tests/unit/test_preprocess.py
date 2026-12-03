import io

import pytest
from PIL import Image

from inbody_ocr.config import Settings
from inbody_ocr.imaging import preprocess as p


def test_dimensions_and_bounded_decode():
    image = Image.new('RGB', (2400,1200), 'white')
    buffer = io.BytesIO()
    image.save(buffer,format='PNG')
    prepared = p.prepare_upload_images(buffer.getvalue(),'report.png',Settings())[0]
    assert (prepared.width,prepared.height)==(1800,900)
    assert prepared.raw_bytes and not prepared.image_base64


def test_mismatched_image_type_and_pdf_default_off():
    image=Image.new('RGB',(10,10))
    buffer=io.BytesIO()
    image.save(buffer,format='PNG')
    for data,name in [(buffer.getvalue(),'report.jpg'),(b'%PDF-test','report.pdf')]:
        with pytest.raises(p.FileValidationError):
            p.prepare_upload_images(data,name,Settings())


def test_pdf_render_is_bounded_before_raster_allocation(monkeypatch):
    seen={}
    def info(data,**kw):
        seen['info']=kw
        return {'Pages':2}
    def render(data,**kw):
        seen['render']=kw
        return [Image.new('RGB',(10,10))]*2
    monkeypatch.setattr(p,'pdfinfo_from_bytes',info)
    monkeypatch.setattr(p,'convert_from_bytes',render)
    result=p.prepare_upload_images(b'%PDF-synthetic','report.pdf',Settings(enable_pdf=True))
    assert len(result)==2
    assert seen['info']['timeout']==15
    assert seen['render']['timeout']==15
    assert seen['render']['size']==1800 and seen['render']['thread_count']==1


def test_pdf_timeout_and_page_count(monkeypatch):
    monkeypatch.setattr(p,'pdfinfo_from_bytes',lambda *a,**kw:{'Pages':3})
    with pytest.raises(p.FileValidationError):
        p.prepare_upload_images(b'%PDF-synthetic','report.pdf',Settings(enable_pdf=True))
    def timed_out(*a,**kw):
        raise p.PDFPopplerTimeoutError('synthetic')
    monkeypatch.setattr(p,'pdfinfo_from_bytes',timed_out)
    with pytest.raises(TimeoutError):
        p.prepare_upload_images(b'%PDF-synthetic','report.pdf',Settings(enable_pdf=True))
