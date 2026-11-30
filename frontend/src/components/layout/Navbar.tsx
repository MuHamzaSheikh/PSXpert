import React, { useState, useEffect, useRef } from 'react';
import { NavLink, Link, useNavigate, useLocation } from 'react-router-dom';
import {
  TrendingUp,
  Search,
  SlidersHorizontal,
  LineChart,
  Briefcase,
  Bot,
  FileText,
  Star,
  Settings,
  Menu,
  X,
  ChevronDown,
  User,
  Sparkles,
  LogOut,
  LayoutGrid,
} from 'lucide-react';
import { ThemeToggle } from '@/components/common/ThemeToggle';
import { MarketStatusBar } from './MarketStatusBar';
import { GlobalSearchModal } from './GlobalSearchModal';
import { useAuth } from '@/context/AuthContext';

interface NavItem {
  name: string;
  path: string;
  icon: React.ComponentType<{ className?: string }>;
  isNew?: boolean;
}

export const Navbar: React.FC = () => {
  const { user, token, isAuthenticated, loginWithGoogle, logout } = useAuth();
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isMoreMenuOpen, setIsMoreMenuOpen] = useState(false);
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const moreMenuRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    setIsMobileMenuOpen(false);
    setIsMoreMenuOpen(false);
    setIsUserMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (moreMenuRef.current && !moreMenuRef.current.contains(e.target as Node)) {
        setIsMoreMenuOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) {
        setIsUserMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setIsSearchOpen(true);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const primaryLinks: NavItem[] = [
    { name: 'Dashboard', path: '/dashboard', icon: TrendingUp },
    { name: 'AI Screener', path: '/screener', icon: SlidersHorizontal },
    { name: 'AI Analysis', path: '/analysis', icon: LineChart },
    { name: 'Portfolio', path: '/portfolio', icon: Briefcase },
  ];

  const secondaryLinks: NavItem[] = [
    { name: 'Research', path: '/insights', icon: FileText },
    { name: 'Watchlist', path: '/watchlist', icon: Star },
    { name: 'Settings', path: '/settings', icon: Settings },
  ];

  const allNavLinks = [...primaryLinks, ...secondaryLinks];

  const isSecondaryActive = secondaryLinks.some(link => location.pathname.startsWith(link.path));

  return (
    <>
      <header className="sticky top-0 z-40 w-full bg-[#F4EFE6]/80 dark:bg-[#141718]/80 backdrop-blur-xl border-b border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 shadow-sm">
        {/* Upper Top Status Strip */}
        <MarketStatusBar />

        {/* Floating Main Glass Navbar */}
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3 w-full">

          {/* 1. Left: Brand Logo & Interactive Search Bar */}
          <div className="flex items-center gap-3 sm:gap-4 flex-shrink-0">
            <Link to="/" className="flex items-center gap-2 group flex-shrink-0">
              <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-gradient-to-br from-[#2F7D68] to-[#1F5C4C] flex items-center justify-center text-white shadow-md shadow-[#2F7D68]/20 group-hover:scale-105 transition-transform duration-200">
                <TrendingUp className="w-4 h-4 sm:w-5 sm:h-5 stroke-[2.5]" />
              </div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-base sm:text-xl tracking-tight text-[#252A2B] dark:text-[#F4EFE6]">
                  PSXpert
                </span>
                <span className="bg-[#2F7D68]/15 text-[#2F7D68] dark:text-[#3DA88D] text-[10px] font-bold px-1.5 py-0.5 rounded-full border border-[#2F7D68]/25">
                  +AI
                </span>
              </div>
            </Link>

            {/* Quick Search Trigger Pill */}
            <button
              onClick={() => setIsSearchOpen(true)}
              className="hidden md:flex items-center gap-2 bg-[#FFFCF6]/85 dark:bg-[#1C2022]/85 hover:bg-[#FFFCF6] text-[#77736C] hover:text-[#252A2B] dark:text-[#9E988E] dark:hover:text-[#F4EFE6] px-3.5 py-1.5 rounded-full border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 shadow-sm transition-all duration-150 text-xs w-44 lg:w-56"
            >
              <Search className="w-3.5 h-3.5 text-[#77736C]" />
              <span className="flex-1 text-left font-medium">Search PSX...</span>
              <kbd className="text-[10px] bg-[#E7E0D5]/60 dark:bg-[#252A2C] px-1.5 py-0.5 rounded font-mono border border-[#DDD5C9]/60">
                ⌘K
              </kbd>
            </button>
          </div>

          {/* 2. Center: Glass Navigation Pills */}
          <nav className="hidden lg:flex items-center gap-1.5 bg-[#FFFCF6]/65 dark:bg-[#1C2022]/65 backdrop-blur-md px-2 py-1 rounded-full border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/20 shadow-sm">
            {primaryLinks.map((item) => {
              const Icon = item.icon;
              // Precise path matching: Dashboard should NOT have green active indicator
              const isDashboard = item.path === '/dashboard' || item.path === '/';
              const isCurrentRoute = item.path === '/dashboard'
                ? (location.pathname === '/dashboard' || location.pathname === '/')
                : (location.pathname === item.path || location.pathname.startsWith(`${item.path}/`));

              // According to requirements:
              // - On Dashboard, green active indicator should disappear
              // - On other tabs (Screener, AI Analysis, Portfolio), green active indicator should appear
              const showGreenActive = isCurrentRoute && !isDashboard;
              const isDashboardActive = isCurrentRoute && isDashboard;

              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all duration-200 relative ${showGreenActive
                      ? 'bg-gradient-to-r from-[#2F7D68] to-[#1F5C4C] text-white shadow-md shadow-[#2F7D68]/25 font-bold'
                      : isDashboardActive
                        ? 'text-[#252A2B] dark:text-[#F4EFE6] font-semibold bg-[#E7E0D5]/50 dark:bg-[#252A2C]/50'
                        : 'text-[#77736C] dark:text-[#9E988E] hover:text-[#252A2B] dark:hover:text-[#F4EFE6] hover:bg-[#E7E0D5]/50 dark:hover:bg-[#252A2C]/60'
                    }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{item.name}</span>
                  {showGreenActive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-300 animate-pulse ml-0.5" />
                  )}
                </NavLink>
              );
            })}

            {/* "More" Dropdown Menu */}
            <div className="relative" ref={moreMenuRef}>
              <button
                type="button"
                onClick={() => setIsMoreMenuOpen(!isMoreMenuOpen)}
                className={`flex items-center gap-1 px-3 py-1.5 rounded-full text-xs font-semibold transition-all duration-200 ${isSecondaryActive
                      ? 'bg-gradient-to-r from-[#2F7D68] to-[#1F5C4C] text-white shadow-md shadow-[#2F7D68]/25 font-bold'
                      : 'text-[#77736C] dark:text-[#9E988E] hover:text-[#252A2B] dark:hover:text-[#F4EFE6] hover:bg-[#E7E0D5]/50 dark:hover:bg-[#252A2C]/60'
                }`}
              >
                <span>More</span>
                {isSecondaryActive && (
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-300 animate-pulse" />
                )}
                <ChevronDown className={`w-3.5 h-3.5 transition-transform duration-200 ${isMoreMenuOpen ? 'rotate-180' : ''}`} />
              </button>

              {isMoreMenuOpen && (
                <div className="absolute top-full right-0 mt-2 w-52 bg-[#FFFCF6]/95 dark:bg-[#1C2022]/95 backdrop-blur-xl rounded-2xl border border-[#DDD5C9] dark:border-[#DDD5C9]/20 shadow-xl p-1.5 z-50 animate-in fade-in zoom-in-95 duration-150">
                  {secondaryLinks.map((sub) => {
                    const SubIcon = sub.icon;
                    const isSubActive = location.pathname.startsWith(sub.path);
                    return (
                      <NavLink
                        key={sub.path}
                        to={sub.path}
                        onClick={() => setIsMoreMenuOpen(false)}
                        className={`flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium transition-colors ${isSubActive
                              ? 'bg-[#2F7D68]/15 text-[#2F7D68] dark:text-[#3DA88D] font-bold'
                              : 'text-[#252A2B] dark:text-[#F4EFE6] hover:bg-[#E7E0D5]/60 dark:hover:bg-[#252A2C]'
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <SubIcon className="w-4 h-4 text-[#77736C]" />
                          <span>{sub.name}</span>
                        </div>
                          { isSubActive && (
                            <span className="w-1.5 h-1.5 rounded-full bg-[#2F7D68] animate-pulse" />
                          )}
                        {sub.isNew && !isSubActive && (
                          <span className="bg-[#2F7D68]/15 text-[#2F7D68] text-[9px] font-bold px-1.5 py-0.5 rounded-full">
                            NEW
                          </span>
                        )}
                      </NavLink>
                    );
                  })}
                </div>
              )}
            </div>
          </nav>

          {/* 3. Right: Theme Toggle, Settings & User Pill */}
          <div className="flex items-center gap-2">
            {/* Search Button for Mobile */}
            <button
              onClick={() => setIsSearchOpen(true)}
              className="md:hidden p-2 rounded-full bg-[#FFFCF6]/80 dark:bg-[#1C2022]/80 border border-[#DDD5C9]/70 text-[#77736C]"
              aria-label="Search"
            >
              <Search className="w-4 h-4" />
            </button>

            {/* Circular Theme Toggle Button */}
            <ThemeToggle />

            {/* Settings Button */}
            <button
              onClick={() => navigate('/settings')}
              className="p-2 rounded-full bg-[#FFFCF6]/80 dark:bg-[#1C2022]/80 hover:bg-[#FFFCF6] border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/20 text-[#77736C] hover:text-[#252A2B] transition-colors shadow-sm"
              title="Settings"
            >
              <Settings className="w-4 h-4" />
            </button>

            {/* Google Authentication User Pill */}
            {isAuthenticated && user ? (
              <div className="relative" ref={userMenuRef}>
                <button
                  onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                  className="flex items-center gap-2 bg-[#FFFCF6] dark:bg-[#1C2022] hover:bg-white border border-[#2F7D68]/30 dark:border-[#2F7D68]/40 pl-1.5 pr-2.5 py-1 rounded-full shadow-sm transition-all cursor-pointer"
                  title="User Profile & Session"
                >
                  <img
                    src={user.picture}
                    alt={user.name}
                    className="w-6 h-6 rounded-full border border-[#2F7D68]/50 object-cover"
                  />
                  <span className="hidden sm:inline text-xs font-semibold text-[#252A2B] dark:text-[#F4EFE6] max-w-[90px] truncate">
                    {user.name}
                  </span>
                  <ChevronDown className="w-3 h-3 text-[#77736C]" />
                </button>

                {isUserMenuOpen && (
                  <div className="absolute top-full right-0 mt-2 w-64 bg-[#FFFCF6]/95 dark:bg-[#1C2022]/95 backdrop-blur-xl rounded-2xl border border-[#DDD5C9] dark:border-[#DDD5C9]/20 shadow-xl p-3 z-50 animate-in fade-in zoom-in-95 duration-150">
                    <div className="flex items-center gap-2.5 pb-2.5 mb-2 border-b border-[#DDD5C9]/60 dark:border-[#DDD5C9]/15">
                      <img
                        src={user.picture}
                        alt={user.name}
                        className="w-9 h-9 rounded-full border border-[#2F7D68] object-cover"
                      />
                      <div className="overflow-hidden">
                        <div className="text-xs font-bold text-[#252A2B] dark:text-[#F4EFE6] truncate">
                          {user.name}
                        </div>
                        <div className="text-[11px] text-[#77736C] truncate">{user.email}</div>
                      </div>
                    </div>

                    <div className="space-y-1 text-xs">
                      <div className="px-2 py-1 rounded-lg bg-[#2F7D68]/10 text-[#2F7D68] dark:text-[#3DA88D] text-[10px] font-mono break-all mb-2">
                        Token: {token?.slice(0, 22)}...
                      </div>
                      <button
                        onClick={() => {
                          setIsUserMenuOpen(false);
                          navigate('/settings');
                        }}
                        className="w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-left hover:bg-[#E7E0D5]/50 dark:hover:bg-[#252A2C] text-[#252A2B] dark:text-[#F4EFE6]"
                      >
                        <Settings className="w-4 h-4 text-[#77736C]" />
                        <span>Platform Settings</span>
                      </button>
                      <button
                        onClick={() => {
                          logout();
                          setIsUserMenuOpen(false);
                          navigate('/welcome');
                        }}
                        className="w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-left hover:bg-rose-500/10 text-rose-600 dark:text-rose-400 font-semibold cursor-pointer"
                      >
                        <LogOut className="w-4 h-4" />
                        <span>Sign Out</span>
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <button
                onClick={loginWithGoogle}
                className="flex items-center gap-1.5 bg-gradient-to-r from-[#2F7D68] to-[#236353] hover:from-[#236353] hover:to-[#1a4d40] text-white text-xs font-semibold px-3.5 py-1.5 rounded-full shadow-md shadow-[#2F7D68]/20 transition-all cursor-pointer select-none leading-none"
                title="Sign In with Google"
              >
                {/* Google "G" clean icon */}
                <svg className="w-3.5 h-3.5 flex-shrink-0" viewBox="0 0 24 24">
                  <path
                    fill="currentColor"
                    d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                  />
                  <path
                    fill="currentColor"
                    d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                  />
                  <path
                    fill="currentColor"
                    d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                  />
                  <path
                    fill="currentColor"
                    d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                  />
                </svg>
                <span className="hidden sm:inline font-semibold tracking-normal antialiased">Sign In</span>
              </button>
            )}

            {/* Mobile Drawer Trigger */}
            <button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="lg:hidden p-2 rounded-xl bg-[#FFFCF6]/80 dark:bg-[#1C2022]/80 border border-[#DDD5C9]/70 text-[#252A2B] dark:text-[#F4EFE6]"
              aria-label="Toggle Navigation Menu"
            >
              {isMobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Slide-down Navigation Menu */}
        {isMobileMenuOpen && (
          <div className="lg:hidden border-t border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 bg-[#FFFCF6]/95 dark:bg-[#1C2022]/95 backdrop-blur-xl px-4 py-3 space-y-1">
            {allNavLinks.map((item) => {
              const Icon = item.icon;
              const isDashboard = item.path === '/dashboard' || item.path === '/';
              const isCurrentRoute = item.path === '/dashboard'
                ? (location.pathname === '/dashboard' || location.pathname === '/')
                : (location.pathname === item.path || location.pathname.startsWith(`${item.path}/`));

              const showGreenActive = isCurrentRoute && !isDashboard;
              const isDashboardActive = isCurrentRoute && isDashboard;

              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  onClick={() => setIsMobileMenuOpen(false)}
                  className={`flex items-center justify-between px-3 py-2 rounded-xl text-sm font-medium transition-all duration-200 ${
                    showGreenActive
                      ? 'bg-gradient-to-r from-[#2F7D68] to-[#1F5C4C] text-white font-bold shadow-sm'
                      : isDashboardActive
                      ? 'text-[#252A2B] dark:text-[#F4EFE6] font-semibold bg-[#E7E0D5]/50 dark:bg-[#252A2C]/50'
                      : 'text-[#252A2B] dark:text-[#F4EFE6] hover:bg-[#E7E0D5]/50'
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    <span>{item.name}</span>
                  </div>
                  {showGreenActive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-300 animate-pulse" />
                  )}
                  {item.isNew && !showGreenActive && (
                    <span className="bg-[#2F7D68]/15 text-[#2F7D68] text-[10px] font-bold px-1.5 py-0.5 rounded-full">
                      AI
                    </span>
                  )}
                </NavLink>
              );
            })}
          </div>
        )}
      </header>

      {/* Global Search Modal */}
      <GlobalSearchModal
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
      />
    </>
  );
};
