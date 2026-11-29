import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card } from '@/components/common/Card';
import { Badge } from '@/components/common/Badge';
import { Button } from '@/components/common/Button';
import { Input } from '@/components/common/Input';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { api } from '@/api/client';
import { useAuth } from '@/context/AuthContext';
import {
  Briefcase,
  TrendingUp,
  TrendingDown,
  Plus,
  Trash2,
  DollarSign,
  PieChart,
  ShieldAlert,
  ArrowUpRight,
  ArrowDownRight,
  X,
  CheckCircle,
  Coins,
  ShieldCheck,
  RefreshCw,
  Clock,
  Calendar,
  FileText,
  AlertCircle,
  Layers,
  ArrowRight,
} from 'lucide-react';

interface HoldingItem {
  id: string;
  symbol: string;
  company_name: string;
  sector: string;
  shares: number;
  avg_buy_price: number;
  current_price: number;
  total_cost: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  portfolio_weight_pct: number;
  last_price_date?: string;
}

interface TransactionItem {
  id: string;
  symbol: string;
  company_name: string;
  transaction_type: 'BUY' | 'SELL';
  shares: number;
  price_pkr: number;
  total_amount: number;
  transaction_cost: number;
  transaction_date: string;
  notes?: string;
  created_at: string;
}

export const PortfolioPage: React.FC = () => {
  const { user, token } = useAuth();
  const navigate = useNavigate();

  // Portfolio state loaded directly from authenticated backend
  const [summary, setSummary] = useState<any>(null);
  const [holdings, setHoldings] = useState<HoldingItem[]>([]);
  const [transactions, setTransactions] = useState<TransactionItem[]>([]);
  const [analytics, setAnalytics] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [activeTab, setActiveTab] = useState<'HOLDINGS' | 'TRANSACTIONS' | 'ANALYTICS'>('HOLDINGS');

  // Trade Modal State
  const [isTradeModalOpen, setIsTradeModalOpen] = useState(false);
  const [tradeSymbol, setTradeSymbol] = useState('');
  const [tradeType, setTradeType] = useState<'BUY' | 'SELL'>('BUY');
  const [tradeShares, setTradeShares] = useState<number>(100);
  const [tradePrice, setTradePrice] = useState<number>(200);
  const [tradeCost, setTradeCost] = useState<number>(25);
  const [tradeDate, setTradeDate] = useState<string>(new Date().toISOString().split('T')[0]);
  const [tradeNotes, setTradeNotes] = useState<string>('');
  const [tradeError, setTradeError] = useState<string | null>(null);
  const [tradeSubmitting, setTradeSubmitting] = useState(false);

  // Load portfolio data from secure backend
  const fetchPortfolioData = async () => {
    if (!token) return;
    try {
      setIsRefreshing(true);
      const [sumRes, txRes] = await Promise.all([
        api.getPortfolioSummary(token),
        api.getPortfolioTransactions(token),
      ]);

      if (sumRes.data) {
        setSummary(sumRes.data.summary);
        setHoldings(sumRes.data.holdings || []);
        setAnalytics(sumRes.data.analytics || null);
      }
      if (txRes.data) {
        setTransactions(txRes.data || []);
      }
    } catch (err) {
      console.error('Failed to load portfolio:', err);
    } finally {
      setLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchPortfolioData();
  }, [token]);

  // Submit genuine buy/sell trade
  const handleAddTrade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setTradeError(null);

    const sym = tradeSymbol.trim().toUpperCase();
    if (!sym || tradeShares <= 0 || tradePrice <= 0) {
      setTradeError('Please enter a valid stock symbol, shares count, and execution price.');
      return;
    }

    setTradeSubmitting(true);
    try {
      const res = await api.addPortfolioTransaction(token, {
        symbol: sym,
        transaction_type: tradeType,
        shares: Number(tradeShares),
        price_pkr: Number(tradePrice),
        transaction_cost: Number(tradeCost || 0),
        transaction_date: tradeDate,
        notes: tradeNotes.trim() || undefined,
      });

      if (res.success) {
        setIsTradeModalOpen(false);
        setTradeSymbol('');
        setTradeShares(100);
        setTradeNotes('');
        await fetchPortfolioData();
      } else {
        setTradeError(res.error || 'Failed to record transaction.');
      }
    } catch (err: any) {
      setTradeError(err?.message || 'Transaction submission failed.');
    } finally {
      setTradeSubmitting(false);
    }
  };

  // Delete transaction with confirmation
  const handleDeleteTransaction = async (txId: string) => {
    if (!token) return;
    if (!window.confirm('Are you sure you want to delete this transaction? Holdings will be recalculated.')) {
      return;
    }

    try {
      const res = await api.deletePortfolioTransaction(token, txId);
      if (res.success) {
        await fetchPortfolioData();
      } else {
        alert(res.error || 'Failed to delete transaction.');
      }
    } catch (err) {
      console.error('Delete error:', err);
    }
  };

  const totalCost = summary?.total_invested || 0;
  const totalCurrentValue = summary?.current_value || 0;
  const totalUnrealizedPnL = summary?.unrealized_pnl || 0;
  const totalPnLPct = summary?.unrealized_pnl_pct || 0;
  const realizedPnL = summary?.realized_pnl || 0;
  const isPortfolioProfitable = totalUnrealizedPnL >= 0;

  return (
    <div className="space-y-6 max-w-7xl mx-auto animate-in fade-in duration-300">
      {/* 1. Header with Account Identifier & Add Trade Action */}
      <PageHeader
        title="Personal Portfolio Management"
        subtitle={`Auditable investment ledger for ${user?.email || 'Authenticated User'}. Account-isolated and dynamically valued against live PSX records.`}
        breadcrumbs={[
          { label: 'PSXpert', href: '/' },
          { label: 'Portfolio' },
        ]}
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={fetchPortfolioData}
              disabled={isRefreshing}
              className="gap-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Refresh</span>
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setTradeError(null);
                setIsTradeModalOpen(true);
              }}
              className="gap-1.5 shadow-sm"
            >
              <Plus className="w-4 h-4 stroke-[2.5]" />
              Record Transaction
            </Button>
          </div>
        }
      />

      {/* 2. Portfolio Summary Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Current Portfolio Value"
          value={`PKR ${totalCurrentValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          subtitle={`Cost Basis: PKR ${totalCost.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          icon={<Briefcase className="w-5 h-5" />}
          trend={isPortfolioProfitable ? 'up' : 'down'}
        />

        <StatCard
          title="Unrealized P&L"
          value={`${totalUnrealizedPnL >= 0 ? '+' : ''}PKR ${Math.abs(totalUnrealizedPnL).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          subtitle={`${totalPnLPct >= 0 ? '+' : ''}${totalPnLPct.toFixed(2)}% net capital gain`}
          icon={isPortfolioProfitable ? <TrendingUp className="w-5 h-5" /> : <TrendingDown className="w-5 h-5" />}
          trend={isPortfolioProfitable ? 'up' : 'down'}
        />

        <StatCard
          title="Realized Net P&L"
          value={`${realizedPnL >= 0 ? '+' : ''}PKR ${Math.abs(realizedPnL).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          subtitle={`From executed liquidations`}
          icon={<Coins className="w-5 h-5" />}
          trend={realizedPnL >= 0 ? 'up' : 'down'}
        />

        <StatCard
          title="Active Positions"
          value={`${summary?.total_stocks || 0} Stocks`}
          subtitle={`${(summary?.total_shares || 0).toLocaleString()} Total Shares Owned`}
          icon={<Layers className="w-5 h-5" />}
        />
      </div>

      {/* 3. Navigation Tabs: Holdings vs Transactions vs Analytics */}
      <div className="flex items-center gap-2 border-b border-[#DDD5C9]/60 dark:border-[#DDD5C9]/15 pb-2">
        <button
          type="button"
          onClick={() => setActiveTab('HOLDINGS')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all ${
            activeTab === 'HOLDINGS'
              ? 'bg-[#2F7D68] text-white shadow-sm'
              : 'text-[#77736C] hover:text-[#252A2B] dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5'
          }`}
        >
          Holdings ({holdings.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('TRANSACTIONS')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all ${
            activeTab === 'TRANSACTIONS'
              ? 'bg-[#2F7D68] text-white shadow-sm'
              : 'text-[#77736C] hover:text-[#252A2B] dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5'
          }`}
        >
          Transaction History ({transactions.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('ANALYTICS')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all ${
            activeTab === 'ANALYTICS'
              ? 'bg-[#2F7D68] text-white shadow-sm'
              : 'text-[#77736C] hover:text-[#252A2B] dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5'
          }`}
        >
          Portfolio Analytics
        </button>
      </div>

      {/* 4. TAB CONTENT: HOLDINGS */}
      {activeTab === 'HOLDINGS' && (
        <Card className="overflow-hidden p-0 border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20">
          <div className="p-4 sm:p-5 flex items-center justify-between border-b border-[#DDD5C9]/50 dark:border-[#DDD5C9]/15 bg-white/40 dark:bg-[#141617]/40">
            <div>
              <h3 className="font-bold text-sm sm:text-base text-[#252A2B] dark:text-[#F4EFE6]">
                Equities Holdings &amp; Current Market Valuation
              </h3>
              <p className="text-xs text-[#77736C] dark:text-[#9E988E]">
                Weighted-average cost basis updated for brokerage expenses and real-time PSX closing prices.
              </p>
            </div>
          </div>

          {holdings.length === 0 ? (
            <div className="p-12 text-center flex flex-col items-center justify-center">
              <div className="w-14 h-14 rounded-2xl bg-[#2F7D68]/10 text-[#2F7D68] flex items-center justify-center mb-3">
                <Briefcase className="w-7 h-7" />
              </div>
              <h4 className="font-bold text-base text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                No active stock holdings
              </h4>
              <p className="text-xs text-[#77736C] dark:text-[#9E988E] max-w-sm mb-4">
                Your portfolio for account <strong>{user?.email}</strong> is completely empty. Click below to add your first PSX stock purchase.
              </p>
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  setTradeError(null);
                  setIsTradeModalOpen(true);
                }}
              >
                <Plus className="w-4 h-4 mr-1.5" />
                Add First Stock
              </Button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead>
                  <tr className="border-b border-[#DDD5C9]/60 dark:border-[#DDD5C9]/20 text-[11px] font-bold text-[#77736C] dark:text-[#9E988E] uppercase tracking-wider bg-black/[0.02] dark:bg-white/[0.02]">
                    <th className="py-3 px-4">Stock</th>
                    <th className="py-3 px-4 text-right">Shares</th>
                    <th className="py-3 px-4 text-right">Avg Cost</th>
                    <th className="py-3 px-4 text-right">Current Price</th>
                    <th className="py-3 px-4 text-right">Total Invested</th>
                    <th className="py-3 px-4 text-right">Market Value</th>
                    <th className="py-3 px-4 text-right">Unrealized P&amp;L</th>
                    <th className="py-3 px-4 text-right">Weight</th>
                    <th className="py-3 px-4 text-center">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDD5C9]/40 dark:divide-[#DDD5C9]/10">
                  {holdings.map((h) => {
                    const isProfit = h.unrealized_pnl >= 0;
                    return (
                      <tr key={h.symbol} className="hover:bg-black/[0.015] dark:hover:bg-white/[0.015] transition-colors">
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2">
                            <div>
                              <div className="font-extrabold text-[#252A2B] dark:text-[#F4EFE6] flex items-center gap-1.5">
                                {h.symbol}
                                <span className="text-[10px] px-1.5 py-0.5 rounded-sm bg-[#2F7D68]/10 text-[#2F7D68] dark:text-[#3DA88D] font-mono">
                                  {h.sector.split(' ')[0]}
                                </span>
                              </div>
                              <div className="text-[11px] text-[#77736C] dark:text-[#9E988E] truncate max-w-[140px] sm:max-w-[200px]">
                                {h.company_name}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-semibold text-[#252A2B] dark:text-[#F4EFE6]">
                          {h.shares.toLocaleString()}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-[#77736C] dark:text-[#9E988E]">
                          PKR {h.avg_buy_price.toFixed(2)}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-[#252A2B] dark:text-[#F4EFE6]">
                          PKR {h.current_price.toFixed(2)}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-[#77736C] dark:text-[#9E988E]">
                          PKR {Math.round(h.total_cost).toLocaleString()}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-[#252A2B] dark:text-[#F4EFE6]">
                          PKR {Math.round(h.current_value).toLocaleString()}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className={`font-mono font-bold flex items-center justify-end gap-1 ${isProfit ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                            {isProfit ? <ArrowUpRight className="w-3.5 h-3.5" /> : <ArrowDownRight className="w-3.5 h-3.5" />}
                            {isProfit ? '+' : ''}PKR {Math.round(h.unrealized_pnl).toLocaleString()}
                          </div>
                          <div className={`text-[10px] font-mono ${isProfit ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                            ({isProfit ? '+' : ''}{h.unrealized_pnl_pct.toFixed(2)}%)
                          </div>
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6]">
                          {h.portfolio_weight_pct.toFixed(1)}%
                        </td>
                        <td className="py-3 px-4 text-center">
                          <button
                            onClick={() => navigate(`/analysis/${h.symbol}`)}
                            title="Analyze in unified workspace"
                            className="inline-flex items-center gap-1 text-[11px] font-bold text-[#2F7D68] hover:underline"
                          >
                            Analyze
                            <ArrowRight className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* 5. TAB CONTENT: AUDITABLE TRANSACTION HISTORY */}
      {activeTab === 'TRANSACTIONS' && (
        <Card className="overflow-hidden p-0 border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20">
          <div className="p-4 sm:p-5 flex items-center justify-between border-b border-[#DDD5C9]/50 dark:border-[#DDD5C9]/15 bg-white/40 dark:bg-[#141617]/40">
            <div>
              <h3 className="font-bold text-sm sm:text-base text-[#252A2B] dark:text-[#F4EFE6]">
                Auditable Transaction Ledger
              </h3>
              <p className="text-xs text-[#77736C] dark:text-[#9E988E]">
                Complete audit history of buy and sell executions recorded under user identity <strong>{user?.email}</strong>.
              </p>
            </div>
          </div>

          {transactions.length === 0 ? (
            <div className="p-10 text-center text-xs text-[#77736C]">
              No transactions have been logged yet for this account.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead>
                  <tr className="border-b border-[#DDD5C9]/60 dark:border-[#DDD5C9]/20 text-[11px] font-bold text-[#77736C] dark:text-[#9E988E] uppercase tracking-wider bg-black/[0.02] dark:bg-white/[0.02]">
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Stock</th>
                    <th className="py-3 px-4 text-right">Shares</th>
                    <th className="py-3 px-4 text-right">Price (PKR)</th>
                    <th className="py-3 px-4 text-right">Fee (PKR)</th>
                    <th className="py-3 px-4 text-right">Total (PKR)</th>
                    <th className="py-3 px-4">Notes</th>
                    <th className="py-3 px-4 text-center">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDD5C9]/40 dark:divide-[#DDD5C9]/10">
                  {transactions.map((tx) => (
                    <tr key={tx.id} className="hover:bg-black/[0.015] dark:hover:bg-white/[0.015] transition-colors">
                      <td className="py-3 px-4 font-mono text-xs text-[#77736C] dark:text-[#9E988E]">
                        {tx.transaction_date}
                      </td>
                      <td className="py-3 px-4">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-extrabold ${
                          tx.transaction_type === 'BUY'
                            ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                            : 'bg-rose-500/15 text-rose-700 dark:text-rose-400'
                        }`}>
                          {tx.transaction_type}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-bold text-[#252A2B] dark:text-[#F4EFE6]">
                        {tx.symbol}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-semibold">
                        {tx.shares.toLocaleString()}
                      </td>
                      <td className="py-3 px-4 text-right font-mono">
                        {tx.price_pkr.toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-[#77736C]">
                        {tx.transaction_cost.toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold">
                        {Math.round(tx.total_amount).toLocaleString()}
                      </td>
                      <td className="py-3 px-4 text-xs text-[#77736C] dark:text-[#9E988E] max-w-[160px] truncate">
                        {tx.notes || '-'}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <button
                          onClick={() => handleDeleteTransaction(tx.id)}
                          title="Delete transaction"
                          className="p-1 rounded text-[#77736C] hover:text-rose-600 hover:bg-rose-500/10 transition-colors"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* 6. TAB CONTENT: PORTFOLIO ANALYTICS */}
      {activeTab === 'ANALYTICS' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Sector Allocation Breakdown */}
          <Card className="p-5 border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20">
            <h4 className="font-bold text-sm sm:text-base text-[#252A2B] dark:text-[#F4EFE6] mb-1">
              Sector Allocation
            </h4>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] mb-4">
              Capital distribution across PSX market sectors.
            </p>

            {analytics?.sector_allocation?.length ? (
              <div className="space-y-3">
                {analytics.sector_allocation.map((sec: any) => (
                  <div key={sec.sector} className="space-y-1">
                    <div className="flex justify-between text-xs font-semibold">
                      <span className="text-[#252A2B] dark:text-[#F4EFE6] truncate max-w-[200px]">
                        {sec.sector}
                      </span>
                      <span className="font-mono text-[#77736C] dark:text-[#9E988E]">
                        PKR {Math.round(sec.value).toLocaleString()} ({sec.percentage}%)
                      </span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-black/5 dark:bg-white/5 overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-[#2F7D68] to-[#3DA88D] rounded-full"
                        style={{ width: `${Math.min(100, sec.percentage)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-8 text-center text-xs text-[#77736C]">
                No sector analytics available until stocks are added.
              </div>
            )}
          </Card>

          {/* Performance Highlights */}
          <Card className="p-5 border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 flex flex-col justify-between">
            <div>
              <h4 className="font-bold text-sm sm:text-base text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                Holding Performance Highlights
              </h4>
              <p className="text-xs text-[#77736C] dark:text-[#9E988E] mb-4">
                Best and worst performing holdings based on current market valuation.
              </p>

              {analytics?.best_performer ? (
                <div className="space-y-3">
                  <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
                    <div className="text-[11px] font-bold text-emerald-800 dark:text-emerald-400 uppercase">
                      Top Outperformer
                    </div>
                    <div className="flex items-center justify-between mt-1">
                      <strong className="text-sm font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
                        {analytics.best_performer.symbol}
                      </strong>
                      <span className="text-xs font-mono font-bold text-emerald-700 dark:text-emerald-400">
                        +{analytics.best_performer.unrealized_pnl_pct}% (+PKR {Math.round(analytics.best_performer.unrealized_pnl).toLocaleString()})
                      </span>
                    </div>
                  </div>

                  {analytics.worst_performer && (
                    <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20">
                      <div className="text-[11px] font-bold text-rose-800 dark:text-rose-400 uppercase">
                        Lagging Position
                      </div>
                      <div className="flex items-center justify-between mt-1">
                        <strong className="text-sm font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
                          {analytics.worst_performer.symbol}
                        </strong>
                        <span className="text-xs font-mono font-bold text-rose-700 dark:text-rose-400">
                          {analytics.worst_performer.unrealized_pnl_pct}% (PKR {Math.round(analytics.worst_performer.unrealized_pnl).toLocaleString()})
                        </span>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-8 text-center text-xs text-[#77736C]">
                  No performance metrics available yet.
                </div>
              )}
            </div>

            <div className="mt-4 pt-3 border-t border-[#DDD5C9]/40 dark:border-[#DDD5C9]/15 text-[11px] text-[#77736C]">
              🛡️ All records are encrypted and isolated per authenticated Google session.
            </div>
          </Card>
        </div>
      )}

      {/* 7. Trade Execution Modal */}
      {isTradeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-md animate-in fade-in duration-200">
          <div className="w-full max-w-md rounded-2xl bg-[#FFFCF6] dark:bg-[#1C2022] border border-[#DDD5C9] dark:border-[#DDD5C9]/25 shadow-2xl p-5 sm:p-6 relative">
            <button
              onClick={() => setIsTradeModalOpen(false)}
              className="absolute right-4 top-4 text-[#77736C] hover:text-[#252A2B] dark:hover:text-white"
            >
              <X className="w-5 h-5" />
            </button>

            <h3 className="font-extrabold text-base sm:text-lg text-[#252A2B] dark:text-[#F4EFE6] mb-1">
              Record Portfolio Transaction
            </h3>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] mb-4">
              Enter execution details for your personal account (<strong>{user?.email}</strong>).
            </p>

            {tradeError && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-700 dark:text-rose-400 text-xs mb-3 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{tradeError}</span>
              </div>
            )}

            <form onSubmit={handleAddTrade} className="space-y-4">
              {/* Type Switcher */}
              <div className="flex rounded-xl bg-black/5 dark:bg-white/5 p-1 text-xs">
                <button
                  type="button"
                  onClick={() => setTradeType('BUY')}
                  className={`flex-1 py-1.5 rounded-lg font-bold transition-all ${
                    tradeType === 'BUY'
                      ? 'bg-emerald-600 text-white shadow-sm'
                      : 'text-[#77736C]'
                  }`}
                >
                  BUY (Accumulate)
                </button>
                <button
                  type="button"
                  onClick={() => setTradeType('SELL')}
                  className={`flex-1 py-1.5 rounded-lg font-bold transition-all ${
                    tradeType === 'SELL'
                      ? 'bg-rose-600 text-white shadow-sm'
                      : 'text-[#77736C]'
                  }`}
                >
                  SELL (Liquidate)
                </button>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                  PSX Stock Symbol
                </label>
                <Input
                  type="text"
                  required
                  placeholder="e.g. MEBL, OGDC, SYS, LUCK"
                  value={tradeSymbol}
                  onChange={e => setTradeSymbol(e.target.value.toUpperCase())}
                  className="uppercase font-mono font-bold"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                    Shares
                  </label>
                  <Input
                    type="number"
                    required
                    min={1}
                    value={tradeShares}
                    onChange={e => setTradeShares(Number(e.target.value))}
                    className="font-mono font-bold"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                    Execution Price (PKR)
                  </label>
                  <Input
                    type="number"
                    step="0.01"
                    required
                    min={0.1}
                    value={tradePrice}
                    onChange={e => setTradePrice(Number(e.target.value))}
                    className="font-mono font-bold"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                    Brokerage Fee (PKR)
                  </label>
                  <Input
                    type="number"
                    step="0.01"
                    min={0}
                    value={tradeCost}
                    onChange={e => setTradeCost(Number(e.target.value))}
                    className="font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                    Execution Date
                  </label>
                  <Input
                    type="date"
                    required
                    value={tradeDate}
                    onChange={e => setTradeDate(e.target.value)}
                    className="font-mono"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] mb-1">
                  Transaction Notes (Optional)
                </label>
                <Input
                  type="text"
                  placeholder="e.g. Dividend reinvestment, swing trade"
                  value={tradeNotes}
                  onChange={e => setTradeNotes(e.target.value)}
                />
              </div>

              <div className="p-3 rounded-xl bg-[#2F7D68]/10 text-xs flex items-center justify-between font-mono">
                <span className="text-[#77736C]">Total Investment:</span>
                <strong className="text-[#2F7D68] text-sm">
                  PKR {((tradeShares * tradePrice) + Number(tradeCost || 0)).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </strong>
              </div>

              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={tradeSubmitting}
                className="w-full"
              >
                {tradeSubmitting ? 'Recording...' : 'Commit to Auditable Ledger'}
              </Button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
