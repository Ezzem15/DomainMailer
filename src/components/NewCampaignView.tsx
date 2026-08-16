import React, { useState } from 'react';
import { ArrowRight, CheckCircle2, DollarSign } from 'lucide-react';

interface NewCampaignViewProps {
  onCancel: () => void;
}

export const NewCampaignView: React.FC<NewCampaignViewProps> = ({ onCancel }) => {
  const [currentStep, setCurrentStep] = useState<number>(1);
  const [domainName, setDomainName] = useState<string>('');
  const [askingPrice, setAskingPrice] = useState<string>('499');

  const steps = [
    { num: 1, label: 'Domain' },
    { num: 2, label: 'Leads' },
    { num: 3, label: 'Emails' },
    { num: 4, label: 'Send' },
  ];

  return (
    <div className="p-8 max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-slate-900 tracking-tight">New Campaign</h2>
        <p className="text-sm text-slate-500 mt-1">Set up your domain name and sales outreach parameters</p>
      </div>

      {/* 4-Step Progress Header */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between max-w-2xl mx-auto">
          {steps.map((step, idx) => {
            const isCompleted = currentStep > step.num;
            const isActive = currentStep === step.num;
            return (
              <React.Fragment key={step.num}>
                <div className="flex items-center gap-2.5">
                  <div
                    className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                      isActive
                        ? 'bg-blue-600 text-white ring-4 ring-blue-50'
                        : isCompleted
                        ? 'bg-emerald-600 text-white'
                        : 'bg-slate-100 text-slate-400'
                    }`}
                  >
                    {isCompleted ? <CheckCircle2 className="w-4 h-4" /> : step.num}
                  </div>
                  <span
                    className={`text-sm font-semibold ${
                      isActive ? 'text-slate-900' : isCompleted ? 'text-slate-700' : 'text-slate-400'
                    }`}
                  >
                    {step.label}
                  </span>
                </div>
                {idx < steps.length - 1 && (
                  <div
                    className={`h-0.5 flex-1 mx-4 ${
                      currentStep > step.num ? 'bg-emerald-500' : 'bg-slate-200'
                    }`}
                  />
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* Step 1 Form Card */}
      {currentStep === 1 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h3 className="text-lg font-bold text-slate-900">Step 1: Domain & Pricing</h3>
            <p className="text-sm text-slate-500">
              Specify the domain name for sale and your asking price in USD.
            </p>
          </div>

          <div className="space-y-5">
            {/* Domain Name */}
            <div>
              <label htmlFor="input-domain-name" className="block text-xs font-semibold text-slate-700 mb-1.5 uppercase tracking-wider">
                Domain Name
              </label>
              <input
                id="input-domain-name"
                type="text"
                value={domainName}
                onChange={(e) => setDomainName(e.target.value)}
                placeholder="exampledomain.com"
                className="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-shadow shadow-2xs"
              />
            </div>

            {/* Asking Price (Strictly USD formatting per spec) */}
            <div>
              <label htmlFor="input-asking-price" className="block text-xs font-semibold text-slate-700 mb-1.5 uppercase tracking-wider">
                Asking Price
              </label>
              <div className="relative rounded-lg shadow-2xs">
                <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5">
                  <DollarSign className="w-4 h-4 text-slate-500" />
                </div>
                <input
                  id="input-asking-price"
                  type="number"
                  min="1"
                  value={askingPrice}
                  onChange={(e) => setAskingPrice(e.target.value)}
                  placeholder="499"
                  className="w-full pl-9 pr-3.5 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-shadow"
                />
              </div>
              <p className="text-xs text-slate-400 mt-1.5">Currency is automatically formatted in USD ($).</p>
            </div>
          </div>

          {/* Form Actions */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              id="btn-new-campaign-cancel"
              type="button"
              onClick={onCancel}
              className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              id="btn-new-campaign-next"
              type="button"
              onClick={() => setCurrentStep(2)}
              disabled={!domainName.trim()}
              className="inline-flex items-center gap-2 px-5 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
            >
              <span>Continue to Leads</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Step 2 Shell */}
      {currentStep === 2 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h3 className="text-lg font-bold text-slate-900">Step 2: Leads Selection (Phase 1 Shell)</h3>
            <p className="text-sm text-slate-500">
              Future campaign lead assignment will connect directly to your prospect database.
            </p>
          </div>

          <div className="p-6 bg-slate-50 border border-slate-200 rounded-xl text-sm text-slate-600 text-center">
            <p className="font-semibold text-slate-800 mb-1">Targeting for {domainName || 'domain'}</p>
            <p>Asking price: ${askingPrice || '499'} USD</p>
            <p className="text-xs text-slate-400 mt-2">
              Leads step design supports: Paste Leads, Add One Lead, and Import CSV.
            </p>
          </div>

          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setCurrentStep(1)}
              className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
            >
              ← Back to Domain
            </button>
            <button
              type="button"
              onClick={() => onCancel()}
              className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
            >
              Return to Dashboard
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

