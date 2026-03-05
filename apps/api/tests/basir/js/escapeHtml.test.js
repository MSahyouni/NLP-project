/**
 * اختبارات JS — escapeHtml (سلوك متوقع للواجهة)
 * Vitest + jsdom
 */
import { describe, it, expect } from 'vitest';

// نفس السلوك المتوقع من ui/js/utils.js
function escapeHtml(text) {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = String(text);
  return div.innerHTML;
}

describe('escapeHtml', () => {
  it('returns empty string for null/undefined', () => {
    expect(escapeHtml(null)).toBe('');
    expect(escapeHtml(undefined)).toBe('');
  });

  it('escapes < and >', () => {
    expect(escapeHtml('<script>')).toBe('&lt;script&gt;');
    expect(escapeHtml('a < b')).toBe('a &lt; b');
  });

  it('escapes & and quotes', () => {
    expect(escapeHtml('a & b')).toBe('a &amp; b');
    expect(escapeHtml('"foo"')).toBe('&quot;foo&quot;');
  });

  it('keeps plain text unchanged (visible part)', () => {
    expect(escapeHtml('مرحبا')).toBe('مرحبا');
    expect(escapeHtml('Hello')).toBe('Hello');
  });
});
