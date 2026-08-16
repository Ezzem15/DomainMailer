import React from 'react';
import { Plus, FolderKanban } from 'lucide-react';

interface CampaignsViewProps {
  onCreateCampaign: () => void;
}

export const CampaignsView: React.FC<CampaignsViewProps> = ({ onCreateCampaign }) => {
  return (
    <div className="p-8 max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 tracking-tight">Campaigns</h2>
          <p className="text-sm text-slate-500 mt-1">Manage and track your domain sales campaigns</p>
        </div>
        <button
          id="btn-campaigns-new"
          onClick={onCreateCampaign}
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Campaign</span>
        </button>
      </div>

      {/* Empty State */}
      <div className="bg-white rounded-xl border border-slate-200 p-12 text-center shadow-xs">
        <div className="w-16 h-16 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center mx-auto mb-4 shadow-2xs">
          <FolderKanban className="w-8 h-8" />
        </div>
        <h3 className="text-lg font-bold text-slate-900 mb-1">No active campaigns</h3>
        <p className="text-sm text-slate-500 max-w-md mx-auto mb-6">
          Your outreach campaigns will appear here once created. Each campaign will display its own statistics.
        </p>
        <button
          id="btn-campaigns-create-first"
          onClick={onCreateCampaign}
          className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>Create Your First Campaign</span>
        </button>
      </div>
    </div>
  );
};

