import React, { useState, useEffect } from 'react';
import {
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  DollarSign,
  Plus,
  FileSpreadsheet,
  ClipboardList,
  Trash2,
  Sparkles,
  Send,
  AlertCircle,
  Check,
} from 'lucide-react';
import { Campaign, Lead } from '../types';
import { normalizeDomain, validatePrice } from '../services/leadParser';
import { AddLeadModal } from './AddLeadModal';
import { PasteLeadsModal } from './PasteLeadsModal';
import { CsvImportModal } from './CsvImportModal';

interface NewCampaignViewProps {
  initialCampaignId?: string | null;
  globalLeads: Lead[];
  onSaveCampaign: (campaignData: Omit<Campaign, 'id' | 'createdAt' | 'updatedAt'>, existingId?: string) => Campaign;
  onAddGlobalLead: (lead: Omit<Lead, 'id' | 'createdAt'>) => void;
  onBatchAddGlobalLeads: (leads: Array<Omit<Lead, 'id' | 'createdAt'>>) => void;
  onComplete: () => void;
  onCancel: () => void;
  getCampaignById: (id: string) => Campaign | undefined;
}

export const NewCampaignView: React.FC<NewCampaignViewProps> = ({
  initialCampaignId,
  globalLeads,
  onSaveCampaign,
  onAddGlobalLead,
  onBatchAddGlobalLeads,
  onComplete,
  onCancel,
  getCampaignById,
}) => {
  const [campaignId, setCampaignId] = useState<string | null>(initialCampaignId || null);
  const [currentStep, setCurrentStep] = useState<number>(1);
  const [domainName, setDomainName] = useState<string>('');
  const [askingPrice, setAskingPrice] = useState<string>('499');
  const [campaignLeadIds, setCampaignLeadIds] = useState<string[]>([]);
  const [errors, setErrors] = useState<{ domain?: string; price?: string }>({});
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Modals
  const [isAddLeadModalOpen, setIsAddLeadModalOpen] = useState<boolean>(false);
  const [isPasteModalOpen, setIsPasteModalOpen] = useState<boolean>(false);
  const [isCsvModalOpen, setIsCsvModalOpen] = useState<boolean>(false);

  // Load existing campaign if editing
  useEffect(() => {
    if (initialCampaignId) {
      const camp = getCampaignById(initialCampaignId);
      if (camp) {
        setCampaignId(camp.id);
        setDomainName(camp.domainName);
        setAskingPrice(String(camp.askingPrice));
        setCampaignLeadIds(camp.leadIds || []);
        setCurrentStep(camp.currentStep || 1);
      }
    }
  }, [initialCampaignId]);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage(null);
    }, 4000);
  };

  const steps = [
    { num: 1, label: 'Domain' },
    { num: 2, label: 'Leads' },
    { num: 3, label: 'Emails' },
    { num: 4, label: 'Send' },
  ];

  // Selected leads for this campaign
  const campaignLeads = globalLeads.filter((l) => campaignLeadIds.includes(l.id));

  const handleStep1Continue = () => {
    const errs: { domain?: string; price?: string } = {};
    const normDomain = normalizeDomain(domainName);
    if (!normDomain) {
      errs.domain = 'Please enter a valid domain name.';
    }

    const priceValidation = validatePrice(askingPrice);
    if (!priceValidation.isValid || priceValidation.value === null) {
      errs.price = priceValidation.error || 'Please enter a valid positive asking price.';
    }

    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }

    setErrors({});
    setDomainName(normDomain);

    // Save or update draft
    const saved = onSaveCampaign(
      {
        domainName: normDomain,
        askingPrice: priceValidation.value,
        status: 'Draft',
        currentStep: 2,
        leadIds: campaignLeadIds,
      },
      campaignId || undefined
    );
    setCampaignId(saved.id);
    setCurrentStep(2);
  };

  const handleStepChange = (targetStep: number) => {
    if (targetStep === 1) {
      setCurrentStep(1);
      return;
    }

    if (currentStep === 1 && targetStep > 1) {
      handleStep1Continue();
      return;
    }

    // Auto-save draft on step navigation
    if (campaignId) {
      const priceVal = validatePrice(askingPrice).value || 499;
      onSaveCampaign(
        {
          domainName: normalizeDomain(domainName) || domainName,
          askingPrice: priceVal,
          status: 'Draft',
          currentStep: targetStep,
          leadIds: campaignLeadIds,
        },
        campaignId
      );
    }
    setCurrentStep(targetStep);
  };

  const handleAddOneLead = (newLeadData: Omit<Lead, 'id' | 'createdAt'>) => {
    const existing = globalLeads.find((l) => l.email.toLowerCase() === newLeadData.email.toLowerCase());
    let targetId: string;

    if (existing) {
      targetId = existing.id;
    } else {
      const newId = `lead_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
      const leadObj: Lead = {
        ...newLeadData,
        id: newId,
        createdAt: new Date().toISOString(),
      };
      onAddGlobalLead(newLeadData);
      targetId = newId;
    }

    if (!campaignLeadIds.includes(targetId)) {
      const updatedIds = [...campaignLeadIds, targetId];
      setCampaignLeadIds(updatedIds);
      if (campaignId) {
        onSaveCampaign(
          {
            domainName,
            askingPrice: Number(askingPrice) || 499,
            status: 'Draft',
            currentStep: 2,
            leadIds: updatedIds,
          },
          campaignId
        );
      }
      showToast(`Lead ${newLeadData.email} added to campaign`);
    } else {
      showToast(`Lead ${newLeadData.email} is already in this campaign`);
    }
  };

  const handleBatchImportLeads = (newLeadsData: Array<Omit<Lead, 'id' | 'createdAt'>>) => {
    const newlyAddedIds: string[] = [];
    let duplicates = 0;

    // Filter duplicates
    newLeadsData.forEach((leadData, idx) => {
      const existing = globalLeads.find((l) => l.email.toLowerCase() === leadData.email.toLowerCase());
      if (existing) {
        if (!campaignLeadIds.includes(existing.id) && !newlyAddedIds.includes(existing.id)) {
          newlyAddedIds.push(existing.id);
        } else {
          duplicates++;
        }
      } else {
        const newId = `lead_${Date.now()}_${idx}_${Math.random().toString(36).substr(2, 6)}`;
        newlyAddedIds.push(newId);
      }
    });

    onBatchAddGlobalLeads(newLeadsData);
    const updatedIds = Array.from(new Set([...campaignLeadIds, ...newlyAddedIds]));
    setCampaignLeadIds(updatedIds);

    if (campaignId) {
      onSaveCampaign(
        {
          domainName,
          askingPrice: Number(askingPrice) || 499,
          status: 'Draft',
          currentStep: 2,
          leadIds: updatedIds,
        },
        campaignId
      );
    }

    const addedCount = newlyAddedIds.length;
    let toast = `${addedCount} leads added`;
    if (duplicates > 0) {
      toast += `, ${duplicates} duplicates skipped`;
    }
    showToast(toast);
  };

  const handleRemoveLeadFromCampaign = (leadId: string) => {
    const updatedIds = campaignLeadIds.filter((id) => id !== leadId);
    setCampaignLeadIds(updatedIds);
    if (campaignId) {
      onSaveCampaign(
        {
          domainName,
          askingPrice: Number(askingPrice) || 499,
          status: 'Draft',
          currentStep: 2,
          leadIds: updatedIds,
        },
        campaignId
      );
    }
  };

  return (
    <div className="p-8 max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 tracking-tight">
            {campaignId ? `Edit Campaign: ${domainName || 'Draft'}` : 'New Campaign'}
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            {campaignId ? 'Modify campaign parameters and prospective buyers' : 'Set up your domain name and sales outreach parameters'}
          </p>
        </div>
        {campaignId && (
          <span className="px-2.5 py-1 rounded bg-slate-100 text-slate-600 text-xs font-semibold uppercase tracking-wider">
            Draft Saved
          </span>
        )}
      </div>

      {/* 4-Step Progress Header */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between max-w-2xl mx-auto">
          {steps.map((step, idx) => {
            const isCompleted = currentStep > step.num;
            const isActive = currentStep === step.num;
            return (
              <React.Fragment key={step.num}>
                <button
                  type="button"
                  onClick={() => handleStepChange(step.num)}
                  className="flex items-center gap-2.5 cursor-pointer group focus:outline-none"
                >
                  <div
                    className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                      isActive
                        ? 'bg-blue-600 text-white ring-4 ring-blue-50'
                        : isCompleted
                        ? 'bg-emerald-600 text-white'
                        : 'bg-slate-100 text-slate-400 group-hover:bg-slate-200'
                    }`}
                  >
                    {isCompleted ? <CheckCircle2 className="w-4 h-4" /> : step.num}
                  </div>
                  <span
                    className={`text-sm font-semibold transition-colors ${
                      isActive ? 'text-blue-600' : isCompleted ? 'text-slate-700' : 'text-slate-400 group-hover:text-slate-600'
                    }`}
                  >
                    {step.label}
                  </span>
                </button>
                {idx < steps.length - 1 && (
                  <div
                    className={`h-0.5 flex-1 mx-4 transition-colors ${
                      currentStep > step.num ? 'bg-emerald-500' : 'bg-slate-200'
                    }`}
                  />
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* Toast message banner */}
      {toastMessage && (
        <div className="p-3.5 bg-blue-50 border border-blue-200 text-blue-800 rounded-xl text-sm font-medium flex items-center gap-2 animate-fade-in shadow-2xs">
          <Check className="w-4 h-4 text-blue-600 shrink-0" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* STEP 1: Domain & Pricing */}
      {currentStep === 1 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h3 className="text-lg font-bold text-slate-900">Step 1 of 4: Domain Details</h3>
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
                onChange={(e) => {
                  setDomainName(e.target.value);
                  if (errors.domain) setErrors({ ...errors, domain: undefined });
                }}
                placeholder="exampledomain.com"
                className={`w-full px-3.5 py-2.5 bg-white border rounded-lg text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 transition-shadow ${
                  errors.domain ? 'border-red-500' : 'border-slate-300'
                }`}
              />
              {errors.domain && (
                <p className="text-xs text-red-600 mt-1.5 flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>{errors.domain}</span>
                </p>
              )}
            </div>

            {/* Asking Price */}
            <div>
              <label htmlFor="input-asking-price" className="block text-xs font-semibold text-slate-700 mb-1.5 uppercase tracking-wider">
                Asking Price (USD)
              </label>
              <div className="relative rounded-lg shadow-2xs">
                <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5">
                  <DollarSign className="w-4 h-4 text-slate-500" />
                </div>
                <input
                  id="input-asking-price"
                  type="text"
                  value={askingPrice}
                  onChange={(e) => {
                    setAskingPrice(e.target.value);
                    if (errors.price) setErrors({ ...errors, price: undefined });
                  }}
                  placeholder="499"
                  className={`w-full pl-9 pr-3.5 py-2.5 bg-white border rounded-lg text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 transition-shadow ${
                    errors.price ? 'border-red-500' : 'border-slate-300'
                  }`}
                />
              </div>
              {errors.price ? (
                <p className="text-xs text-red-600 mt-1.5 flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>{errors.price}</span>
                </p>
              ) : (
                <p className="text-xs text-slate-400 mt-1.5">Enter price in USD (e.g. 499).</p>
              )}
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
              onClick={handleStep1Continue}
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
            >
              <span>Continue to Leads</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 2: Leads Management */}
      {currentStep === 2 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-lg font-bold text-slate-900">Step 2 of 4: Campaign Leads</h3>
              <p className="text-sm text-slate-500">
                Add prospective buyer leads specifically for <span className="font-semibold text-slate-800">{domainName}</span>.
              </p>
            </div>

            {/* 3 Action Buttons */}
            <div className="flex items-center gap-2">
              <button
                id="btn-campaign-paste-leads"
                type="button"
                onClick={() => setIsPasteModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
              >
                <ClipboardList className="w-3.5 h-3.5 text-slate-500" />
                <span>Paste Leads</span>
              </button>

              <button
                id="btn-campaign-add-lead"
                type="button"
                onClick={() => setIsAddLeadModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5 text-slate-500" />
                <span>+ Add One Lead</span>
              </button>

              <button
                id="btn-campaign-import-csv"
                type="button"
                onClick={() => setIsCsvModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
              >
                <FileSpreadsheet className="w-3.5 h-3.5 text-slate-500" />
                <span>Import CSV</span>
              </button>
            </div>
          </div>

          {/* Table of Campaign Leads */}
          {campaignLeads.length === 0 ? (
            <div className="py-12 px-4 bg-slate-50 border border-dashed border-slate-300 rounded-xl text-center">
              <p className="text-sm font-semibold text-slate-700 mb-1">No leads added to this campaign yet</p>
              <p className="text-xs text-slate-500 max-w-sm mx-auto mb-4">
                Use Paste Leads, Add One Lead, or Import CSV to populate prospective buyers.
              </p>
              <button
                type="button"
                onClick={() => setIsPasteModalOpen(true)}
                className="px-4 py-2 bg-white border border-slate-300 hover:border-blue-500 hover:text-blue-600 text-slate-700 text-xs font-semibold rounded-lg shadow-2xs transition-all cursor-pointer"
              >
                Paste Your Leads Now
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full text-left text-sm border-collapse">
                <thead className="bg-slate-50 text-slate-600 text-xs font-bold uppercase tracking-wider border-b border-slate-200">
                  <tr>
                    <th className="py-3 px-4">Name</th>
                    <th className="py-3 px-4">Email</th>
                    <th className="py-3 px-4">Company</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {campaignLeads.map((lead) => (
                    <tr key={lead.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3 px-4 font-medium text-slate-900">
                        {lead.firstName || lead.lastName
                          ? `${lead.firstName} ${lead.lastName}`.trim()
                          : '—'}
                      </td>
                      <td className="py-3 px-4 text-slate-600 font-mono text-xs">{lead.email}</td>
                      <td className="py-3 px-4 text-slate-600">{lead.company || '—'}</td>
                      <td className="py-3 px-4 text-right">
                        <button
                          type="button"
                          onClick={() => handleRemoveLeadFromCampaign(lead.id)}
                          className="text-xs font-semibold text-red-600 hover:text-red-700 hover:underline cursor-pointer"
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Bottom stats & Navigation */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <span className="text-xs font-semibold text-slate-500">
              {campaignLeads.length} {campaignLeads.length === 1 ? 'lead' : 'leads'} in campaign
            </span>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => handleStepChange(1)}
                className="inline-flex items-center gap-1.5 px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
              >
                <ArrowLeft className="w-4 h-4" />
                <span>Back to Domain</span>
              </button>
              <button
                type="button"
                onClick={() => handleStepChange(3)}
                className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
              >
                <span>Continue to Emails</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* STEP 3: Generate Emails (Polished Phase 2 Placeholder) */}
      {currentStep === 3 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h3 className="text-lg font-bold text-slate-900">Step 3 of 4: Generate Emails</h3>
            <p className="text-sm text-slate-500">
              Your email sequence will be generated here.
            </p>
          </div>

          {/* Disabled AI Generation Button */}
          <div className="flex items-center gap-3 p-4 bg-slate-50 border border-slate-200 rounded-xl">
            <button
              type="button"
              disabled
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-slate-200 text-slate-400 font-semibold text-sm rounded-lg cursor-not-allowed shadow-none"
            >
              <Sparkles className="w-4 h-4 text-slate-400" />
              <span>Generate with AI</span>
            </button>
            <span className="text-xs text-slate-500 italic">
              Available in the next phase
            </span>
          </div>

          {/* 5 Empty Sequence Cards */}
          <div className="space-y-3">
            {[
              { title: 'Initial Email', desc: 'Direct value proposition focusing on brand clarity and domain ownership.' },
              { title: 'Follow-up 1', desc: 'Brief nudge asking if domain acquisition fits current roadmap.' },
              { title: 'Follow-up 2', desc: 'Focus on brand security and clean URL for marketing.' },
              { title: 'Follow-up 3', desc: 'Quick status check before reaching out to alternative buyers.' },
              { title: 'Follow-up 4', desc: 'Polite breakup message / final opportunity.' },
            ].map((seq, idx) => (
              <div
                key={idx}
                className="p-4 bg-slate-50 border border-dashed border-slate-300 rounded-xl flex items-center justify-between"
              >
                <div>
                  <h4 className="text-sm font-bold text-slate-700">{seq.title}</h4>
                  <p className="text-xs text-slate-500 mt-0.5">{seq.desc}</p>
                </div>
                <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider shrink-0 ml-4">
                  Pending Generation
                </span>
              </div>
            ))}
          </div>

          {/* Navigation */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => handleStepChange(2)}
              className="inline-flex items-center gap-1.5 px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Leads</span>
            </button>
            <button
              type="button"
              onClick={() => handleStepChange(4)}
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
            >
              <span>Continue to Send</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 4: Send Settings (Polished Phase 2 Placeholder) */}
      {currentStep === 4 && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h3 className="text-lg font-bold text-slate-900">Step 4 of 4: Send Settings</h3>
            <p className="text-sm text-slate-500">
              Configure your sending parameters and launch your outreach.
            </p>
          </div>

          {/* Send Configuration Summary */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block">From Account</span>
              <p className="text-sm font-semibold text-slate-800">Default SMTP Account</p>
              <p className="text-xs text-slate-500">Configured in global settings</p>
            </div>

            <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block">Daily Limit</span>
              <p className="text-sm font-semibold text-slate-800">50 emails / day</p>
              <p className="text-xs text-slate-500">Safe warm-up threshold</p>
            </div>

            <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block">Delay Between Emails</span>
              <p className="text-sm font-semibold text-slate-800">90 - 150 seconds</p>
              <p className="text-xs text-slate-500">Anti-spam human jitter</p>
            </div>

            <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block">Audience</span>
              <p className="text-sm font-semibold text-slate-800">{campaignLeads.length} Leads Targeted</p>
              <p className="text-xs text-slate-500">Domain: {domainName} (${askingPrice})</p>
            </div>
          </div>

          {/* Start Campaign CTA */}
          <div className="pt-2">
            <button
              type="button"
              disabled
              className="inline-flex items-center gap-2 px-6 py-3 bg-slate-200 text-slate-400 rounded-xl font-bold text-sm cursor-not-allowed shadow-none"
            >
              <Send className="w-4 h-4 text-slate-400" />
              <span>Start Campaign</span>
            </button>
            <p className="text-xs text-slate-500 italic mt-2">
              Configure email generation and sending in the next phases.
            </p>
          </div>

          {/* Navigation */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => handleStepChange(3)}
              className="inline-flex items-center gap-1.5 px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Emails</span>
            </button>
            <button
              type="button"
              onClick={onComplete}
              className="px-5 py-2.5 bg-slate-800 hover:bg-slate-900 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
            >
              Return to Campaigns
            </button>
          </div>
        </div>
      )}

      {/* Modals for Adding Leads */}
      <AddLeadModal
        isOpen={isAddLeadModalOpen}
        onClose={() => setIsAddLeadModalOpen(false)}
        onAddLead={handleAddOneLead}
      />

      <PasteLeadsModal
        isOpen={isPasteModalOpen}
        onClose={() => setIsPasteModalOpen(false)}
        onBatchAddLeads={handleBatchImportLeads}
      />

      <CsvImportModal
        isOpen={isCsvModalOpen}
        onClose={() => setIsCsvModalOpen(false)}
        onBatchAddLeads={handleBatchImportLeads}
      />
    </div>
  );
};
