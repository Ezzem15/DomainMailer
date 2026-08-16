import React, { useState, useRef } from 'react';
import { X, UploadCloud, FileText, CheckCircle2, AlertCircle } from 'lucide-react';
import { Lead } from '../types';
import { parseCsvText, detectCsvHeaders, normalizeEmail } from '../services/leadParser';

interface CsvImportModalProps {
  isOpen: boolean;
  existingEmails: string[];
  onClose: () => void;
  onImport: (newLeads: Array<Omit<Lead, 'id' | 'createdAt'>>) => void;
}

export const CsvImportModal: React.FC<CsvImportModalProps> = ({
  isOpen,
  existingEmails,
  onClose,
  onImport,
}) => {
  const [fileName, setFileName] = useState('');
  const [csvRaw, setCsvRaw] = useState('');
  const [headers, setHeaders] = useState<string[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [needsManualMapping, setNeedsManualMapping] = useState(false);
  const [result, setResult] = useState<{
    added: number;
    skippedDuplicates: number;
    errors: string[];
  } | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileChange = (file: File) => {
    if (!file) return;
    setFileName(file.name);
    const reader = new FileReader();
    reader.onload = (e) => {
      const content = (e.target?.result as string) || '';
      setCsvRaw(content);

      const firstLine = content.split(/\r?\n/)[0] || '';
      const rawHeaders = firstLine.split(',').map((h) => h.trim().replace(/^"|"$/g, ''));
      setHeaders(rawHeaders);

      const autoDetected = detectCsvHeaders(rawHeaders);
      setMapping(autoDetected);

      if (!autoDetected['email']) {
        setNeedsManualMapping(true);
      } else {
        setNeedsManualMapping(false);
      }
    };
    reader.readAsText(file);
  };

  const handleProcessImport = () => {
    if (!csvRaw) return;

    const parseResult = parseCsvText(csvRaw, mapping);
    const existingSet = new Set(existingEmails.map((e) => normalizeEmail(e)));

    const validUnique: Array<Omit<Lead, 'id' | 'createdAt'>> = [];
    let duplicateCount = 0;

    parseResult.leads.forEach((l) => {
      const normalized = normalizeEmail(l.email);
      if (existingSet.has(normalized)) {
        duplicateCount++;
      } else {
        existingSet.add(normalized);
        validUnique.push(l);
      }
    });

    if (validUnique.length > 0) {
      onImport(validUnique);
    }

    setResult({
      added: validUnique.length,
      skippedDuplicates: duplicateCount,
      errors: parseResult.errors,
    });
  };

  const handleResetAndClose = () => {
    setFileName('');
    setCsvRaw('');
    setHeaders([]);
    setMapping({});
    setNeedsManualMapping(false);
    setResult(null);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
      <div className="bg-white rounded-xl shadow-xl border border-slate-200 w-full max-w-lg overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <h3 className="text-lg font-bold text-slate-900">Import CSV Leads</h3>
          <button
            onClick={handleResetAndClose}
            className="text-slate-400 hover:text-slate-600 transition-colors p-1 rounded-md cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {!result ? (
            <>
              {/* File dropzone */}
              <div
                onClick={() => fileInputRef.current?.click()}
                className="border-2 border-dashed border-slate-300 hover:border-blue-500 rounded-xl p-8 text-center bg-slate-50/50 hover:bg-blue-50/20 transition-colors cursor-pointer"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,text/csv"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files && e.target.files[0]) {
                      handleFileChange(e.target.files[0]);
                    }
                  }}
                />

                <UploadCloud className="w-10 h-10 text-slate-400 mx-auto mb-2" />
                <p className="text-sm font-semibold text-slate-700">
                  {fileName || 'Click or drag a .csv file here'}
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  Columns for Name, Email, and Company are automatically detected
                </p>
              </div>

              {/* Automatic detection summary or mapping */}
              {headers.length > 0 && !needsManualMapping && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>
                    Ready to import. Email column detected as: <strong>{mapping['email']}</strong>
                  </span>
                </div>
              )}

              {/* Manual Mapping Form (fallback) */}
              {needsManualMapping && (
                <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg space-y-3">
                  <div className="text-xs font-semibold text-slate-700">Map CSV Columns</div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div>
                      <label className="block text-slate-600 mb-1">Email Column *</label>
                      <select
                        value={mapping['email'] || ''}
                        onChange={(e) => setMapping({ ...mapping, email: e.target.value })}
                        className="w-full p-2 bg-white border border-slate-300 rounded text-slate-800"
                      >
                        <option value="">-- Select --</option>
                        {headers.map((h) => (
                          <option key={h} value={h}>
                            {h}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="block text-slate-600 mb-1">First Name</label>
                      <select
                        value={mapping['firstName'] || ''}
                        onChange={(e) => setMapping({ ...mapping, firstName: e.target.value })}
                        className="w-full p-2 bg-white border border-slate-300 rounded text-slate-800"
                      >
                        <option value="">-- Optional --</option>
                        {headers.map((h) => (
                          <option key={h} value={h}>
                            {h}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="block text-slate-600 mb-1">Last Name</label>
                      <select
                        value={mapping['lastName'] || ''}
                        onChange={(e) => setMapping({ ...mapping, lastName: e.target.value })}
                        className="w-full p-2 bg-white border border-slate-300 rounded text-slate-800"
                      >
                        <option value="">-- Optional --</option>
                        {headers.map((h) => (
                          <option key={h} value={h}>
                            {h}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="block text-slate-600 mb-1">Company</label>
                      <select
                        value={mapping['company'] || ''}
                        onChange={(e) => setMapping({ ...mapping, company: e.target.value })}
                        className="w-full p-2 bg-white border border-slate-300 rounded text-slate-800"
                      >
                        <option value="">-- Optional --</option>
                        {headers.map((h) => (
                          <option key={h} value={h}>
                            {h}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>
              )}

              {/* Actions */}
              <div className="flex items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={handleResetAndClose}
                  className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleProcessImport}
                  disabled={!csvRaw || (needsManualMapping && !mapping['email'])}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
                >
                  Import Leads
                </button>
              </div>
            </>
          ) : (
            /* Results Screen */
            <div className="space-y-4">
              <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg space-y-2">
                <div className="flex items-center gap-2 text-emerald-700 font-semibold text-sm">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                  <span>{result.added} leads added</span>
                </div>

                {result.skippedDuplicates > 0 && (
                  <p className="text-xs text-slate-600 pl-7">
                    {result.skippedDuplicates} duplicate leads skipped.
                  </p>
                )}

                {result.errors.length > 0 && (
                  <p className="text-xs text-amber-700 pl-7">
                    {result.errors.length} rows could not be added.
                  </p>
                )}
              </div>

              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={handleResetAndClose}
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
                >
                  Done
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
