'use client';

import { useEffect, useRef, useState } from 'react';
import type { InBodyMeasurement, OcrResult } from '@/types';
import { OCR_METRICS, confirmedOcrMeasurement, ocrValues, uploadInBodyOcrFile } from '@/lib/api/ocr';
import type { OcrMetric, OcrValues } from '@/lib/api/ocr';

interface OcrScannerProps {
  onSaveOcrResult: (result: Partial<InBodyMeasurement>) => Promise<void>;
  onSwitchToManual?: () => void;
}

export default function OcrScanner({ onSaveOcrResult, onSwitchToManual }: OcrScannerProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [result, setResult] = useState<OcrResult | null>(null);
  const [values, setValues] = useState<OcrValues>({});
  const [measuredAt, setMeasuredAt] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [stage, setStage] = useState<'idle' | 'scanning' | 'saving' | 'saved'>('idle');
  const [error, setError] = useState('');
  const [selectedMetric, setSelectedMetric] = useState<OcrMetric>('weight_kg');
  const request = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const previewRef = useRef('');
  const busy = useRef(false);
  useEffect(() => () => {
    generation.current += 1;
    request.current?.abort();
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
  }, []);

  const selectFile = (selected?: File) => {
    if (!selected || busy.current) return;
    generation.current += 1;
    request.current?.abort();
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    previewRef.current = '';
    setPreview(''); setFile(null); setResult(null); setValues({});
    setConfirmed(false); setMeasuredAt(''); setStage('idle'); setError('');
    if (selected.size === 0 || selected.size > 10 * 1024 * 1024 ||
        !/\.(jpe?g|png|webp)$/i.test(selected.name) ||
        !['image/jpeg', 'image/png', 'image/webp'].includes(selected.type)) {
      setError('Chọn ảnh JPG, PNG hoặc WebP có nội dung, tối đa 10 MiB.');
      return;
    }
    previewRef.current = URL.createObjectURL(selected);
    setPreview(previewRef.current); setFile(selected);
  };

  const scan = async () => {
    if (!file || busy.current) return;
    busy.current = true;
    const token = ++generation.current;
    request.current = new AbortController();
    setStage('scanning'); setError(''); setResult(null); setConfirmed(false);
    try {
      const data = await uploadInBodyOcrFile(file, request.current.signal);
      if (token !== generation.current) return;
      setResult(data); setValues(ocrValues(data));
    } catch (err) {
      if (token === generation.current) setError(err instanceof Error ? err.message : 'Không quét được phiếu.');
    } finally {
      if (token === generation.current) { setStage('idle'); busy.current = false; }
    }
  };

  const save = async () => {
    if (!result || busy.current) return;
    setError('');
    let measurement: Partial<InBodyMeasurement>;
    try { measurement = confirmedOcrMeasurement(values, measuredAt, confirmed); }
    catch (err) { setError(err instanceof Error ? err.message : 'Vui lòng kiểm tra số liệu.'); return; }
    busy.current = true;
    const token = generation.current;
    setStage('saving');
    try {
      await onSaveOcrResult(measurement);
      if (token === generation.current) setStage('saved');
    } catch (err) {
      if (token === generation.current) {
        setError(err instanceof Error ? err.message : 'Không lưu được; bản nháp vẫn được giữ để thử lại.');
        setStage('idle');
      }
    } finally { busy.current = false; }
  };

  const busyNow = stage === 'scanning' || stage === 'saving';
  const evidence = result?.extracted_fields[selectedMetric]?.evidence;
  const box = evidence?.bbox;
  const hasMetric = OCR_METRICS.some(({ key }) => values[key] !== undefined);
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4" aria-label="Quét phiếu InBody">
      <h3 className="font-bold text-slate-900">Quét phiếu InBody</h3>
      <p className="text-sm text-slate-600">Chọn ảnh → đối chiếu bản nháp → xác nhận ngày đo và lưu. Chỉ số chưa xác nhận chưa được lưu vào hồ sơ.</p>
      <label className="block text-sm font-medium text-slate-800">
        Ảnh phiếu đo (JPG, PNG, WebP; tối đa 10 MiB)
        <input type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          disabled={busyNow} onChange={event => { selectFile(event.target.files?.[0]); event.target.value = ''; }}
          className="block mt-2 w-full text-sm" />
      </label>
      {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      {stage === 'saved' && <p role="status" className="text-emerald-800">Đã lưu kết quả đo vào hồ sơ.</p>}
      <div className="grid gap-5 lg:grid-cols-2">
        {preview && <div>
          <p className="text-xs text-slate-600 mb-2">Ảnh gốc; khung màu chỉ vùng chữ đang đối chiếu sau khi chuẩn hóa hướng ảnh.</p>
          <div className="relative">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={preview} alt="Phiếu InBody đang đối chiếu" className="w-full h-auto rounded-lg" />
            {box && <div aria-hidden="true" className="absolute border-2 border-teal-600 bg-teal-100/20 pointer-events-none"
              style={{ left: `${box[0]*100}%`, top: `${box[1]*100}%`, width: `${(box[2]-box[0])*100}%`, height: `${(box[3]-box[1])*100}%` }} />}
          </div>
        </div>}
        <div className="space-y-4">
          {file && !result && <button type="button" onClick={scan} disabled={busyNow}
            className="rounded-lg bg-teal-700 px-4 py-2 text-white disabled:opacity-50">
            {stage === 'scanning' ? 'Đang đọc phiếu…' : 'Bắt đầu quét'}
          </button>}
          {result && <>
            <p role="status" className="font-medium text-slate-800">
              {Object.keys(result.extracted_fields).length ? 'Bản nháp cần đối chiếu và chỉnh sửa.' : 'Chưa đọc được chỉ số đủ rõ. Bạn có thể nhập tay bên dưới.'}
            </p>
            {result.warnings.length > 0 && <ul className="list-disc pl-5 text-sm text-amber-900" aria-label="Cảnh báo OCR">
              {result.warnings.map((warning, i) => <li key={i}>{warning}</li>)}
            </ul>}
            {result.parser_version !== 'inbody-paddle-v2' && <p className="text-sm text-amber-900">Kết quả từ bộ đọc cũ chưa có vùng bằng chứng. Vui lòng đối chiếu toàn bộ ảnh.</p>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {OCR_METRICS.map(metric => {
                const field = result.extracted_fields[metric.key];
                const changed = field && values[metric.key] !== field.value;
                return <div key={metric.key}>
                  <label htmlFor={`ocr-${metric.key}`} className="block text-sm text-slate-800">{metric.label}</label>
                  <input id={`ocr-${metric.key}`} type="number" step="0.1" min={metric.min} max={metric.max}
                    disabled={busyNow || stage === 'saved'} value={values[metric.key] ?? ''}
                    onFocus={() => setSelectedMetric(metric.key)}
                    onChange={event => { setValues(old => ({ ...old, [metric.key]: event.target.value === '' ? undefined : Number(event.target.value) })); setConfirmed(false); }}
                    className="mt-1 w-full rounded border border-slate-300 p-2 text-slate-900" />
                  <p className="mt-1 text-xs text-slate-600">
                    {field ? `Trang ${field.page_number}: ${field.raw_text}${changed ? ' — đã chỉnh sửa' : ''}` : 'Chưa đọc được; để trống nếu không biết.'}
                  </p>
                </div>;
              })}
            </div>
            {evidence && <p className="text-xs text-slate-600">Vùng chữ: {evidence.text}. Điểm nhận diện chữ: {evidence.recognition_score.toFixed(2)} (không phải xác suất chỉ số đúng).</p>}
            <p className="text-xs text-slate-600">BMI được tính từ cân nặng và chiều cao khi lưu; không lấy số do AI suy đoán.</p>
            <label className="block text-sm text-slate-800">Ngày giờ đo trên phiếu
              <input type="datetime-local" value={measuredAt} disabled={busyNow || stage === 'saved'}
                onChange={event => { setMeasuredAt(event.target.value); setConfirmed(false); }}
                className="block mt-1 rounded border border-slate-300 p-2" />
            </label>
            <p className="text-xs text-slate-600">Nhập ngày giờ của lần đo, không phải ngày tải ảnh. Hệ thống chưa tự đọc ngày trên phiếu.</p>
            <label className="flex gap-2 text-sm text-slate-800">
              <input type="checkbox" checked={confirmed} disabled={busyNow || stage === 'saved'} onChange={event => setConfirmed(event.target.checked)} />
              Tôi đã đối chiếu các chỉ số và ngày giờ đo với phiếu gốc.
            </label>
            <button type="button" onClick={save} disabled={busyNow || stage === 'saved' || !confirmed || !measuredAt || !hasMetric}
              className="rounded-lg bg-teal-700 px-4 py-2 text-white disabled:opacity-50">
              {stage === 'saving' ? 'Đang lưu…' : 'Xác nhận và lưu lần đo'}
            </button>
          </>}
          {onSwitchToManual && <button type="button" disabled={busyNow} onClick={onSwitchToManual}
            className="block text-sm underline text-teal-800">Chuyển sang nhập thủ công</button>}
        </div>
      </div>
    </section>
  );
}
