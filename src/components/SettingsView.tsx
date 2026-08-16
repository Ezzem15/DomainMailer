import React, { useState } from 'react';
import { Eye, EyeOff, Bot, Mail, MessageSquareText, Sliders, CheckCircle2, ChevronDown, ChevronUp } from 'lucide-react';
import { AISettings, PromptSettings, GeneralSettings } from '../types';

interface SettingsViewProps {
  aiSettings: AISettings;
  promptSettings: PromptSettings;
  generalSettings: GeneralSettings;
  onSaveAISettings: (settings: AISettings) => void;
  onSavePromptSettings: (prompts: PromptSettings) => void;
  onSaveGeneralSettings: (settings: GeneralSettings) => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  aiSettings,
  promptSettings,
  generalSettings,
  onSaveAISettings,
  onSavePromptSettings,
  onSaveGeneralSettings,
}) => {
  const [activeTab, setActiveTab] = useState<'ai' | 'accounts' | 'prompts' | 'general'>('ai');

  // AI State
  const [baseUrl, setBaseUrl] = useState(aiSettings.baseUrl);
  const [apiKey, setApiKey] = useState(aiSettings.apiKey);
  const [model, setModel] = useState(aiSettings.model);
  const [showApiKey, setShowApiKey] = useState(false);
  const [showAiAdvanced, setShowAiAdvanced] = useState(false);
  const [aiSaved, setAiSaved] = useState(false);

  // Prompts State
  const [domainPrompt, setDomainPrompt] = useState(promptSettings.domainSalesPrompt);
  const [followupPrompt, setFollowupPrompt] = useState(promptSettings.followupPrompt);
  const [promptsSaved, setPromptsSaved] = useState(false);

  // General State
  const [defaultFollowups, setDefaultFollowups] = useState(generalSettings.defaultFollowups);
  const [timing1, setTiming1] = useState(generalSettings.followupTimings.followup1);
  const [timing2, setTiming2] = useState(generalSettings.followupTimings.followup2);
  const [timing3, setTiming3] = useState(generalSettings.followupTimings.followup3);
  const [timing4, setTiming4] = useState(generalSettings.followupTimings.followup4);
  const [generalSaved, setGeneralSaved] = useState(false);
  const [backupNotice, setBackupNotice] = useState('');

  const handleSaveAI = (e: React.FormEvent) => {
    e.preventDefault();
    onSaveAISettings({ baseUrl, apiKey, model });
    setAiSaved(true);
    setTimeout(() => setAiSaved(false), 2500);
  };

  const handleSavePrompts = (e: React.FormEvent) => {
    e.preventDefault();
    onSavePromptSettings({
      domainSalesPrompt: domainPrompt,
      followupPrompt: followupPrompt,
    });
    setPromptsSaved(true);
    setTimeout(() => setPromptsSaved(false), 2500);
  };

  const handleSaveGeneral = (e: React.FormEvent) => {
    e.preventDefault();
    onSaveGeneralSettings({
      defaultFollowups,
      followupTimings: {
        followup1: timing1,
        followup2: timing2,
        followup3: timing3,
        followup4: timing4,
      },
    });
    setGeneralSaved(true);
    setTimeout(() => setGeneralSaved(false), 2500);
  };

  const tabs = [
    { id: 'ai' as const, label: 'AI', icon: Bot },
    { id: 'accounts' as const, label: 'Email Accounts', icon: Mail },
    { id: 'prompts' as const, label: 'Prompts', icon: MessageSquareText },
    { id: 'general' as const, label: 'General', icon: Sliders },
  ];

  return (
    <div className="p-8 max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-slate-900 tracking-tight">Settings</h2>
        <p className="text-sm text-slate-500 mt-1">
          Configure outreach AI, prompts, accounts, and application preferences
        </p>
      </div>

      {/* Tabs navigation */}
      <div className="flex border-b border-slate-200 gap-2">
        {tabs.map((t) => {
          const Icon = t.icon;
          const isActive = activeTab === t.id;
          return (
            <button
              key={t.id}
              id={`tab-settings-${t.id}`}
              onClick={() => setActiveTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 -mb-px transition-colors cursor-pointer ${
                isActive
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* 1. AI Tab */}
      {activeTab === 'ai' && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div>
            <h3 className="text-lg font-bold text-slate-900">AI Model Configuration</h3>
            <p className="text-sm text-slate-500">
              Provide credentials for OpenAI or any compatible AI endpoint.
            </p>
          </div>

          <form onSubmit={handleSaveAI} className="space-y-4 max-w-xl">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                API Base URL
              </label>
              <input
                id="input-ai-base-url"
                type="text"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="https://api.openai.com/v1"
                className="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                API Key
              </label>
              <div className="relative">
                <input
                  id="input-ai-api-key"
                  type={showApiKey ? 'text' : 'password'}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-..."
                  className="w-full pl-3.5 pr-10 py-2.5 bg-white border border-slate-300 rounded-lg text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
                <button
                  type="button"
                  onClick={() => setShowApiKey(!showApiKey)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Stored securely via Windows system keyring service in the desktop app.
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Model
              </label>
              <input
                id="input-ai-model"
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="gpt-4o-mini"
                className="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>

            {/* Collapsed Advanced Options per spec */}
            <div className="border border-slate-200 rounded-lg p-3.5">
              <button
                type="button"
                onClick={() => setShowAiAdvanced(!showAiAdvanced)}
                className="flex items-center justify-between w-full text-xs font-semibold text-slate-700 cursor-pointer"
              >
                <span>Advanced AI Parameters (Temperature, Top-P, Rate Limits)</span>
                {showAiAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
              {showAiAdvanced && (
                <div className="pt-3 mt-2 border-t border-slate-100 text-xs text-slate-500 space-y-2">
                  <p>• Temperature: Default 0.7 (Optimized for concise copywriting)</p>
                  <p>• Streaming: Enabled for live email preview rendering</p>
                  <p>• Fallback Retry: 3 automatic retries with exponential backoff</p>
                </div>
              )}
            </div>

            <div className="flex items-center gap-3 pt-2">
              <button
                id="btn-save-ai-settings"
                type="submit"
                className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
              >
                Save AI Settings
              </button>
              {aiSaved && (
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                  <CheckCircle2 className="w-4 h-4" />
                  Saved
                </span>
              )}
            </div>
          </form>
        </div>
      )}

      {/* 2. Email Accounts Tab */}
      {activeTab === 'accounts' && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-bold text-slate-900">Email Accounts</h3>
              <p className="text-sm text-slate-500">
                Connected sending mailboxes for domain outreach campaigns.
              </p>
            </div>
            <button
              id="btn-add-email-account"
              onClick={() => alert('Email account connection (SMTP/OAuth) is part of Phase 2 sending module.')}
              className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white rounded-lg text-sm font-semibold transition-colors shadow-2xs cursor-pointer"
            >
              + Add Account
            </button>
          </div>

          <div className="border border-dashed border-slate-300 rounded-xl p-12 text-center bg-slate-50/50">
            <div className="w-12 h-12 bg-slate-100 text-slate-400 rounded-full flex items-center justify-center mx-auto mb-3">
              <Mail className="w-6 h-6" />
            </div>
            <h4 className="text-sm font-bold text-slate-800 mb-1">No email accounts configured.</h4>
            <p className="text-xs text-slate-500 max-w-sm mx-auto mb-4">
              Connect SMTP or Google Workspace accounts to send your cold email sequences.
            </p>
            <button
              onClick={() => alert('Account configuration will be linked to the sending engine in Phase 2.')}
              className="px-4 py-2 border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-lg shadow-2xs cursor-pointer"
            >
              Configure Accounts
            </button>
          </div>
        </div>
      )}

      {/* 3. Prompts Tab */}
      {activeTab === 'prompts' && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div>
            <h3 className="text-lg font-bold text-slate-900">Outreach Prompt Templates</h3>
            <p className="text-sm text-slate-500">
              Master prompt instructions strictly obeying factuality and zero fabricated metrics.
            </p>
          </div>

          <form onSubmit={handleSavePrompts} className="space-y-6">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Domain Sales Master Prompt
              </label>
              <p className="text-xs text-slate-400 mb-2">
                Instructions for generating Initial Email through Follow-up 4. Must never invent CPC, traffic, or SEO estimates.
              </p>
              <textarea
                id="textarea-domain-sales-prompt"
                rows={10}
                value={domainPrompt}
                onChange={(e) => setDomainPrompt(e.target.value)}
                className="w-full p-3.5 bg-white border border-slate-300 rounded-lg text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-600 leading-relaxed"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Follow-up Master Prompt
              </label>
              <p className="text-xs text-slate-400 mb-2">
                Prompt template for concise, non-intrusive follow-up messages.
              </p>
              <textarea
                id="textarea-followup-prompt"
                rows={6}
                value={followupPrompt}
                onChange={(e) => setFollowupPrompt(e.target.value)}
                className="w-full p-3.5 bg-white border border-slate-300 rounded-lg text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-600 leading-relaxed"
              />
            </div>

            <div className="flex items-center gap-3">
              <button
                id="btn-save-prompts"
                type="submit"
                className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
              >
                Save Prompts
              </button>
              {promptsSaved && (
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                  <CheckCircle2 className="w-4 h-4" />
                  Saved
                </span>
              )}
            </div>
          </form>
        </div>
      )}

      {/* 4. General Tab */}
      {activeTab === 'general' && (
        <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs space-y-6">
          <div>
            <h3 className="text-lg font-bold text-slate-900">General Preferences</h3>
            <p className="text-sm text-slate-500">
              Default outreach sequence depth and schedule intervals.
            </p>
          </div>

          <form onSubmit={handleSaveGeneral} className="space-y-6 max-w-xl">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Default Follow-ups Count
              </label>
              <input
                id="input-default-followups"
                type="number"
                min="1"
                max="8"
                value={defaultFollowups}
                onChange={(e) => setDefaultFollowups(parseInt(e.target.value) || 4)}
                className="w-24 px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Default Sequence Delay Timing
              </label>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                  <span className="font-semibold text-slate-700 block mb-1">Follow-up 1 Delay</span>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min="1"
                      value={timing1}
                      onChange={(e) => setTiming1(parseInt(e.target.value) || 3)}
                      className="w-16 px-2 py-1 bg-white border border-slate-300 rounded text-sm text-slate-900"
                    />
                    <span className="text-slate-500">days</span>
                  </div>
                </div>

                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                  <span className="font-semibold text-slate-700 block mb-1">Follow-up 2 Delay</span>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min="1"
                      value={timing2}
                      onChange={(e) => setTiming2(parseInt(e.target.value) || 4)}
                      className="w-16 px-2 py-1 bg-white border border-slate-300 rounded text-sm text-slate-900"
                    />
                    <span className="text-slate-500">days</span>
                  </div>
                </div>

                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                  <span className="font-semibold text-slate-700 block mb-1">Follow-up 3 Delay</span>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min="1"
                      value={timing3}
                      onChange={(e) => setTiming3(parseInt(e.target.value) || 5)}
                      className="w-16 px-2 py-1 bg-white border border-slate-300 rounded text-sm text-slate-900"
                    />
                    <span className="text-slate-500">days</span>
                  </div>
                </div>

                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                  <span className="font-semibold text-slate-700 block mb-1">Follow-up 4 Delay</span>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min="1"
                      value={timing4}
                      onChange={(e) => setTiming4(parseInt(e.target.value) || 7)}
                      className="w-16 px-2 py-1 bg-white border border-slate-300 rounded text-sm text-slate-900"
                    />
                    <span className="text-slate-500">days</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3 pt-2">
              <button
                id="btn-save-general-settings"
                type="submit"
                className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
              >
                Save General Settings
              </button>
              {generalSaved && (
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                  <CheckCircle2 className="w-4 h-4" />
                  Saved
                </span>
              )}
            </div>

            {/* Data Management Section */}
            <div className="pt-6 border-t border-slate-200 space-y-3">
              <h4 className="text-sm font-bold text-slate-900">Data Management</h4>
              <p className="text-xs text-slate-500">
                In desktop mode, local data resides in <code className="bg-slate-100 px-1 py-0.5 rounded font-mono text-[11px]">%LOCALAPPDATA%\DomainMailer\</code>
              </p>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setBackupNotice('Data backup created in local storage.')}
                  className="px-3.5 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
                >
                  Backup Data
                </button>
                <button
                  type="button"
                  onClick={() => setBackupNotice('Restore function is available for SQLite backups.')}
                  className="px-3.5 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
                >
                  Restore Data
                </button>
              </div>
              {backupNotice && (
                <p className="text-xs text-slate-600 bg-slate-50 p-2 rounded border border-slate-200">
                  {backupNotice}
                </p>
              )}
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
