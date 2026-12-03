"""Extract only grounded current measurements; retain unconfirmed partial results."""
import logging
import time

from inbody_ocr.clients.ollama import OllamaClient
from inbody_ocr.clients.paddle import PaddleOcrError, PaddleOcrReader
from inbody_ocr.imaging.preprocess import PreparedImage
from inbody_ocr.inbody.parser import FIELD_LIMITS, FIELD_LABELS, parse_fields
from inbody_ocr.inbody.schemas import ExtractedField, InBodyResponse

logger = logging.getLogger(__name__)


class InBodyOcrService:
    def __init__(self, paddle: PaddleOcrReader, llm: OllamaClient | None = None,
                 row_gap_px: int = 12, total_timeout_seconds: float = 80) -> None:
        self.paddle = paddle
        # Preserve the adapter for evaluated future templates. Model-generated raw
        # text cannot satisfy the grounding boundary and is never accepted here.
        self.llm = llm
        self.row_gap_px = row_gap_px
        self.total_timeout_seconds = total_timeout_seconds

    def extract(self, images: list[PreparedImage]) -> InBodyResponse:
        fields: dict[str, ExtractedField] = {}
        warnings: list[str] = []
        conflicted: set[str] = set()
        failures = 0
        deadline = time.monotonic() + self.total_timeout_seconds
        for image in images:
            if time.monotonic() >= deadline:
                if not fields:
                    raise TimeoutError('OCR processing budget exceeded')
                warnings.append(f'Trang {image.page_number}: hết thời gian; chưa kiểm tra đủ trang.')
                break
            try:
                lines = self.paddle.read(image.raw_bytes)
            except PaddleOcrError:
                logger.warning('PaddleOCR page failed: page=%s', image.page_number)
                failures += 1
                warnings.append(f'Trang {image.page_number}: không quét được chữ; chưa kiểm tra đủ trang.')
                continue
            if not lines:
                warnings.append(f'Trang {image.page_number}: không phát hiện chữ; cần nhập tay.')
                continue
            page_fields, page_warnings, page_conflicts = parse_fields(
                lines, image.page_number, image.width, image.height, self.row_gap_px)
            warnings.extend(page_warnings)
            conflicted.update(page_conflicts)
            if not page_fields:
                warnings.append(f'Trang {image.page_number}: thiếu nhãn, đơn vị hoặc số đo rõ; cần nhập tay.')
            for name, field in page_fields.items():
                if name in fields and fields[name].value != field.value:
                    conflicted.add(name)
                    warnings.append(f'{FIELD_LABELS[name]} khác nhau giữa các trang; cần đối chiếu thủ công.')
                if name not in conflicted:
                    fields[name] = field
            for name in conflicted:
                fields.pop(name, None)
        if failures == len(images) and images:
            raise PaddleOcrError('All pages failed')
        return InBodyResponse(extracted_fields=fields,
            unresolved_fields=[name for name in FIELD_LIMITS if name not in fields],
            warnings=list(dict.fromkeys(warnings)))
