/**
 * Zappora vertical policy — supported vs blocked categories (platform-wide).
 */

export const SUPPORTED_LABELS = [
  'Beauty & Wellness',
  'Fitness',
  'Food & Beverage',
  'Retail',
  'Education',
  'Field Services',
  'Real Estate',
  'Professional Services',
];

const BLOCKED = new Set([
  'finance',
  'fintech',
  'government',
  'gaming',
  'legal',
  'healthcare',
  'clinic',
  'medical',
]);

const LABEL_TO_KEY = {
  'Beauty & Wellness': 'beauty',
  Fitness: 'fitness',
  'Food & Beverage': 'food',
  Retail: 'retail',
  Education: 'education',
  'Field Services': 'field',
  'Real Estate': 'real_estate',
  'Professional Services': 'business',
  Healthcare: 'healthcare',
};

export function normalizeVerticalKey(value) {
  const raw = String(value || '').toLowerCase().trim();
  if (LABEL_TO_KEY[value]) return LABEL_TO_KEY[value];
  if (raw.includes('beauty') || raw.includes('salon') || raw.includes('spa')) return 'beauty';
  if (raw.includes('fitness') || raw.includes('gym') || raw.includes('yoga')) return 'fitness';
  if (raw.includes('food') || raw.includes('restaurant') || raw.includes('cafe')) return 'food';
  if (raw.includes('retail') || raw.includes('shop') || raw.includes('store')) return 'retail';
  if (raw.includes('education') || raw.includes('school') || raw.includes('academy')) return 'education';
  if (raw.includes('field') || raw.includes('plumber') || raw.includes('technician')) return 'field';
  if (raw.includes('real estate') || raw.includes('property') || raw.includes('realtor')) return 'real_estate';
  if (raw.includes('consult') || raw.includes('professional') || raw.includes('b2b')) return 'business';
  if (raw.includes('clinic') || raw.includes('health') || raw.includes('hospital') || raw.includes('doctor')) return 'healthcare';
  if (raw.includes('finance') || raw.includes('bank') || raw.includes('crypto') || raw.includes('loan')) return 'finance';
  if (raw.includes('government') || raw.includes('gov ') || raw.includes('municipal')) return 'government';
  if (raw.includes('gaming') || raw.includes('casino') || raw.includes('betting')) return 'gaming';
  if (raw.includes('law firm') || raw.includes('attorney') || raw.includes('legal practice')) return 'legal';
  return raw.replace(/[^a-z0-9_]/g, '_').replace(/_+/g, '_') || 'business';
}

export function isVerticalBlocked(value) {
  return BLOCKED.has(normalizeVerticalKey(value));
}

export function blockedVerticalMessage(value) {
  const key = normalizeVerticalKey(value);
  return (
    `The "${String(value || key).replace(/_/g, ' ')}" category is not available on Zappora. ` +
    `Supported: ${SUPPORTED_LABELS.join(', ')}. ` +
    'Healthcare, finance, government, gaming, and legal apps are blocked.'
  );
}

if (typeof globalThis !== 'undefined') {
  globalThis.ZapporaVerticalPolicy = {
    BLOCKED,
    SUPPORTED_LABELS,
    normalizeKey: normalizeVerticalKey,
    isBlocked: isVerticalBlocked,
    blockedMessage: blockedVerticalMessage,
  };
}
