import React from 'react';
import { Mail, Plus } from 'lucide-react';

interface DashboardViewProps {
  onCreateCampaign: () => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({ onCreateCampaign }) => {
  return (
    <div className="p-8 flex items-center justify-center min-h-[calc(100vh-10rem)]">
      <div className="max-w-md w-full text-center">
        <div className="w-20 h-20 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-6 shadow-2xs">
          <Mail className="w-10 h-10 text-blue-600" />
        </div>

        <h2 className="text-2xl font-bold text-slate-900 mb-2 tracking-tight">
          No campaigns yet
        </h2>
        <p className="text-slate-500 mb-8 text-sm leading-relaxed">
          Create your first domain outreach campaign to start connecting with potential buyers.
        </p>

        <button
          id="btn-dashboard-create-campaign-cta"
          onClick={onCreateCampaign}
          className="bg-white border border-slate-200 hover:border-blue-500 hover:text-blue-600 px-6 py-3 rounded-xl font-semibold shadow-xs transition-all inline-flex items-center gap-2 text-slate-800 cursor-pointer text-sm"
        >
          <Plus className="w-4 h-4 text-blue-600" />
          <span>Create Campaign</span>
        </button>

        {/* Quick Tips and Architecture Status Cards */}
        <div className="mt-12 grid grid-cols-2 gap-4 text-left">
          <div className="p-4 bg-white border border-slate-200 rounded-xl shadow-2xs">
            <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block mb-1">
              Quick Tip
            </span>
            <p className="text-xs text-slate-600 leading-relaxed">
              Add your domain, set an asking price, and paste your leads to get started.
            </p>
          </div>

          <div className="p-4 bg-white border border-slate-200 rounded-xl shadow-2xs">
            <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest block mb-1">
              Phase 1 Ready
            </span>
            <p className="text-xs text-slate-600 leading-relaxed">
              Leads and Settings are fully functional. Connect your AI API in settings.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

