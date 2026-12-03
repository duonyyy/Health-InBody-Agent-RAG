"""FastAPI HTTP routes for InBody OCR Paddle Service."""

import logging
import threading

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from inbody_ocr.api.dependencies import (
    get_inbody_service,
    get_ollama_client,
    get_paddle_reader,
    verify_service_api_key,
)
from inbody_ocr.clients.ollama import OllamaClient, OllamaError, OllamaModelNotFoundError, OllamaTimeoutError
from inbody_ocr.clients.paddle import PaddleOcrReader, PaddleOcrError
from inbody_ocr.config import Settings, get_settings
from inbody_ocr.imaging.preprocess import FileValidationError, PdfConversionError, prepare_upload_images
from inbody_ocr.inbody.extractor import InBodyOcrService
from inbody_ocr.inbody.schemas import InBodyResponse

logger = logging.getLogger(__name__)
app = FastAPI(title="InBody OCR Paddle Service", version="1.0.0")
_processing = threading.Lock()


@app.get("/health")
def health() -> dict:
    """Process liveness: never initialize/download models here."""
    return {'status': 'ok'}


@app.get('/ready')
def ready(
    paddle_reader: PaddleOcrReader = Depends(get_paddle_reader),
    settings: Settings = Depends(get_settings),
):
    paddle_ok = paddle_reader.is_available()
    key_ok = not settings.require_service_key or bool(settings.internal_service_key)
    ok = paddle_ok and key_ok
    return JSONResponse(status_code=200 if ok else 503, content={
        "status": "ok" if ok else "degraded",
        "paddle_ready": paddle_ok,
        'auth_configured': key_ok,
        'extraction_mode': 'grounded-labels',
        'pdf_enabled': settings.enable_pdf,
    })


@app.post("/ocr/inbody", response_model=InBodyResponse, dependencies=[Depends(verify_service_api_key)])
async def ocr_inbody(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    inbody_service: InBodyOcrService = Depends(get_inbody_service),
) -> InBodyResponse:
    acquired = _processing.acquire(blocking=False)
    try:
        if not acquired:
            raise HTTPException(status_code=429, detail='OCR đang xử lý một phiếu khác; vui lòng thử lại sau.')
        content = await file.read(settings.max_upload_bytes + 1)
        if len(content) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail='File vượt giới hạn dung lượng.')
        if not content:
            raise FileValidationError('File rỗng.')
        images = await run_in_threadpool(prepare_upload_images, content, file.filename, settings)
        return await run_in_threadpool(inbody_service.extract, images)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PdfConversionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OllamaModelNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (OllamaTimeoutError, TimeoutError) as exc:
        raise HTTPException(status_code=504, detail="OCR quá thời gian chờ.") from exc
    except (OllamaError, PaddleOcrError) as exc:
        logger.warning("OCR processing failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Dịch vụ OCR tạm thời không khả dụng.") from exc
    finally:
        if acquired:
            _processing.release()
        await file.close()
