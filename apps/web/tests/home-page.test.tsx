import React from 'react';
import { render, screen } from '@testing-library/react';
import Home from '@/app/page';

describe('Home page', () => {
  it('renders the legacy UI frame', () => {
    render(<Home />);

    expect(screen.getByTitle('Basir OSINT UI')).toBeInTheDocument();
  });
});
