import React from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import { DashboardPage } from '@/pages/DashboardPage';
import { MarketOverviewPage } from '@/pages/MarketOverviewPage';
import { ScreenerPage } from '@/pages/ScreenerPage';
import { MarketAnalysisPage } from '@/pages/MarketAnalysisPage';
import { PortfolioPage } from '@/pages/PortfolioPage';
import { AssistantPage } from '@/pages/AssistantPage';
import { ResearchInsightsPage } from '@/pages/ResearchInsightsPage';
import { WatchlistPage } from '@/pages/WatchlistPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { WelcomeLandingPage } from '@/pages/WelcomeLandingPage';
import { AuthProvider, useAuth } from '@/context/AuthContext';

// Protected Route Guard: Redirects unauthenticated users to the welcome landing page
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg">
        <div className="flex flex-col items-center gap-3">
          <div
            className="w-10 h-10 rounded-2xl flex items-center justify-center text-white animate-pulse shadow-lg shadow-deep-jade/20"
            style={{ background: 'linear-gradient(to bottom right, var(--psx-deep-jade), var(--psx-deep-jade-forest))' }}
          >
            <span className="font-mono font-bold text-sm">PX</span>
          </div>
          <span className="text-xs text-fg-muted font-medium">
            Verifying secure terminal session...
          </span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    // Preserve intended destination
    return <Navigate to="/welcome" state={{ from: location }} replace />;
  }

  return <AppShell>{children}</AppShell>;
}

// Public Route: Redirects authenticated users to the dashboard
function PublicLandingRoute() {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return null;
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return <WelcomeLandingPage />;
}

export function App() {
  return (
    <AuthProvider>
      <Routes>
        {/* Unauthenticated Landing / Welcome Page */}
        <Route path="/" element={<PublicLandingRoute />} />
        <Route path="/welcome" element={<PublicLandingRoute />} />

        {/* Protected Application Routes (Inside AppShell with full navigation & glass factors) */}
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/market-overview"
          element={
            <ProtectedRoute>
              <MarketOverviewPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/screener"
          element={
            <ProtectedRoute>
              <ScreenerPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analysis"
          element={
            <ProtectedRoute>
              <MarketAnalysisPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analysis/:symbol"
          element={
            <ProtectedRoute>
              <MarketAnalysisPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/portfolio"
          element={
            <ProtectedRoute>
              <PortfolioPage />
            </ProtectedRoute>
          }
        />
        {/* Unified AI Analysis route alias: redirect legacy /assistant to /analysis */}
        <Route
          path="/assistant"
          element={
            <ProtectedRoute>
              <Navigate to="/analysis" replace />
            </ProtectedRoute>
          }
        />
        <Route
          path="/insights"
          element={
            <ProtectedRoute>
              <ResearchInsightsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/watchlist"
          element={
            <ProtectedRoute>
              <WatchlistPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <SettingsPage />
            </ProtectedRoute>
          }
        />

        {/* Fallback Route */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}

export default App;
