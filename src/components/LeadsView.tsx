import React, { useState } from 'react';
import { Search, Plus, ClipboardList, FileSpreadsheet, Edit2, Trash2, Users } from 'lucide-react';
import { Lead, LeadStatus } from '../types';
import { AddLeadModal } from './AddLeadModal';
import { PasteLeadsModal } from './PasteLeadsModal';
import { CsvImportModal } from './CsvImportModal';

interface LeadsViewProps {
  leads: Lead[];
  onAddLead: (lead: Omit<Lead, 'id' | 'createdAt'>) => void;
  onUpdateLead: (id: string, lead: Omit<Lead, 'id' | 'createdAt'>) => void;
  onDeleteLead: (id: string) => void;
  onBatchAddLeads: (newLeads: Array<Omit<Lead, 'id' | 'createdAt'>>) => void;
}

export const LeadsView: React.FC<LeadsViewProps> = ({
  leads,
  onAddLead,
  onUpdateLead,
  onDeleteLead,
  onBatchAddLeads,
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isPasteModalOpen, setIsPasteModalOpen] = useState(false);
  const [isCsvModalOpen, setIsCsvModalOpen] = useState(false);
  const [leadToEdit, setLeadToEdit] = useState<Lead | null>(null);

  const filteredLeads = leads.filter((l) => {
    const term = searchTerm.toLowerCase();
    const fullName = `${l.firstName} ${l.lastName}`.toLowerCase();
    return (
      fullName.includes(term) ||
      l.email.toLowerCase().includes(term) ||
      l.company.toLowerCase().includes(term) ||
      l.status.toLowerCase().includes(term)
    );
  });

  const getStatusBadge = (status: LeadStatus) => {
    switch (status) {
      case 'New':
        return 'bg-blue-50 text-blue-700 border-blue-200';
      case 'Contacted':
        return 'bg-amber-50 text-amber-700 border-amber-200';
      case 'Replied':
        return 'bg-purple-50 text-purple-700 border-purple-200';
      case 'Interested':
        return 'bg-emerald-50 text-emerald-700 border-emerald-200';
      case 'Not Interested':
        return 'bg-slate-100 text-slate-600 border-slate-200';
      case 'Bounced':
        return 'bg-rose-50 text-rose-700 border-rose-200';
      case 'Unsubscribed':
        return 'bg-slate-100 text-slate-500 border-slate-200';
      default:
        return 'bg-slate-50 text-slate-700 border-slate-200';
    }
  };

  const existingEmails = leads.map((l) => l.email);

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6">
      {/* Header & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 tracking-tight">Leads</h2>
          <p className="text-sm text-slate-500 mt-1">
            Manage your domain buyer prospect list ({leads.length} total)
          </p>
        </div>

        <div className="flex items-center flex-wrap gap-2.5">
          <button
            id="btn-paste-leads"
            onClick={() => setIsPasteModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-sm font-semibold transition-colors shadow-2xs cursor-pointer"
          >
            <ClipboardList className="w-4 h-4 text-slate-500" />
            <span>Paste Leads</span>
          </button>

          <button
            id="btn-import-csv"
            onClick={() => setIsCsvModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg text-sm font-semibold transition-colors shadow-2xs cursor-pointer"
          >
            <FileSpreadsheet className="w-4 h-4 text-slate-500" />
            <span>Import CSV</span>
          </button>

          <button
            id="btn-add-one-lead"
            onClick={() => {
              setLeadToEdit(null);
              setIsAddModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Add Lead</span>
          </button>
        </div>
      </div>

      {/* Search Filter */}
      <div className="relative">
        <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          id="input-leads-search"
          type="text"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="Search leads by name, email, company, or status..."
          className="w-full pl-10 pr-4 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent shadow-2xs"
        />
      </div>

      {/* Leads Table Container */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
        {filteredLeads.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase text-slate-500 tracking-wider">
                <tr>
                  <th className="py-3 px-4">Name</th>
                  <th className="py-3 px-4">Email</th>
                  <th className="py-3 px-4">Company</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredLeads.map((lead) => {
                  const fullName = `${lead.firstName} ${lead.lastName}`.trim();
                  return (
                    <tr key={lead.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3.5 px-4 font-medium text-slate-900">
                        {fullName || <span className="text-slate-300">—</span>}
                      </td>
                      <td className="py-3.5 px-4 text-slate-700 font-mono text-xs">
                        {lead.email}
                      </td>
                      <td className="py-3.5 px-4 text-slate-600">
                        {lead.company || <span className="text-slate-300">—</span>}
                      </td>
                      <td className="py-3.5 px-4">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-semibold border ${getStatusBadge(
                            lead.status
                          )}`}
                        >
                          {lead.status}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            id={`btn-edit-lead-${lead.id}`}
                            onClick={() => {
                              setLeadToEdit(lead);
                              setIsAddModalOpen(true);
                            }}
                            title="Edit Lead"
                            className="p-1.5 text-slate-400 hover:text-blue-600 rounded-md hover:bg-blue-50 transition-colors cursor-pointer"
                          >
                            <Edit2 className="w-4 h-4" />
                          </button>
                          <button
                            id={`btn-delete-lead-${lead.id}`}
                            onClick={() => onDeleteLead(lead.id)}
                            title="Delete Lead"
                            className="p-1.5 text-slate-400 hover:text-rose-600 rounded-md hover:bg-rose-50 transition-colors cursor-pointer"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          /* Empty Table State */
          <div className="py-16 px-4 text-center">
            <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
              <Users className="w-6 h-6" />
            </div>
            <h3 className="text-sm font-bold text-slate-800 mb-1">
              {searchTerm ? 'No matching leads found' : 'No leads added yet'}
            </h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto mb-5">
              {searchTerm
                ? 'Try adjusting your search criteria.'
                : 'Add individual leads, paste a list, or import from a CSV file.'}
            </p>
            {!searchTerm && (
              <div className="flex items-center justify-center gap-3">
                <button
                  onClick={() => setIsPasteModalOpen(true)}
                  className="px-3.5 py-1.5 text-xs font-semibold bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg cursor-pointer"
                >
                  Paste Leads
                </button>
                <button
                  onClick={() => setIsAddModalOpen(true)}
                  className="px-3.5 py-1.5 text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white rounded-lg cursor-pointer"
                >
                  + Add Lead
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Modals */}
      <AddLeadModal
        isOpen={isAddModalOpen}
        leadToEdit={leadToEdit}
        existingEmails={existingEmails}
        onClose={() => {
          setIsAddModalOpen(false);
          setLeadToEdit(null);
        }}
        onSave={(data, id) => {
          if (id) {
            onUpdateLead(id, data);
          } else {
            onAddLead(data);
          }
        }}
      />

      <PasteLeadsModal
        isOpen={isPasteModalOpen}
        existingEmails={existingEmails}
        onClose={() => setIsPasteModalOpen(false)}
        onImport={(newLeads) => onBatchAddLeads(newLeads)}
      />

      <CsvImportModal
        isOpen={isCsvModalOpen}
        existingEmails={existingEmails}
        onClose={() => setIsCsvModalOpen(false)}
        onImport={(newLeads) => onBatchAddLeads(newLeads)}
      />
    </div>
  );
};
