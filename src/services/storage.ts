import { Lead, Campaign, AISettings, PromptSettings, GeneralSettings } from '../types';

const LEADS_KEY = 'domainmailer_leads';
const CAMPAIGNS_KEY = 'domainmailer_campaigns';
const AI_SETTINGS_KEY = 'domainmailer_ai_settings';
const PROMPTS_KEY = 'domainmailer_prompts';
const GENERAL_SETTINGS_KEY = 'domainmailer_general_settings';

export const DEFAULT_DOMAIN_SALES_PROMPT = `You are an expert domain name broker writing personalized, high-converting cold outreach emails to prospective buyers.

FACTUALITY & ACCURACY RULES:
- NEVER invent, extrapolate, or estimate:
  * CPC (Cost-Per-Click)
  * Search volume / search counts
  * Monthly or daily traffic
  * SEO rankings or keyword positions
  * Backlinks / authority metrics
  * Comparable domain sales / past sales
  * Automated appraisal values
  * Previous offers or other pending buyers
  * Company financial statistics
  * Redirect traffic examples
  * Projected marketing or ad spend savings
  * Future ranking improvements
- If any metrics or facts are not explicitly provided by the user, completely omit them.
- Keep the pitch direct, professional, concise (under 120 words for initial email).
- Clearly mention the domain name: {{domain}} and the asking price: \${{price}} USD.

Generate the sequence:
1. Initial Outreach (value proposition based purely on brand clarity, brevity, and direct ownership).
2. Follow-up 1 (Brief nudge asking if domain acquisition fits current roadmap).
3. Follow-up 2 (Focus on brand security, clean URL for campaigns/rebranding).
4. Follow-up 3 (Quick status check before reaching out to alternative buyers).
5. Follow-up 4 (Polite breakup message / final opportunity).`;

export const DEFAULT_FOLLOWUP_PROMPT = `You are crafting a short, non-intrusive follow-up message regarding the domain name {{domain}} for \${{price}} USD.

FACTUALITY RULES:
- Do NOT fabricate urgency, fake deadlines, fake metrics, or fake competing bids.
- Keep it under 60 words.
- Polite, professional, and clear.`;

export const storage = {
  getLeads(): Lead[] {
    try {
      const data = localStorage.getItem(LEADS_KEY);
      if (!data) return [];
      return JSON.parse(data);
    } catch {
      return [];
    }
  },

  saveLeads(leads: Lead[]) {
    localStorage.setItem(LEADS_KEY, JSON.stringify(leads));
  },

  getAISettings(): AISettings {
    try {
      const data = localStorage.getItem(AI_SETTINGS_KEY);
      if (data) return JSON.parse(data);
    } catch {}
    return {
      baseUrl: 'https://api.openai.com/v1',
      apiKey: '',
      model: 'gpt-4o-mini',
    };
  },

  saveAISettings(settings: AISettings) {
    localStorage.setItem(AI_SETTINGS_KEY, JSON.stringify(settings));
  },

  getPrompts(): PromptSettings {
    try {
      const data = localStorage.getItem(PROMPTS_KEY);
      if (data) return JSON.parse(data);
    } catch {}
    return {
      domainSalesPrompt: DEFAULT_DOMAIN_SALES_PROMPT,
      followupPrompt: DEFAULT_FOLLOWUP_PROMPT,
    };
  },

  savePrompts(prompts: PromptSettings) {
    localStorage.setItem(PROMPTS_KEY, JSON.stringify(prompts));
  },

  getGeneralSettings(): GeneralSettings {
    try {
      const data = localStorage.getItem(GENERAL_SETTINGS_KEY);
      if (data) return JSON.parse(data);
    } catch {}
    return {
      defaultFollowups: 4,
      followupTimings: {
        followup1: 3,
        followup2: 4,
        followup3: 5,
        followup4: 7,
      },
    };
  },

  saveGeneralSettings(settings: GeneralSettings) {
    localStorage.setItem(GENERAL_SETTINGS_KEY, JSON.stringify(settings));
  },

  getCampaigns(): Campaign[] {
    try {
      const data = localStorage.getItem(CAMPAIGNS_KEY);
      if (!data) return [];
      return JSON.parse(data);
    } catch {
      return [];
    }
  },

  saveCampaigns(campaigns: Campaign[]) {
    localStorage.setItem(CAMPAIGNS_KEY, JSON.stringify(campaigns));
  },

  getCampaignById(id: string): Campaign | undefined {
    return this.getCampaigns().find((c) => c.id === id);
  },

  createCampaign(campaign: Omit<Campaign, 'id' | 'createdAt' | 'updatedAt'>): Campaign {
    const campaigns = this.getCampaigns();
    const newCamp: Campaign = {
      ...campaign,
      id: 'camp_' + Date.now() + '_' + Math.random().toString(36).substr(2, 5),
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    campaigns.unshift(newCamp);
    this.saveCampaigns(campaigns);
    return newCamp;
  },

  updateCampaign(id: string, updates: Partial<Campaign>): Campaign | undefined {
    const campaigns = this.getCampaigns();
    const index = campaigns.findIndex((c) => c.id === id);
    if (index === -1) return undefined;

    campaigns[index] = {
      ...campaigns[index],
      ...updates,
      updatedAt: new Date().toISOString(),
    };
    this.saveCampaigns(campaigns);
    return campaigns[index];
  },

  deleteCampaign(id: string): boolean {
    const campaigns = this.getCampaigns();
    const filtered = campaigns.filter((c) => c.id !== id);
    if (filtered.length !== campaigns.length) {
      this.saveCampaigns(filtered);
      return true;
    }
    return false;
  },

  duplicateCampaign(id: string): Campaign | undefined {
    const source = this.getCampaignById(id);
    if (!source) return undefined;

    const newCamp: Campaign = {
      ...source,
      id: 'camp_' + Date.now() + '_' + Math.random().toString(36).substr(2, 5),
      status: 'Draft',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    const campaigns = this.getCampaigns();
    campaigns.unshift(newCamp);
    this.saveCampaigns(campaigns);
    return newCamp;
  },
};
