import React from 'react';
import { render, screen } from '@testing-library/react';
import { LegacyUiFrame } from '@/components/layout/LegacyUiFrame';

describe('LegacyUiFrame', () => {
  it('renders iframe with default legacy UI source', () => {
    render(<LegacyUiFrame />);

    const iframe = screen.getByTitle('Basir OSINT UI');
    expect(iframe).toBeInTheDocument();
    expect(iframe).toHaveAttribute('src', '/legacy-ui/index.html');
  });

  it('uses custom src when provided', () => {
    render(<LegacyUiFrame src="/custom.html" />);

    const iframe = screen.getByTitle('Basir OSINT UI');
    expect(iframe).toHaveAttribute('src', '/custom.html');
  });
});
