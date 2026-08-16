import React from 'react';
import { LayoutDashboard, Plus, FolderKanban, Users, Settings } from 'lucide-react';
import { NavPage } from '../types';

interface SidebarProps {
  currentPage: NavPage;
  onNavigate: (page: NavPage) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ currentPage, onNavigate }) => {
  const mainNavItems: { id: NavPage; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'new-campaign', label: 'New Campaign', icon: Plus },
    { id: 'campaigns', label: 'Campaigns', icon: FolderKanban },
    { id: 'leads', label: 'Leads', icon: Users },
  ];

  return (
    <aside className="w-64 bg-white border-r border-slate-200 flex flex-col shrink-0 select-none">
      {/* Brand Header */}
      <div className="p-6 mb-2">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center text-white font-bold shadow-xs">
            D
          </div>
          <span className="text-xl font-bold tracking-tight text-slate-800 uppercase">
            DomainMailer
          </span>
        </div>
      </div>

      {/* Main Navigation List */}
      <nav className="flex-1 px-3 space-y-1">
        {mainNavItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentPage === item.id;
          return (
            <button
              key={item.id}
              id={`nav-btn-${item.id}`}
              onClick={() => onNavigate(item.id)}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl font-medium transition-colors text-left cursor-pointer text-sm ${
                isActive
                  ? 'bg-blue-50 text-blue-700 font-semibold shadow-2xs'
                  : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              <Icon className={`w-5 h-5 shrink-0 ${isActive ? 'text-blue-700' : 'text-slate-500'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Settings Bottom Area */}
      <div className="p-4 border-t border-slate-200">
        <button
          id="nav-btn-settings"
          onClick={() => onNavigate('settings')}
          className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl font-medium transition-colors text-left cursor-pointer text-sm ${
            currentPage === 'settings'
              ? 'bg-blue-50 text-blue-700 font-semibold shadow-2xs'
              : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <Settings
            className={`w-5 h-5 shrink-0 ${
              currentPage === 'settings' ? 'text-blue-700' : 'text-slate-500'
            }`}
          />
          <span>Settings</span>
        </button>
      </div>
    </aside>
  );
};

