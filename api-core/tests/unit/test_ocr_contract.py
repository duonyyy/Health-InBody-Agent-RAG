from copy import deepcopy

import pytest
from pydantic import ValidationError

from bodywise_core.api.ocr_contract import LIMITS, OcrResult


def payload():
    return dict(document_type='inbody_result', parser_version='inbody-paddle-v2',
        status='needs_confirmation', unresolved_fields=[n for n in LIMITS if n != 'weight_kg'], warnings=[],
        extracted_fields={'weight_kg': dict(value=72.5, raw_text='Weight 72.5 kg', page_number=1,
            confidence=None, evidence=dict(line_ids=['p1-l1'], bbox=[.1,.1,.8,.2],
                text='Weight 72.5 kg', recognition_score=.98))})


def test_valid_grounded_result():
    result = OcrResult.model_validate(payload())
    assert result.extracted_fields['weight_kg'].confidence is None


@pytest.mark.parametrize('field,value', [('value',-1),('value',float('nan')),('value',True),
    ('confidence',5),('raw_text',''),('raw_text','82.5 kg'),('evidence',None),('page_number',2)])
def test_reject_invalid_fields(field,value):
    data=payload()
    data['extracted_fields']['weight_kg'][field]=value
    with pytest.raises(ValidationError):
        OcrResult.model_validate(data)


def test_unknown_metric_and_inconsistent_partition_rejected():
    for mutate in [lambda d: d['extracted_fields'].update(unknown_metric=deepcopy(d['extracted_fields']['weight_kg'])),
                   lambda d: d['unresolved_fields'].append('weight_kg'),
                   lambda d: d.update(parser_version='untrusted')]:
        data=payload()
        mutate(data)
        with pytest.raises(ValidationError):
            OcrResult.model_validate(data)
