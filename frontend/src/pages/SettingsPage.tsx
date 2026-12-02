import React, { useState } from 'react';
import { Card } from '@/components/common/Card';
import { Badge } from '@/components/common/Badge';
import { Button } from '@/components/common/Button';
import { Input } from '@/components/common/Input';
import { PageHeader } from '@/components/common/PageHeader';
import { useTheme } from '@/context/ThemeContext';
import {
  Settings,
  Sun,
  Moon,
  Bell,
  Sliders,
  Shield,
  Server,
  Save,
  CheckCircle2,
  RefreshCw,
  Cpu,
  Layers,
} from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme } = useTheme();

  // Settings State
  const [apiHost, setApiHost] = useState('http://127.0.0.1:8000');
  const [riskProfile, setRiskProfile] = useState<'conservative' | 'balanced' | 'aggressive'>('balanced');
  const [notifyPriceAlerts, setNotifyPriceAlerts] = useState(true);
  const [notifySentimentAlerts, setNotifySentimentAlerts] = useState(true);
  const [notifyAnnouncements, setNotifyAnnouncements] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    localStorage.setItem('psxpert_api_host', apiHost);
    localStorage.setItem('psxpert_risk_profile', riskProfile);
    setSavedSuccess(true);
    setTimeout(() => setSavedSuccess(false), 3000);
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto animate-in fade-in duration-300">
      {/* 1. Standardized Watermelon Page Header */}
      <PageHeader
        title="Settings &amp; Model Preferences"
        subtitle="Configure terminal appearance, risk parameters, alert thresholds, and backend inference endpoints."
        breadcrumbs={[
          { label: 'InvestOPak', href: '/' },
          { label: 'Settings' },
        ]}
        actions={
          savedSuccess ? (
            <Badge variant="bull" size="md">
              <CheckCircle2 className="w-4 h-4" />
              <span>Preferences Saved</span>
            </Badge>
          ) : undefined
        }
      />

      <form onSubmit={handleSave} className="space-y-6">
        {/* Appearance Card */}
        <Card className="p-6 space-y-5">
          <div className="flex items-center gap-2 border-b border-divider pb-3">
            <Sun className="w-4 h-4 text-amber-500" />
            <h2 className="font-bold text-sm text-fg">Appearance &amp; Theme</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div
              onClick={() => setTheme('light')}
              className={`p-4 rounded-2xl border cursor-pointer transition-all flex items-center justify-between ${
                theme === 'light'
                  ? 'border-secondary bg-royal-plum/10 shadow-sm'
                  : 'border-border bg-[var(--glass-bg-input)] hover:bg-surface'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-full bg-amber-400/20 text-amber-600 flex items-center justify-center">
                  <Sun className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-bold text-xs text-fg">Warm Glassmorphism Ivory</div>
                  <div className="text-[11px] text-fg-muted">Soft parchment canvas &amp; amber warmth</div>
                </div>
              </div>
              {theme === 'light' && <CheckCircle2 className="w-4 h-4 text-secondary" />}
            </div>

            <div
              onClick={() => setTheme('dark')}
              className={`p-4 rounded-2xl border cursor-pointer transition-all flex items-center justify-between ${
                theme === 'dark'
                  ? 'border-deep-jade bg-deep-jade/15 shadow-sm'
                  : 'border-border bg-[var(--glass-bg-input)] hover:bg-surface'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-full bg-deep-jade/20 text-primary flex items-center justify-center">
                  <Moon className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-bold text-xs text-fg">Trading Terminal Dark</div>
                  <div className="text-[11px] text-fg-muted">High-contrast obsidian glass surfaces</div>
                </div>
              </div>
              {theme === 'dark' && <CheckCircle2 className="w-4 h-4 text-primary" />}
            </div>
          </div>
        </Card>

        {/* Backend Endpoint Card */}
        <Card className="p-6 space-y-4">
          <div className="flex items-center gap-2 border-b border-divider pb-3">
            <Server className="w-4 h-4 text-primary" />
            <h2 className="font-bold text-sm text-fg">Inference &amp; API Connectivity</h2>
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-semibold text-fg">
              FastAPI Engine Host URL
            </label>
            <Input
              type="text"
              value={apiHost}
              onChange={e => setApiHost(e.target.value)}
              className="font-mono text-xs"
            />
            <p className="text-[11px] text-fg-muted">
              Points to your verified Python backend server delivering 10-session hybrid probabilities and PSX technical features.
            </p>
          </div>
        </Card>

        {/* Risk & Portfolio Optimization Preferences */}
        <Card className="p-6 space-y-4">
          <div className="flex items-center gap-2 border-b border-divider pb-3">
            <Shield className="w-4 h-4 text-secondary" />
            <h2 className="font-bold text-sm text-fg">Risk Tolerance Profiling</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {(['conservative', 'balanced', 'aggressive'] as const).map(p => (
              <div
                key={p}
                onClick={() => setRiskProfile(p)}
                className={`p-3.5 rounded-2xl border cursor-pointer capitalize text-center transition-all ${
                  riskProfile === p
                    ? 'border-deep-jade bg-deep-jade/15 font-bold text-primary shadow-xs'
                    : 'border-border bg-[var(--glass-bg-input)] text-fg-muted'
                }`}
              >
                <div className="text-xs">{p}</div>
                <div className="text-[10px] text-fg-muted mt-0.5">
                  {p === 'conservative' ? 'Max DD < 8%' : p === 'balanced' ? 'Max DD < 15%' : 'Max DD < 25%'}
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Submit Action */}
        <div className="flex justify-end pt-2">
          <Button type="submit" variant="primary" size="md">
            <Save className="w-4 h-4" />
            <span>Save Terminal Settings</span>
          </Button>
        </div>
      </form>
    </div>
  );
};
