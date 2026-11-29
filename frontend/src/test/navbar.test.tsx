import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Navbar } from '../components/layout/Navbar';
import { AuthProvider } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';

const renderNavbar = (initialRoute = '/dashboard') => {
  return render(
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <Navbar />
        </MemoryRouter>
      </AuthProvider>
    </ThemeProvider>
  );
};

describe('Navbar Active State & Green Indicator Logic', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('Requirement: Dashboard page MUST NOT display the green active indicator', () => {
    const { container } = renderNavbar('/dashboard');

    const dashboardLink = screen.getAllByRole('link', { name: /dashboard/i })[0];
    expect(dashboardLink).toBeInTheDocument();

    // Verify it does NOT have the green gradient background
    expect(dashboardLink.className).not.toContain('from-[#2F7D68]');
    expect(dashboardLink.className).not.toContain('shadow-md shadow-[#2F7D68]');

    // Verify no green pulsing indicator inside the dashboard link
    const greenPill = dashboardLink.querySelector('.bg-emerald-300');
    expect(greenPill).toBeNull();
  });

  it('Requirement: Root path (/) MUST NOT display the green active indicator', () => {
    const { container } = renderNavbar('/');

    const dashboardLink = screen.getAllByRole('link', { name: /dashboard/i })[0];
    expect(dashboardLink).toBeInTheDocument();
    expect(dashboardLink.className).not.toContain('from-[#2F7D68]');

    const greenPill = dashboardLink.querySelector('.bg-emerald-300');
    expect(greenPill).toBeNull();
  });

  it('Requirement: Screener page MUST display the green active indicator', () => {
    renderNavbar('/screener');

    const screenerLink = screen.getAllByRole('link', { name: /ai screener/i })[0];
    expect(screenerLink).toBeInTheDocument();

    // Must have the deep jade green gradient
    expect(screenerLink.className).toContain('from-[#2F7D68]');
    expect(screenerLink.className).toContain('text-white');

    // Must have the pulsing green indicator
    const greenPill = screenerLink.querySelector('.bg-emerald-300');
    expect(greenPill).not.toBeNull();
  });

  it('Requirement: AI Analysis page MUST display the green active indicator on /analysis and nested /analysis/:symbol', () => {
    // 1. Base analysis route
    const { unmount } = renderNavbar('/analysis');
    let analysisLink = screen.getAllByRole('link', { name: /ai analysis/i })[0];
    expect(analysisLink.className).toContain('from-[#2F7D68]');
    expect(analysisLink.querySelector('.bg-emerald-300')).not.toBeNull();
    unmount();

    // 2. Nested stock analysis route
    renderNavbar('/analysis/OGDC');
    analysisLink = screen.getAllByRole('link', { name: /ai analysis/i })[0];
    expect(analysisLink.className).toContain('from-[#2F7D68]');
    expect(analysisLink.querySelector('.bg-emerald-300')).not.toBeNull();
  });

  it('Requirement: Portfolio page MUST display the green active indicator on /portfolio', () => {
    renderNavbar('/portfolio');

    const portfolioLink = screen.getAllByRole('link', { name: /portfolio/i })[0];
    expect(portfolioLink).toBeInTheDocument();
    expect(portfolioLink.className).toContain('from-[#2F7D68]');
    expect(portfolioLink.querySelector('.bg-emerald-300')).not.toBeNull();
  });
});
