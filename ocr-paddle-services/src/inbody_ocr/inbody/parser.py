"""Conservative label/value binding. LLM text is never authoritative evidence."""
import math
import re
import unicodedata

from inbody_ocr.clients.paddle import OcrLine
from inbody_ocr.inbody.schemas import Evidence, ExtractedField

FIELD_LIMITS = {
    'height_cm': (50., 250.), 'weight_kg': (20., 400.),
    'smm_kg': (0., 200.), 'bfm_kg': (0., 250.),
    'pbf_percent': (0., 80.), 'visceral_fat_level': (0., 50.),
    'body_water_l': (0., 200.),
}
FIELD_LABELS = {'height_cm': 'Chiều cao', 'weight_kg': 'Cân nặng', 'smm_kg': 'Cơ xương',
                'bfm_kg': 'Khối mỡ', 'pbf_percent': 'Tỷ lệ mỡ',
                'visceral_fat_level': 'Mỡ nội tạng', 'body_water_l': 'Nước cơ thể'}
LABELS = {
    'height_cm': r'\b(height|chieu cao)\b',
    'weight_kg': r'\b(weight|can nang)\b',
    'smm_kg': r'\b(smm|skeletal muscle mass|khoi luong co xuong|co xuong)\b',
    'bfm_kg': r'\b(bfm|body fat mass|khoi luong mo|khoi mo)\b',
    'pbf_percent': r'\b(pbf|percent body fat|body fat percentage|ty le mo|phan tram mo)\b',
    'visceral_fat_level': r'\b(visceral fat level|muc mo noi tang|mo noi tang)\b',
    'body_water_l': r'\b(tbw|total body water|body water|tong luong nuoc|nuoc co the)\b',
}
UNITS = {'height_cm': 'cm', 'weight_kg': 'kg', 'smm_kg': 'kg',
         'bfm_kg': 'kg', 'pbf_percent': '%', 'body_water_l': 'l'}
EXCLUDED = re.compile(
    r'\b(target|ideal|normal|range|control|previous|history|reference|recommended|'
    r'muc tieu|ly tuong|binh thuong|tham chieu|lich su|truoc|dieu chinh|dien tich|area)\b'
)
NUMBER = re.compile(r'(?<![\w.])[-+]?\d+(?:[.,]\d+)?')


def normalize(text: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().replace('đ', 'd'))
                   if unicodedata.category(c) != 'Mn')


def _names(text: str) -> list[str]:
    return [name for name, pattern in LABELS.items() if re.search(pattern, normalize(text))]


def parse_fields(lines: list[OcrLine], page: int, width: int, height: int,
                 row_gap: int = 12) -> tuple[dict[str, ExtractedField], list[str], set[str]]:
    """Bind a number in a labelled cell or its nearest right-hand cell on the same row.

    Only explicitly labelled units are supported (level is dimensionless). Reject
    ambiguity instead of choosing a plausible number from another graph/column.
    Coordinates are normalized against the EXIF-normalized image given to Paddle.
    """
    fields: dict[str, ExtractedField] = {}
    warnings: list[str] = []
    conflicts: set[str] = set()
    indexed = [(i, line) for i, line in enumerate(lines[:1000], 1)
               if len(line.bbox) == 4 and math.isfinite(line.confidence) and 0 <= line.confidence <= 1
               and all(len(p) == 2 and all(math.isfinite(n) for n in p) for p in line.bbox)
               and max(p[0] for p in line.bbox) > line.left_x
               and max(p[1] for p in line.bbox) > line.top_y]
    if len(lines) > 1000:
        warnings.append(f'Trang {page}: quá nhiều vùng chữ; chỉ kiểm tra 1000 vùng đầu.')
    # Compatibility for callers supplying synthetic tokens without decoded images.
    width = max(1, width or max((p[0] for _, line in indexed for p in line.bbox), default=1))
    height = max(1, height or max((p[1] for _, line in indexed for p in line.bbox), default=1))
    for label_id, label in indexed:
        names = _names(label.text)
        if len(names) != 1 or EXCLUDED.search(normalize(label.text)):
            continue
        name = names[0]
        number_id, number_line = label_id, label
        if not NUMBER.search(label.text):
            label_height = max(p[1] for p in label.bbox) - label.top_y
            tolerance = max(2, min(row_gap, label_height * .5))
            right = [(i, cell) for i, cell in indexed
                     if cell.left_x >= max(p[0] for p in label.bbox) - 2
                     and abs(cell.top_y - label.top_y) <= tolerance
                     and cell.left_x - max(p[0] for p in label.bbox) <= width * .45]
            if not right:
                continue
            number_id, number_line = min(right, key=lambda pair: pair[1].left_x)
            if _names(number_line.text) or EXCLUDED.search(normalize(number_line.text)):
                continue
        raw = number_line.text.strip()
        numbers = NUMBER.findall(raw)
        text = normalize(label.text + ' ' + raw)
        if EXCLUDED.search(text) or len(numbers) != 1 or not 0 < len(raw) <= 80:
            continue
        # Units must be present in the label/value, and incompatible units rejected.
        units = set(re.findall(r'(?<![a-z])(kg|lb|lbs|cm|mm|ml|l|m)(?![a-z])', text))
        if '%' in text:
            units.add('%')
        expected = UNITS.get(name)
        if (expected and units != {expected}) or (not expected and units):
            continue
        value = float(numbers[0].replace(',', '.'))
        low, high = FIELD_LIMITS[name]
        if not math.isfinite(value) or not low <= value <= high:
            continue
        used = [(label_id, label)] if number_id == label_id else [(label_id, label), (number_id, number_line)]
        points = [p for _, cell in used for p in cell.bbox]
        box = [min(p[0] for p in points)/width, min(p[1] for p in points)/height,
               max(p[0] for p in points)/width, max(p[1] for p in points)/height]
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in box):
            continue
        evidence_text = ' | '.join(cell.text for _, cell in used)
        if len(evidence_text) > 160:
            continue
        parsed = ExtractedField(value=value, raw_text=raw, page_number=page, evidence=Evidence(
            line_ids=[f'p{page}-l{i}' for i, _ in used], bbox=box,
            text=evidence_text,
            recognition_score=min(cell.confidence for _, cell in used),
        ))
        if name in fields and fields[name].value != value:
            conflicts.add(name)
            warnings.append(f'Trang {page}: {FIELD_LABELS[name]} có nhiều giá trị; cần đối chiếu thủ công.')
        elif name not in conflicts:
            fields[name] = parsed
    for name in conflicts:
        fields.pop(name, None)
    return fields, warnings, conflicts
