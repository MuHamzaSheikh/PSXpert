import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import {
  TrendingUp,
  SlidersHorizontal,
  Bot,
  ShieldCheck,
  Sparkles,
  ArrowRight,
  LineChart,
  Layers,
  Cpu,
  BarChart3,
  CheckCircle2,
  Lock,
  ChevronRight,
  Globe,
  Database,
  Mail,
  X,
  PlayCircle,
} from 'lucide-react';
import { Button } from '@/components/common/Button';
import { Badge } from '@/components/common/Badge';
import { Card } from '@/components/common/Card';
import { Input } from '@/components/common/Input';
import { ThemeToggle } from '@/components/common/ThemeToggle';

export const WelcomeLandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { user, isAuthenticated, loginWithGoogle, loginWithCustomEmail } = useAuth();
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [emailInput, setEmailInput] = useState('');
  const [nameInput, setNameInput] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const handleOpenAuth = () => {
    setAuthError(null);
    setIsAuthModalOpen(true);
  };

  const handleGooglePopup = async () => {
    setIsSubmitting(true);
    setAuthError(null);
    try {
      await loginWithGoogle();
      setIsAuthModalOpen(false);
      navigate('/dashboard');
    } catch (err: any) {
      setAuthError(err?.message || 'Google authentication was cancelled or interrupted.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDirectEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailInput.trim() || !emailInput.includes('@')) return;
    setIsSubmitting(true);
    setAuthError(null);
    try {
      await loginWithCustomEmail(emailInput.trim(), nameInput.trim() || emailInput.split('@')[0]);
      setIsAuthModalOpen(false);
      navigate('/dashboard');
    } catch (err: any) {
      setAuthError(err?.message || 'Authentication error.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F4EFE6] dark:bg-[#141718] text-[#252A2B] dark:text-[#F4EFE6] flex flex-col justify-between selection:bg-[#2F7D68]/20 relative overflow-hidden">
      {/* Background ambient radial glow */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[1000px] h-[550px] bg-gradient-to-b from-[#2F7D68]/15 via-[#694E7A]/10 to-transparent blur-3xl pointer-events-none -z-10" />

      {/* Top Welcome Landing Header */}
      <header className="sticky top-0 z-40 w-full bg-[#F4EFE6]/80 dark:bg-[#141718]/80 backdrop-blur-xl border-b border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          {/* Brand */}
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#2F7D68] to-[#1F5C4C] flex items-center justify-center text-white shadow-md shadow-[#2F7D68]/25">
              <TrendingUp className="w-5 h-5 stroke-[2.5]" />
            </div>
            <div className="flex items-center gap-1.5">
              <span className="font-black text-xl tracking-tight text-[#252A2B] dark:text-[#F4EFE6]">
                PSXpert
              </span>
              <span className="bg-[#2F7D68]/15 text-[#2F7D68] dark:text-[#3DA88D] text-[10px] font-extrabold px-1.5 py-0.5 rounded-full border border-[#2F7D68]/30">
                PRO
              </span>
            </div>
          </div>

          {/* Navigation Controls */}
          <div className="flex items-center gap-3">
            <ThemeToggle />

            {isAuthenticated ? (
              <Button
                variant="primary"
                size="md"
                onClick={() => navigate('/dashboard')}
                className="gap-2"
              >
                <span>Enter Terminal</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            ) : (
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="md"
                  onClick={handleOpenAuth}
                  className="hidden sm:inline-flex"
                >
                  Sign In
                </Button>
                <Button
                  variant="primary"
                  size="md"
                  onClick={handleOpenAuth}
                  className="gap-2 shadow-md shadow-[#2F7D68]/25"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>Get Started</span>
                </Button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1 flex flex-col justify-center max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-20">
        <div className="text-center space-y-6 max-w-4xl mx-auto">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#2F7D68]/12 text-[#2F7D68] dark:text-[#3DA88D] text-xs font-bold border border-[#2F7D68]/25 shadow-xs">
            <ShieldCheck className="w-4 h-4" />
            <span>Pakistan Stock Exchange AI Research &amp; Intelligence Platform</span>
          </div>

          {/* Main Title */}
          <h1 className="text-4xl sm:text-6xl font-black text-[#252A2B] dark:text-[#F4EFE6] tracking-tight leading-[1.12]">
            Empirical Market Intelligence for{' '}
            <span className="bg-gradient-to-r from-[#2F7D68] via-[#236353] to-[#694E7A] bg-clip-text text-transparent">
              PSX Equities
            </span>
          </h1>

          {/* Subtitle */}
          <p className="text-base sm:text-lg text-[#77736C] dark:text-[#9E988E] max-w-2xl mx-auto leading-relaxed">
            Multi-factor quantitative models, 10-session calibrated directional forecasts, 3-state HMM volatility regimes, and real-time FinBERT regulatory sentiment—built exclusively for Pakistan&apos;s capital markets.
          </p>

          {/* Call to Actions */}
          <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-3.5">
            <Button
              variant="primary"
              size="lg"
              onClick={handleOpenAuth}
              className="w-full sm:w-auto px-8 gap-2.5 text-sm sm:text-base font-bold shadow-xl shadow-[#2F7D68]/20"
            >
              <span>Launch Platform</span>
              <ArrowRight className="w-4 h-4" />
            </Button>

            <Button
              variant="glass"
              size="lg"
              onClick={handleOpenAuth}
              className="w-full sm:w-auto px-6 gap-2 text-sm sm:text-base font-semibold"
            >
              {/* Google G icon */}
              <svg className="w-4 h-4" viewBox="0 0 24 24">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                />
              </svg>
              <span>Continue with Google</span>
            </Button>
          </div>

          {/* Value Proof Badges */}
          <div className="pt-6 flex flex-wrap items-center justify-center gap-6 text-xs text-[#77736C] dark:text-[#9E988E]">
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#2F7D68]" />
              <span>506 Active PSX Equities</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#2F7D68]" />
              <span>Zero Lookahead Invariant</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#2F7D68]" />
              <span>Point-in-Time DPS Certified</span>
            </div>
          </div>
        </div>

        {/* Feature Value Grid in Glass Cards (Pure Introduction, No Dashboard Leakage) */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-16 max-w-5xl mx-auto">
          {/* Feature 1 */}
          <Card className="p-6 space-y-3.5 hover:-translate-y-1 transition-all duration-300">
            <div className="w-11 h-11 rounded-2xl bg-[#2F7D68]/15 text-[#2F7D68] dark:text-[#3DA88D] flex items-center justify-center shadow-xs">
              <Cpu className="w-5 h-5" />
            </div>
            <h3 className="text-base font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
              10-Session Directional Models
            </h3>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] leading-relaxed">
              Calibrated multi-class predictions (Up, Sideways, Down) trained over LightGBM, XGBoost, and Random Forest pipelines with dynamic ATR targets.
            </p>
          </Card>

          {/* Feature 2 */}
          <Card className="p-6 space-y-3.5 hover:-translate-y-1 transition-all duration-300">
            <div className="w-11 h-11 rounded-2xl bg-[#694E7A]/15 text-[#694E7A] dark:text-[#A888BF] flex items-center justify-center shadow-xs">
              <SlidersHorizontal className="w-5 h-5" />
            </div>
            <h3 className="text-base font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
              Natural Language Screener
            </h3>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] leading-relaxed">
              Query the entire 506-company PSX board with plain English sentences like &ldquo;Top 5 Commercial Banks with bullish outlook&rdquo; and receive ranked results.
            </p>
          </Card>

          {/* Feature 3 */}
          <Card className="p-6 space-y-3.5 hover:-translate-y-1 transition-all duration-300">
            <div className="w-11 h-11 rounded-2xl bg-amber-500/15 text-amber-600 dark:text-amber-400 flex items-center justify-center shadow-xs">
              <Layers className="w-5 h-5" />
            </div>
            <h3 className="text-base font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
              Gaussian HMM Market Regimes
            </h3>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] leading-relaxed">
              Unsupervised Hidden Markov Models continuously identify whether individual stocks and sectors are in Accumulation, High-Vol Trending, or Panic states.
            </p>
          </Card>
        </div>
      </main>

      {/* Landing Footer */}
      <footer className="border-t border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 py-6 px-4 text-center text-xs text-[#77736C] dark:text-[#9E988E]">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <div>
            &copy; {new Date().getFullYear()} PSXpert / InvestOPak. Enterprise Quantitative Intelligence.
          </div>
          <div className="flex items-center gap-4">
            <span>Trading Terminal</span>
            <span>•</span>
            <span>Security &amp; Privacy</span>
            <span>•</span>
            <span className="text-[#2F7D68] font-semibold">PSX Verified</span>
          </div>
        </div>
      </footer>

      {/* Real Google / Account Authentication Modal */}
      {isAuthModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="relative w-full max-w-md rounded-3xl bg-[#FFFCF6] dark:bg-[#1C2022] border border-[#DDD5C9] dark:border-[#DDD5C9]/20 shadow-2xl p-6 sm:p-7 space-y-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-full bg-white dark:bg-[#252A2C] border border-[#DDD5C9] flex items-center justify-center shadow-xs">
                  <svg className="w-4 h-4" viewBox="0 0 24 24">
                    <path
                      fill="#4285F4"
                      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                    />
                  </svg>
                </div>
                <h3 className="font-extrabold text-base text-[#252A2B] dark:text-[#F4EFE6]">
                  Sign In to PSXpert
                </h3>
              </div>
              <button
                onClick={() => setIsAuthModalOpen(false)}
                className="p-1 rounded-full text-[#77736C] hover:text-[#252A2B] transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-[#77736C] dark:text-[#9E988E] leading-relaxed">
              Authenticate using your Google or Gmail account. A backend session token is issued and validated with zero client secret exposure.
            </p>

            {authError && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-semibold">
                {authError}
              </div>
            )}

            {/* Google Authentication Button */}
            <button
              onClick={handleGooglePopup}
              disabled={isSubmitting}
              className="w-full py-2.5 px-4 rounded-xl border border-[#DDD5C9] dark:border-[#DDD5C9]/20 hover:bg-neutral-100 dark:hover:bg-[#252A2C] flex items-center justify-center gap-2.5 text-xs font-bold text-[#252A2B] dark:text-[#F4EFE6] transition-all shadow-xs cursor-pointer disabled:opacity-50"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                />
              </svg>
              <span>{isSubmitting ? 'Authenticating with Google...' : 'Continue with Google Account'}</span>
            </button>

            <div className="flex items-center gap-2 text-[10px] text-[#77736C] uppercase font-bold tracking-wider justify-center">
              <span className="w-12 h-px bg-[#DDD5C9]/80" />
              <span>Or enter verified email</span>
              <span className="w-12 h-px bg-[#DDD5C9]/80" />
            </div>

            <form onSubmit={handleDirectEmail} className="space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                  Email Address
                </label>
                <Input
                  icon={<Mail className="w-4 h-4" />}
                  type="email"
                  required
                  placeholder="name@example.com"
                  value={emailInput}
                  onChange={e => setEmailInput(e.target.value)}
                />
              </div>

              <div>
                <label className="block font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                  Full Name
                </label>
                <Input
                  type="text"
                  placeholder="e.g. Muhammad Shoaib"
                  value={nameInput}
                  onChange={e => setNameInput(e.target.value)}
                />
              </div>

              <Button
                type="submit"
                variant="primary"
                size="md"
                isLoading={isSubmitting}
                className="w-full"
              >
                Sign In &amp; Launch Terminal
              </Button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
