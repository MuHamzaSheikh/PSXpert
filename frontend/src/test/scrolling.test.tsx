import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Button } from '../components/common/Button';
import { MarketMoversTable } from '../components/dashboard/MarketMoversTable';
import { MemoryRouter } from 'react-router-dom';

describe('Page Scroll Position Preservation & Button Default Types', () => {
  it('Requirement: Button component must default to type="button" to prevent accidental form submit scrolling', () => {
    render(<Button>Click Action</Button>);
    const button = screen.getByRole('button', { name: /click action/i });
    expect(button).toHaveAttribute('type', 'button');
  });

  it('Requirement: Custom Button props with type="submit" must be respected when intended', () => {
    render(<Button type="submit">Submit Form</Button>);
    const button = screen.getByRole('button', { name: /submit form/i });
    expect(button).toHaveAttribute('type', 'submit');
  });

  it('Requirement: Tab and filter clicks in MarketMoversTable must not trigger page navigation or submit events', () => {
    const mockStocks = [
      {
        symbol: 'OGDC',
        company_name: 'Oil & Gas Development Company Limited',
        sector: 'OIL & GAS EXPLORATION COMPANIES',
        close: 142.5,
        change: 2.5,
        pct_change: 1.78,
        volume: 15420000,
        is_kse100: true,
        is_shariah: true,
      },
      {
        symbol: 'MEBL',
        company_name: 'Meezan Bank Limited',
        sector: 'COMMERCIAL BANKS',
        close: 215.0,
        change: -1.2,
        pct_change: -0.56,
        volume: 8200000,
        is_kse100: true,
        is_shariah: true,
      },
    ];

    render(
      <MemoryRouter>
        <MarketMoversTable stocks={mockStocks as any} />
      </MemoryRouter>
    );

    // Verify all tabs have type="button"
    const activeTab = screen.getByRole('button', { name: /most active/i });
    const gainersTab = screen.getByRole('button', { name: /gainers/i });
    const losersTab = screen.getByRole('button', { name: /losers/i });

    expect(activeTab).toHaveAttribute('type', 'button');
    expect(gainersTab).toHaveAttribute('type', 'button');
    expect(losersTab).toHaveAttribute('type', 'button');

    // Click gainers tab - state updates smoothly without throwing errors or submitting forms
    fireEvent.click(gainersTab);
    expect(gainersTab.className).toContain('bg-[#287A50]');
  });
});
