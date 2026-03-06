import React from 'react';
import { render, screen } from '@testing-library/react';
import { afterEach, vi } from 'vitest';
import Home from '@/app/page';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Home page', () => {
  it('renders the legacy UI frame', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          signal_overview: {
            total_signals: 3,
            by_severity: { CRITICAL: 1, HIGH: 1 },
          },
          data_freshness: { summary: { stale: 1, critical: 1 } },
          generated_at: '2026-03-07T00:00:00Z',
        }),
      })
    );

    render(<Home />);

    expect(screen.getByTitle('Basir OSINT UI')).toBeInTheDocument();
    expect(await screen.findByText(/إجمالي الإشارات/)).toBeInTheDocument();
  });
});
