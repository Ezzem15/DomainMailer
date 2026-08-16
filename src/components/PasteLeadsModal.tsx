import React, { useState } from 'react';
import { X, CheckCircle2, AlertCircle, ChevronDown, ChevronUp } from 'lucide-react';
import { Lead } from '../types';
import { parsePastedLeads, normalizeEmail } from '../services/leadParser';

interface PasteLeadsModalProps {
  isOpen: boolean;
  existingEmails: string[];
  onClose: () => void;
  onImport: (newLeads: Array<Omit<Lead, 'id' | 'createdAt'>>) => void;
}

export const PasteLeadsModal: React.FC<PasteLeadsModalProps> = ({
  isOpen,
  existingEmails,
  onClose,
  onImport,
}) => {
  const [text, setText] = useState('');
  const [result, setResult] = useState<{
    added: number;
    skippedDuplicates: number;
    errors: string[];
  } | null>(null);
  const [showIssues, setShowIssues] = useState(false);

  if (!isOpen) return null;

  const handleProcess = () => {
    if (!text.trim()) return;

    const parsed = parsePastedLeads(text);
    const existingSet = new Set(existingEmails.map((e) => normalizeEmail(e)));

    const validUnique: Array<Omit<Lead, 'id' | 'createdAt'>> = [];
    let duplicateCount = 0;

    parsed.leads.forEach((l) => {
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
      errors: parsed.errors,
    });
  };

  const handleResetAndClose = () => {
    setText('');
    setResult(null);
    setShowIssues(false);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
      <div className="bg-white rounded-xl shadow-xl border border-slate-200 w-full max-w-xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <h3 className="text-lg font-bold text-slate-900">Paste Leads</h3>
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
              <div>
                <p className="text-xs text-slate-500 mb-2">
                  Paste leads one per line. Formats supported:
                </p>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs font-mono text-slate-600 space-y-0.5">
                  <div>john@example.com</div>
                  <div>John Smith, john@example.com, Acme Ltd</div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Lead Entries
                </label>
                <textarea
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder={`john@example.com\nSarah Connor, sarah@cyberdyne.com, Cyberdyne Systems\nAlex Ray, alex@startup.io`}
                  rows={8}
                  className="w-full px-3 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 font-mono placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 resize-none"
                />
              </div>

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
                  onClick={handleProcess}
                  disabled={!text.trim()}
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
                  <div className="pt-2 border-t border-slate-200">
                    <div className="flex items-center justify-between text-amber-700 text-xs font-semibold">
                      <div className="flex items-center gap-1.5">
                        <AlertCircle className="w-4 h-4 text-amber-600" />
                        <span>{result.errors.length} rows could not be added</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowIssues(!showIssues)}
                        className="text-blue-600 hover:text-blue-700 inline-flex items-center gap-0.5 cursor-pointer"
                      >
                        <span>{showIssues ? 'Hide' : 'View Issues'}</span>
                        {showIssues ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>
                    </div>

                    {showIssues && (
                      <div className="mt-2 p-2 bg-white border border-slate-200 rounded text-xs font-mono text-slate-600 max-h-32 overflow-y-auto space-y-1">
                        {result.errors.map((err, i) => (
                          <div key={i}>{err}</div>
                        ))}
                      </div>
                    )}
                  </div>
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
