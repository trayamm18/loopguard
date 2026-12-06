const ERP_CODE_GLOSSARY: Array<{ pattern: RegExp; code: string; meaning: string }> = [
  { pattern: /\bSM37\b/i, code: 'SM37', meaning: 'Background Batch Job Monitor' },
  { pattern: /\bST22\b/i, code: 'ST22', meaning: 'ABAP Runtime Short Dump Analyzer' },
  { pattern: /\bOB52\b/i, code: 'OB52', meaning: 'Finance Open/Closed Posting Periods' },
  { pattern: /\bF5201\b/i, code: 'F5201', meaning: 'Posting Period Closed Error' },
  { pattern: /\bFS00\b/i, code: 'FS00', meaning: 'General Ledger Account Master Data' },
  { pattern: /\bF5351\b/i, code: 'F5351', meaning: 'G/L Account Blocked for Posting' },
  { pattern: /\bF110\b/i, code: 'F110', meaning: 'Automatic Vendor Payment Run' },
  { pattern: /\bWE0[25]\b/i, code: 'WE02/WE05', meaning: 'EDI / IDoc Message Monitor' },
  { pattern: /\bBD87\b/i, code: 'BD87', meaning: 'IDoc Reprocessing Tool' },
  { pattern: /\bSU53\b/i, code: 'SU53', meaning: 'User Missing Authorization Check' },
  { pattern: /\bME2[389]N?\b/i, code: 'ME23N/ME29N', meaning: 'Purchase Order Display & Release' },
  { pattern: /\bMIGO\b/i, code: 'MIGO', meaning: 'Warehouse Goods Receipt Posting' },
  { pattern: /\bMIRO\b/i, code: 'MIRO', meaning: 'Vendor Invoice Verification' },
  { pattern: /\bMRBR\b/i, code: 'MRBR', meaning: 'Release Blocked Vendor Invoices' },
  { pattern: /\bVK1[13]\b/i, code: 'VK11/VK13', meaning: 'Sales Pricing Condition Master' },
  { pattern: /\bVL01N\b/i, code: 'VL01N', meaning: 'Create Outbound Warehouse Delivery' },
  { pattern: /\bVKM3\b/i, code: 'VKM3', meaning: 'Release Credit-Blocked Sales Order' },
  { pattern: /\bVA0[123]\b/i, code: 'VA01/VA02', meaning: 'Sales Order Entry & Maintenance' },
  { pattern: /\bOVKK\b/i, code: 'OVKK', meaning: 'Pricing Procedure Configuration' },
];

export interface ErpTerm {
  code: string;
  meaning: string;
}

export function extractErpTerms(text: string): ErpTerm[] {
  const found: ErpTerm[] = [];
  const seen = new Set<string>();
  for (const entry of ERP_CODE_GLOSSARY) {
    if (entry.pattern.test(text) && !seen.has(entry.code)) {
      seen.add(entry.code);
      found.push({ code: entry.code, meaning: entry.meaning });
    }
  }
  return found;
}
