import { useState, useEffect } from 'react';
import { NavPage, Lead, Campaign, AISettings, PromptSettings, GeneralSettings } from './types';
import { storage } from './services/storage';
import { Sidebar } from './components/Sidebar';
import { DashboardView } from './components/DashboardView';
import { NewCampaignView } from './components/NewCampaignView';
import { CampaignsView } from './components/CampaignsView';
import { LeadsView } from './components/LeadsView';
import { SettingsView } from './components/SettingsView';

export default function App() {
  const [currentPage, setCurrentPage] = useState<NavPage>('dashboard');
  const [leads, setLeads] = useState<Lead[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [activeEditingCampaignId, setActiveEditingCampaignId] = useState<string | null>(null);

  const [aiSettings, setAiSettings] = useState<AISettings>(storage.getAISettings());
  const [promptSettings, setPromptSettings] = useState<PromptSettings>(storage.getPrompts());
  const [generalSettings, setGeneralSettings] = useState<GeneralSettings>(storage.getGeneralSettings());

  useEffect(() => {
    setLeads(storage.getLeads());
    setCampaigns(storage.getCampaigns());
  }, []);

  const handleAddLead = (newLeadData: Omit<Lead, 'id' | 'createdAt'>) => {
    const newLead: Lead = {
      ...newLeadData,
      id: `lead_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
      createdAt: new Date().toISOString(),
    };
    const updated = [newLead, ...leads];
    setLeads(updated);
    storage.saveLeads(updated);
  };

  const handleUpdateLead = (id: string, updatedData: Omit<Lead, 'id' | 'createdAt'>) => {
    const updated = leads.map((l) => (l.id === id ? { ...l, ...updatedData } : l));
    setLeads(updated);
    storage.saveLeads(updated);
  };

  const handleDeleteLead = (id: string) => {
    const updated = leads.filter((l) => l.id !== id);
    setLeads(updated);
    storage.saveLeads(updated);
  };

  const handleBatchAddLeads = (newLeadsData: Array<Omit<Lead, 'id' | 'createdAt'>>) => {
    const existingEmails = new Set(leads.map((l) => l.email.toLowerCase()));
    const toCreate = newLeadsData.filter((d) => !existingEmails.has(d.email.toLowerCase()));

    const created: Lead[] = toCreate.map((data, idx) => ({
      ...data,
      id: `lead_${Date.now()}_${idx}_${Math.random().toString(36).substring(2, 7)}`,
      createdAt: new Date().toISOString(),
    }));
    const updated = [...created, ...leads];
    setLeads(updated);
    storage.saveLeads(updated);
  };

  // Campaign Handlers
  const handleSaveCampaign = (
    campaignData: Omit<Campaign, 'id' | 'createdAt' | 'updatedAt'>,
    existingId?: string
  ): Campaign => {
    let saved: Campaign;
    if (existingId) {
      const updated = storage.updateCampaign(existingId, campaignData);
      saved = updated || storage.createCampaign(campaignData);
    } else {
      saved = storage.createCampaign(campaignData);
    }
    setCampaigns(storage.getCampaigns());
    return saved;
  };

  const handleDuplicateCampaign = (campaignId: string) => {
    storage.duplicateCampaign(campaignId);
    setCampaigns(storage.getCampaigns());
  };

  const handleDeleteCampaign = (campaignId: string) => {
    storage.deleteCampaign(campaignId);
    setCampaigns(storage.getCampaigns());
  };

  const handleStartNewCampaign = () => {
    setActiveEditingCampaignId(null);
    setCurrentPage('new-campaign');
  };

  const handleEditCampaign = (campaignId: string) => {
    setActiveEditingCampaignId(campaignId);
    setCurrentPage('new-campaign');
  };

  const handleSaveAISettings = (settings: AISettings) => {
    setAiSettings(settings);
    storage.saveAISettings(settings);
  };

  const handleSavePromptSettings = (prompts: PromptSettings) => {
    setPromptSettings(prompts);
    storage.savePrompts(prompts);
  };

  const handleSaveGeneralSettings = (settings: GeneralSettings) => {
    setGeneralSettings(settings);
    storage.saveGeneralSettings(settings);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#F8FAFC] font-sans text-slate-900">
      {/* Sidebar Navigation */}
      <Sidebar
        currentPage={currentPage}
        onNavigate={(page) => {
          if (page === 'new-campaign') {
            setActiveEditingCampaignId(null);
          }
          setCurrentPage(page);
        }}
      />

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col h-full overflow-hidden bg-[#F8FAFC]">
        {/* Top Header Bar */}
        <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-8 shrink-0 z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-lg font-semibold text-slate-800 capitalize">
              {currentPage === 'new-campaign'
                ? activeEditingCampaignId
                  ? 'Edit Campaign'
                  : 'New Campaign'
                : currentPage}
            </h1>
          </div>

          <div className="flex items-center gap-3">
            {currentPage !== 'new-campaign' && (
              <button
                id="btn-header-new-campaign"
                onClick={handleStartNewCampaign}
                className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium shadow-xs transition-all text-sm cursor-pointer"
              >
                <span>+</span>
                <span>New Campaign</span>
              </button>
            )}
          </div>
        </header>

        {/* Scrollable View Area */}
        <section className="flex-1 overflow-y-auto bg-[#F8FAFC]">
          {currentPage === 'dashboard' && (
            <DashboardView
              campaigns={campaigns}
              onCreateCampaign={handleStartNewCampaign}
              onOpenCampaign={handleEditCampaign}
            />
          )}

          {currentPage === 'new-campaign' && (
            <NewCampaignView
              initialCampaignId={activeEditingCampaignId}
              globalLeads={leads}
              onSaveCampaign={handleSaveCampaign}
              onAddGlobalLead={handleAddLead}
              onBatchAddGlobalLeads={handleBatchAddLeads}
              onComplete={() => setCurrentPage('campaigns')}
              onCancel={() => setCurrentPage('campaigns')}
              getCampaignById={(id) => storage.getCampaignById(id)}
            />
          )}

          {currentPage === 'campaigns' && (
            <CampaignsView
              campaigns={campaigns}
              onCreateCampaign={handleStartNewCampaign}
              onEditCampaign={handleEditCampaign}
              onDuplicateCampaign={handleDuplicateCampaign}
              onDeleteCampaign={handleDeleteCampaign}
            />
          )}

          {currentPage === 'leads' && (
            <LeadsView
              leads={leads}
              onAddLead={handleAddLead}
              onUpdateLead={handleUpdateLead}
              onDeleteLead={handleDeleteLead}
              onBatchAddLeads={handleBatchAddLeads}
            />
          )}

          {currentPage === 'settings' && (
            <SettingsView
              aiSettings={aiSettings}
              promptSettings={promptSettings}
              generalSettings={generalSettings}
              onSaveAISettings={handleSaveAISettings}
              onSavePromptSettings={handleSavePromptSettings}
              onSaveGeneralSettings={handleSaveGeneralSettings}
            />
          )}
        </section>

        {/* Professional Polish Bottom Footer Bar */}
        <footer className="h-10 bg-white border-t border-slate-200 flex items-center justify-between px-8 shrink-0 select-none">
          <div className="flex items-center gap-4">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
              Runtime: Python 3.14
            </span>
            <span className="text-slate-300">•</span>
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
              Database: Local SQLite
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-blue-50 text-blue-700 border border-blue-200">
              Phase 2 Active
            </span>
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
              v0.2.0
            </span>
          </div>
        </footer>
      </main>
    </div>
  );
}
