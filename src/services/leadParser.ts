import { Lead, LeadStatus } from '../types';

export const normalizeEmail = (email: string): string => {
  return email.trim().toLowerCase();
};

export const isValidEmail = (email: string): boolean => {
  const re = /^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$/;
  return re.test(normalizeEmail(email));
};

export interface ParseResult {
  leads: Array<Omit<Lead, 'id' | 'createdAt'>>;
  totalRows: number;
  successCount: number;
  errorCount: number;
  errors: string[];
}

const splitName = (fullName: string): { firstName: string; lastName: string } => {
  const parts = fullName.trim().split(/\s+/);
  if (parts.length === 0) return { firstName: '', lastName: '' };
  if (parts.length === 1) return { firstName: parts[0], lastName: '' };
  return { firstName: parts[0], lastName: parts.slice(1).join(' ') };
};

export const parsePastedLeads = (text: string): ParseResult => {
  const lines = text
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  const leads: Array<Omit<Lead, 'id' | 'createdAt'>> = [];
  const errors: string[] = [];

  lines.forEach((line, idx) => {
    const delimiter = line.includes('\t') ? '\t' : line.includes(';') && !line.includes(',') ? ';' : ',';
    const tokens = line.split(delimiter).map((t) => t.trim());

    if (tokens.length === 1) {
      const single = tokens[0];
      if (isValidEmail(single)) {
        leads.push({
          firstName: '',
          lastName: '',
          email: normalizeEmail(single),
          company: '',
          status: 'New' as LeadStatus,
        });
      } else {
        errors.push(`Row ${idx + 1}: Invalid email '${single}'`);
      }
      return;
    }

    const emailIdx = tokens.findIndex((t) => isValidEmail(t));
    if (emailIdx === -1) {
      errors.push(`Row ${idx + 1}: No valid email found in '${line}'`);
      return;
    }

    const email = normalizeEmail(tokens[emailIdx]);
    const others = tokens.filter((_, i) => i !== emailIdx);

    let firstName = '';
    let lastName = '';
    let company = '';

    if (others.length === 1) {
      const nameParts = splitName(others[0]);
      firstName = nameParts.firstName;
      lastName = nameParts.lastName;
    } else if (others.length === 2) {
      const nameParts = splitName(others[0]);
      firstName = nameParts.firstName;
      lastName = nameParts.lastName;
      company = others[1];
    } else if (others.length >= 3) {
      firstName = others[0];
      lastName = others[1];
      company = others.slice(2).join(', ');
    }

    leads.push({
      firstName,
      lastName,
      email,
      company,
      status: 'New' as LeadStatus,
    });
  });

  return {
    leads,
    totalRows: lines.length,
    successCount: leads.length,
    errorCount: errors.length,
    errors,
  };
};

export const HEADER_SYNONYMS: Record<string, string[]> = {
  firstName: ['first_name', 'firstname', 'first name', 'fname', 'given name', 'first'],
  lastName: ['last_name', 'lastname', 'last name', 'lname', 'surname', 'last'],
  fullName: ['name', 'full name', 'fullname', 'contact name', 'contact'],
  email: ['email', 'email address', 'e-mail', 'mail', 'email_address'],
  company: ['company', 'company name', 'organization', 'organisation', 'business', 'corp'],
};

export const detectCsvHeaders = (headers: string[]): Record<string, string> => {
  const mapping: Record<string, string> = {};
  const normalizedToOriginal: Record<string, string> = {};
  headers.forEach((h) => {
    if (h) normalizedToOriginal[h.trim().toLowerCase()] = h;
  });

  Object.entries(HEADER_SYNONYMS).forEach(([field, synonyms]) => {
    for (const syn of synonyms) {
      if (normalizedToOriginal[syn]) {
        mapping[field] = normalizedToOriginal[syn];
        break;
      }
    }
  });

  return mapping;
};

export const parseCsvText = (
  csvContent: string,
  columnMapping?: Record<string, string>
): ParseResult => {
  const lines = csvContent
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  if (lines.length < 2) {
    return {
      leads: [],
      totalRows: 0,
      successCount: 0,
      errorCount: 1,
      errors: ['CSV file must contain a header row and at least one data row.'],
    };
  }

  // Simple CSV row parser handling quotes
  const parseCsvLine = (line: string): string[] => {
    const result: string[] = [];
    let current = '';
    let inQuotes = false;
    for (let i = 0; i < line.length; i++) {
      const char = line[i];
      if (char === '"') {
        inQuotes = !inQuotes;
      } else if (char === ',' && !inQuotes) {
        result.push(current.trim().replace(/^"|"$/g, ''));
        current = '';
      } else {
        current += char;
      }
    }
    result.push(current.trim().replace(/^"|"$/g, ''));
    return result;
  };

  const rawHeaders = parseCsvLine(lines[0]);
  const mapping = columnMapping || detectCsvHeaders(rawHeaders);

  const emailHeader = mapping['email'];
  if (!emailHeader) {
    return {
      leads: [],
      totalRows: lines.length - 1,
      successCount: 0,
      errorCount: 1,
      errors: ['No email column detected. Please select the email column.'],
    };
  }

  const emailIdx = rawHeaders.indexOf(emailHeader);
  const firstNameIdx = mapping['firstName'] ? rawHeaders.indexOf(mapping['firstName']) : -1;
  const lastNameIdx = mapping['lastName'] ? rawHeaders.indexOf(mapping['lastName']) : -1;
  const fullNameIdx = mapping['fullName'] ? rawHeaders.indexOf(mapping['fullName']) : -1;
  const companyIdx = mapping['company'] ? rawHeaders.indexOf(mapping['company']) : -1;

  const leads: Array<Omit<Lead, 'id' | 'createdAt'>> = [];
  const errors: string[] = [];

  for (let i = 1; i < lines.length; i++) {
    const row = parseCsvLine(lines[i]);
    const rawEmail = row[emailIdx] || '';

    if (!isValidEmail(rawEmail)) {
      errors.push(`Row ${i}: Invalid or empty email '${rawEmail}'`);
      continue;
    }

    const email = normalizeEmail(rawEmail);
    let firstName = firstNameIdx >= 0 ? row[firstNameIdx] || '' : '';
    let lastName = lastNameIdx >= 0 ? row[lastNameIdx] || '' : '';
    const company = companyIdx >= 0 ? row[companyIdx] || '' : '';

    if (!firstName && fullNameIdx >= 0 && row[fullNameIdx]) {
      const nameParts = splitName(row[fullNameIdx]);
      firstName = nameParts.firstName;
      lastName = nameParts.lastName;
    }

    leads.push({
      firstName: firstName.trim(),
      lastName: lastName.trim(),
      email,
      company: company.trim(),
      status: 'New',
    });
  }

  return {
    leads,
    totalRows: lines.length - 1,
    successCount: leads.length,
    errorCount: errors.length,
    errors,
  };
};

export const normalizeDomain = (domain: string): string => {
  if (!domain) return '';
  let d = domain.trim().toLowerCase();
  d = d.replace(/^https?:\/\//, '');
  d = d.replace(/^www\./, '');
  d = d.split('/')[0].split('?')[0].split('#')[0];
  return d.trim();
};

export const validatePrice = (price: string | number): { isValid: boolean; value: number | null; error?: string } => {
  if (price === undefined || price === null || price === '') {
    return { isValid: false, value: null, error: 'Price is required' };
  }
  let clean = String(price).trim();
  clean = clean.replace(/^\$/, '').replace(/,/g, '').trim();

  const num = Number(clean);
  if (isNaN(num)) {
    return { isValid: false, value: null, error: 'Price must be a valid number' };
  }
  if (num <= 0) {
    return { isValid: false, value: null, error: 'Price must be greater than $0' };
  }
  return { isValid: true, value: Math.round(num) };
};

