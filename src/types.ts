export type LeadStatus =
  | 'New'
  | 'Contacted'
  | 'Replied'
  | 'Interested'
  | 'Not Interested'
  | 'Bounced'
  | 'Unsubscribed';

export interface Lead {
  id: string;
  firstName: string;
  lastName: string;
  email: string;
  company: string;
  status: LeadStatus;
  notes?: string;
  createdAt: string;
}

export type CampaignStatus =
  | 'Draft'
  | 'Ready'
  | 'Running'
  | 'Paused'
  | 'Completed'
  | 'Stopped';

export interface Campaign {
  id: string;
  domainName: string;
  askingPrice: number;
  status: CampaignStatus;
  currentStep: number;
  leadIds: string[];
  createdAt: string;
  updatedAt: string;
}

export interface AISettings {
  baseUrl: string;
  apiKey: string;
  model: string;
}

export interface PromptSettings {
  domainSalesPrompt: string;
  followupPrompt: string;
}

export interface GeneralSettings {
  defaultFollowups: number;
  followupTimings: {
    followup1: number;
    followup2: number;
    followup3: number;
    followup4: number;
  };
}

export type NavPage = 'dashboard' | 'new-campaign' | 'campaigns' | 'leads' | 'settings';

