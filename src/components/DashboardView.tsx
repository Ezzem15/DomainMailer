import React from 'react';
import { Mail, Plus, Users, ArrowRight } from 'lucide-react';
import { Campaign } from '../types';

interface DashboardViewProps {
  campaigns: Campaign[];
  onCreateCampaign: () => void;
  onOpenCampaign: (campaignId: string) => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  campaigns,
  onCreateCampaign,
  onOpenCampaign,
}) => {
  return (
    <div className="p-8 max-w-6xl mx-auto space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 tracking-tight">Dashboard</h2>
          <p className="text-sm text-slate-500 mt-1">Overview of your active domain sales campaigns</p>
        </div>
        <button
          id="btn-dashboard-new-campaign"
          onClick={onCreateCampaign}
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-all shadow-xs cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Campaign</span>
        </button>
      </div>

      {/* If 0 campaigns, show clean empty state */}
      {campaigns.length === 0 ? (
        <div className="py-12 flex items-center justify-center">
          <div className="max-w-md w-full text-center">
            <div className="w-20 h-20 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-6 shadow-2xs">
              <Mail className="w-10 h-10 text-blue-600" />
            </div>

            <h3 className="text-2xl font-bold text-slate-900 mb-2 tracking-tight">
              No campaigns yet
            </h3>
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
                  Phase 2 Ready
                </span>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Campaign workflow and lead linking are fully active.
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-800">Recent Campaigns</h3>
            <span className="text-xs font-semibold text-slate-500">
              {campaigns.length} {campaigns.length === 1 ? 'Campaign' : 'Campaigns'} Total
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {campaigns.slice(0, 6).map((camp) => {
              const leadCount = camp.leadIds ? camp.leadIds.length : 0;
              return (
                <div
                  key={camp.id}
                  className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs hover:shadow-md transition-shadow flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <h4 className="text-base font-bold text-slate-900 truncate" title={camp.domainName}>
                        {camp.domainName}
                      </h4>
                      <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-slate-100 text-slate-600 uppercase">
                        {camp.status}
                      </span>
                    </div>

                    <div className="text-2xl font-extrabold text-slate-900 mb-2">
                      ${camp.askingPrice} <span className="text-xs font-semibold text-slate-400">USD</span>
                    </div>

                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600 mb-4">
                      <Users className="w-3.5 h-3.5 text-slate-400" />
                      <span>{leadCount} {leadCount === 1 ? 'Lead' : 'Leads'}</span>
                    </div>
                  </div>

                  <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
                    <button
                      type="button"
                      onClick={() => onOpenCampaign(camp.id)}
                      className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:text-blue-700 cursor-pointer"
                    >
                      <span>Open Campaign</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                    <span className="text-[11px] text-slate-400 font-medium">
                      Step {camp.currentStep || 1} of 4
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
