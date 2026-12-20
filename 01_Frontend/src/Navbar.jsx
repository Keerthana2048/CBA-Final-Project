import { Link, useLocation } from 'react-router-dom';
import { Trophy, BarChart3, MessageSquare, LogOut, Flame, Shield } from 'lucide-react';

export default function Navbar({ user, onLogout }) {
  const { pathname } = useLocation();

  const navItems = [
    { to: '/', label: 'Home', icon: Trophy, activeClass: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' },
    { to: '/cricket', label: 'Cricket', icon: Flame, activeClass: 'bg-amber-500/20 text-amber-300 border border-amber-500/40' },
    { to: '/football', label: 'Football', icon: Shield, activeClass: 'bg-sky-500/20 text-sky-300 border border-sky-500/40' },
    { to: '/analytics', label: 'Analytics', icon: BarChart3, activeClass: 'bg-teal-500/20 text-teal-300 border border-teal-500/40' },
    { to: '/chat', label: 'AI Analyst', icon: MessageSquare, activeClass: 'bg-violet-500/20 text-violet-300 border border-violet-500/40' },
  ];

  return (
    <header className="sticky top-0 z-50 border-b border-slate-800/80 bg-slate-950/75 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5 text-lg font-extrabold tracking-tight text-white">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 to-sky-500 text-slate-950 shadow-lg shadow-emerald-500/25">
            <Trophy className="h-5 w-5" />
          </span>
          <span>
            SportSphere <span className="bg-gradient-to-r from-emerald-400 to-sky-400 bg-clip-text text-transparent">AI</span>
          </span>
        </Link>

        <nav className="flex items-center gap-1 sm:gap-2">
          {navItems.map(({ to, label, icon: Icon, activeClass }) => {
            const active = pathname === to;
            return (
              <Link
                key={to}
                to={to}
                className={`flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold transition-all duration-200 ${
                  active
                    ? activeClass
                    : 'border border-transparent text-slate-300 hover:bg-slate-800/70 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="hidden sm:inline">{label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-3">
          {user && (
            <>
              <div className="hidden text-right sm:block">
                <p className="text-xs font-semibold text-white">{user.name || user.email}</p>
                <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">{user.role || 'member'}</p>
              </div>
              <button
                onClick={onLogout}
                title="Sign out"
                className="flex items-center gap-1.5 rounded-xl border border-slate-700/80 bg-slate-900/60 px-3 py-1.5 text-xs font-semibold text-slate-300 transition hover:border-red-500/50 hover:bg-red-500/15 hover:text-red-300"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Logout</span>
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}