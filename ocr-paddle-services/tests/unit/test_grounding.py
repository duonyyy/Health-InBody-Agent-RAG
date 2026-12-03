"""Synthetic tokens only: regression for fabricated evidence and wrong columns."""
import json
from types import SimpleNamespace

import pytest

from inbody_ocr.clients.paddle import OcrLine, PaddleOcrError
from inbody_ocr.inbody.extractor import InBodyOcrService


def line(text, x=10, y=10, width=220):
    return OcrLine(text, .98, [[x, y], [x+width, y], [x+width, y+20], [x, y+20]])


class Paddle:
    def __init__(self, pages):
        self.pages = iter(pages)

    def read(self, _):
        page = next(self.pages)
        if isinstance(page, Exception):
            raise page
        return page


class InventingLLM:
    settings = SimpleNamespace(ocr_num_predict=800)

    def generate(self, **_):
        return json.dumps({'weight_kg': {'value': 82.5, 'raw_text': '82.5 kg'}})


def extract(pages, llm=None):
    return InBodyOcrService(Paddle(pages), llm or InventingLLM()).extract([
        SimpleNamespace(page_number=i+1, raw_bytes=b'synthetic', width=1000, height=1000)
        for i in range(len(pages))
    ])


def test_llm_cannot_invent_both_value_and_evidence():
    result = extract([[line('Weight 72.5 kg')]])
    assert result.extracted_fields['weight_kg'].value == 72.5
    field = result.extracted_fields['weight_kg']
    assert field.raw_text == 'Weight 72.5 kg'
    assert field.evidence.line_ids == ['p1-l1']
    assert field.evidence.bbox == pytest.approx([.01, .01, .23, .03])
    assert field.confidence is None


@pytest.mark.parametrize('text', [
    'Target Weight 82.5 kg', 'Ideal Weight 82.5 kg', 'Weight Control 82.5 kg',
    'Weight Normal Range 82.5 kg', 'Previous Weight 82.5 kg',
    'Cân nặng mục tiêu 82.5 kg', 'Visceral Fat Area 25 cm2',
    'Weight 72.5 lb', 'Height 1.72 m', 'Weight 65 - 80 kg',
    '72.5 kg', 'Weight 72.5', 'Weight -72.5 kg',
])
def test_unsupported_or_non_current_values_are_not_measurements(text):
    result = extract([[line(text)]])
    assert not result.extracted_fields
    assert result.warnings


def test_separate_label_and_value_bind_on_same_row():
    result = extract([[line('Weight (kg)', width=150), line('72,5', x=180, width=50)]])
    assert result.extracted_fields['weight_kg'].value == 72.5
    assert result.extracted_fields['weight_kg'].evidence.line_ids == ['p1-l1', 'p1-l2']


def test_current_value_is_not_replaced_by_target_or_range():
    result = extract([[line('Weight (kg)', width=150), line('72.5', x=180, width=50),
                       line('(65 - 80)', x=250, width=100),
                       line('Target Weight 82.5 kg', y=70)]])
    assert result.extracted_fields['weight_kg'].value == 72.5


def test_value_from_other_row_cannot_bind():
    result = extract([[line('Weight (kg)'), line('82.5', x=250, y=120)]])
    assert 'weight_kg' not in result.extracted_fields


def test_deterministic_tool_does_not_call_llm():
    class Forbidden:
        def generate(self, **_):
            raise AssertionError('LLM called for clear OCR evidence')
    result = extract([[line('Total Body Water 38.5 L')]], Forbidden())
    assert result.extracted_fields['body_water_l'].value == 38.5


def test_conflicts_within_and_between_pages_stay_unresolved():
    for pages in [
        [[line('Weight 72 kg'), line('Weight 82 kg', y=80)]],
        [[line('Weight 72 kg')], [line('Weight 82 kg')]],
    ]:
        result = extract(pages)
        assert 'weight_kg' not in result.extracted_fields
        assert 'weight_kg' in result.unresolved_fields
        assert result.warnings


def test_later_page_failure_keeps_grounded_partial_with_warning():
    result = extract([[line('Weight 72 kg')], PaddleOcrError('synthetic')])
    assert result.extracted_fields['weight_kg'].value == 72
    assert any('Trang 2' in w for w in result.warnings)


def test_all_dependency_failures_are_errors_not_empty_success():
    with pytest.raises(PaddleOcrError):
        extract([PaddleOcrError('synthetic')])


@pytest.mark.parametrize('text,field,value', [
    ('Height 170 cm', 'height_cm', 170), ('SMM 32.5 kg', 'smm_kg', 32.5),
    ('Body Fat Mass 0 kg', 'bfm_kg', 0), ('PBF 0 %', 'pbf_percent', 0),
    ('Visceral Fat Level 6', 'visceral_fat_level', 6),
])
def test_field_units_and_zero(text, field, value):
    assert extract([[line(text)]]).extracted_fields[field].value == value
