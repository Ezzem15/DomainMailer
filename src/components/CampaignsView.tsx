import React, { useState } from 'react';
import {
  Plus,
  FolderKanban,
  ExternalLink,
  Edit2,
  Copy,
  Trash2,
  DollarSign,
  Users,
  AlertTriangle,
} from 'lucide-react';
import { Campaign, CampaignStatus } from '../types';

interface CampaignsViewProps {
  campaigns: Campaign[];
  onCreateCampaign: () => void;
  onEditCampaign: (campaignId: string) => void;
  onDuplicateCampaign: (campaignId: string) => void;
  onDeleteCampaign: (campaignId: string) => void;
}

export const CampaignsView: React.FC<CampaignsViewProps> = ({
  campaigns,
  onCreateCampaign,
  onEditCampaign,
  onDuplicateCampaign,
  onDeleteCampaign,
}) => {
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null);

  const getStatusBadge = (status: CampaignStatus) => {
    switch (status) {
      case 'Running':
        return (
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
            Running
          </span>
        );
      case 'Ready':
        return (
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-50 text-blue-700 border border-blue-200">
            Ready
          </span>
        );
      case 'Paused':
        return (
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
            Paused
          </span>
        );
      case 'Completed':
        return (
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-700 border border-slate-200">
            Completed
          </span>
        );
      case 'Draft':
      default:
        return (
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-600 border border-slate-200">
            Draft
          </span>
        );
    }
  };

  const campaignToDelete = campaigns.find((c) => c.id === deleteTargetId);

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6">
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

      {/* Campaigns Grid or Empty State */}
      {campaigns.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-12 text-center shadow-xs">
          <div className="w-16 h-16 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center mx-auto mb-4 shadow-2xs">
            <FolderKanban className="w-8 h-8" />
          </div>
          <h3 className="text-lg font-bold text-slate-900 mb-1">No active campaigns</h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto mb-6">
            Your outreach campaigns will appear here once created. Each campaign will display its own leads and sequence status.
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
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {campaigns.map((camp) => {
            const leadCount = camp.leadIds ? camp.leadIds.length : 0;
            return (
              <div
                key={camp.id}
                className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs hover:shadow-md transition-shadow flex flex-col justify-between"
              >
                <div>
                  {/* Top row: Domain & Status */}
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <h3 className="text-base font-bold text-slate-900 truncate" title={camp.domainName}>
                      {camp.domainName}
                    </h3>
                    {getStatusBadge(camp.status)}
                  </div>

                  {/* Price and Lead count */}
                  <div className="space-y-2 mb-5">
                    <div className="text-2xl font-extrabold text-slate-900">
                      ${camp.askingPrice} <span className="text-xs font-semibold text-slate-400">USD</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                      <Users className="w-3.5 h-3.5 text-slate-400" />
                      <span>{leadCount} {leadCount === 1 ? 'Lead' : 'Leads'}</span>
                    </div>
                  </div>
                </div>

                {/* Actions row: [ Open ] [ Edit ] [ Duplicate ] [ Delete ] */}
                <div className="pt-4 border-t border-slate-100 flex items-center justify-between gap-1.5">
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => onEditCampaign(camp.id)}
                      className="px-2.5 py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
                    >
                      Open
                    </button>
                    <button
                      type="button"
                      onClick={() => onEditCampaign(camp.id)}
                      className="p-1.5 hover:bg-slate-100 text-slate-600 rounded-lg text-xs font-medium transition-colors cursor-pointer"
                      title="Edit Campaign"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onDuplicateCampaign(camp.id)}
                      className="p-1.5 hover:bg-slate-100 text-slate-600 rounded-lg text-xs font-medium transition-colors cursor-pointer"
                      title="Duplicate Campaign"
                    >
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <button
                    type="button"
                    onClick={() => setDeleteTargetId(camp.id)}
                    className="p-1.5 hover:bg-red-50 text-red-500 rounded-lg text-xs font-medium transition-colors cursor-pointer"
                    title="Delete Campaign"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTargetId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4 animate-fade-in">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <div className="flex items-center gap-3 text-red-600">
              <div className="w-10 h-10 rounded-full bg-red-50 flex items-center justify-center shrink-0">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">Delete Campaign</h3>
                <p className="text-xs text-slate-500">{campaignToDelete?.domainName}</p>
              </div>
            </div>

            <p className="text-sm text-slate-600 leading-relaxed">
              Delete this campaign? Your leads will not be deleted.
            </p>

            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setDeleteTargetId(null)}
                className="px-4 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  if (deleteTargetId) {
                    onDeleteCampaign(deleteTargetId);
                    setDeleteTargetId(null);
                  }
                }}
                className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-semibold transition-all shadow-xs cursor-pointer"
              >
                Delete Campaign
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
