import test from 'node:test';
import assert from 'node:assert/strict';
import { OCR_METRICS, ocrValues, confirmedOcrMeasurement, uploadInBodyOcrFile } from '../src/lib/api/ocr.ts';
import { saveInBodyMeasurement } from '../src/lib/api/measurements.ts';

const result = {
  document_type: 'inbody_result', parser_version: 'inbody-paddle-v2', status: 'needs_confirmation',
  extracted_fields: { bfm_kg: { value: 0, raw_text: 'Body Fat Mass 0 kg', page_number: 1,
    confidence: null, evidence: { line_ids: ['p1-l1'], bbox: [.1,.1,.5,.2], text: 'Body Fat Mass 0 kg', recognition_score: .98 } },
    body_water_l: { value: 38.5, raw_text: '38.5 L', page_number: 1 } },
  unresolved_fields: ['weight_kg'], warnings: ['Cần đối chiếu trang gốc.'],
};

test('OCR confirmation preserves zero/water/date and requires explicit review', () => {
  assert.equal(OCR_METRICS.length, 7);
  const values = ocrValues(result);
  assert.deepEqual(values, { bfm_kg: 0, body_water_l: 38.5 });
  assert.throws(() => confirmedOcrMeasurement(values, '', true), /ngày giờ/);
  assert.throws(() => confirmedOcrMeasurement(values, '2026-01-01T12:00', false), /xác nhận/);
  assert.throws(() => confirmedOcrMeasurement({}, '2026-01-01T12:00', true), /ít nhất/);
  assert.throws(() => confirmedOcrMeasurement({ weight_kg: -1 }, '2026-01-01T12:00', true), /khoảng/);
  const data = confirmedOcrMeasurement(values, '2026-01-01T12:00:00+07:00', true);
  assert.equal(data.measured_at, '2026-01-01T05:00:00.000Z');
  assert.equal(data.bfm_kg, 0);
  assert.equal(data.body_water_l, 38.5);
  assert.equal(data.confirmed_by_user, true);
  assert.equal(data.source_type, 'ocr_confirmed');
  assert.equal(data.evidence, undefined);
});

test('OCR transport keeps evidence, warnings and unresolved fields', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify(result), { status: 200 });
  try {
    const data = await uploadInBodyOcrFile(new File(['synthetic'], 'report.png', { type: 'image/png' }));
    assert.deepEqual(data, result);
    await assert.rejects(() => uploadInBodyOcrFile(new File(['bad'], 'report.pdf', { type: 'application/pdf' })), /JPG/);
  } finally { globalThis.fetch = original; }
});

test('measurement wire payload keeps zero metrics and OCR date', async () => {
  const original = globalThis.fetch;
  let sent;
  globalThis.fetch = async (_, options) => {
    sent = JSON.parse(options.body);
    return new Response(JSON.stringify({ id: 'synthetic', ...sent }), { status: 201 });
  };
  try {
    await saveInBodyMeasurement({ bfm_kg: 0, smm_kg: 0, pbf_percent: 0, body_water_l: 38.5,
      measured_at: '2026-01-01T05:00:00.000Z', source_type: 'ocr_confirmed', confirmed_by_user: true });
    assert.equal(sent.bfm_kg, 0);
    assert.equal(sent.smm_kg, 0);
    assert.equal(sent.pbf_percent, 0);
    assert.equal(sent.body_water_l, 38.5);
    await assert.rejects(() => saveInBodyMeasurement({ weight_kg: 72, source_type: 'ocr_confirmed' }), /xác nhận/);
  } finally { globalThis.fetch = original; }
});

test('empty OCR renders honest initial state and a real manual path', async () => {
  const React = await import('react');
  const { renderToStaticMarkup } = await import('react-dom/server');
  const { default: Scanner } = await import('../src/components/inbody/OcrScanner.tsx');
  const html = renderToStaticMarkup(React.createElement(Scanner, { onSaveOcrResult: async () => {}, onSwitchToManual: () => {} }));
  assert.match(html, /Chuyển sang nhập thủ công/);
  assert.doesNotMatch(html, /Bóc tách thành công|value="72/);
  assert.match(html, /image\/webp/);
});
