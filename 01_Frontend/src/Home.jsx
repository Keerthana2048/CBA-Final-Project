import { useEffect, useState } from 'react';
import { api } from './api';
import { Plus, Calendar, Users, Trophy, AlertCircle, CheckCircle2, Sparkles, Flame, Shield } from 'lucide-react';

export default function Home({ user, onAuthSuccess }) {
  const [authMode, setAuthMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '', invite_code: '' });
  const [authError, setAuthError] = useState('');

  const today = new Date().toISOString().split('T')[0];

  const [tournaments, setTournaments] = useState([]);
  const [selectedTournament, setSelectedTournament] = useState(null);
  const [teams, setTeams] = useState([]);
  const [newTournament, setNewTournament] = useState({
    name: '',
    sport: 'cricket',
    season: '2026',
    start_date: today,
  });
  const [teamName, setTeamName] = useState('');
  const [statusMsg, setStatusMsg] = useState({ type: '', text: '' });

  const loadTournaments = async () => {
    try {
      const data = await api.listTournaments();
      setTournaments(Array.isArray(data) ? data : data.tournaments || []);
    } catch (err) {
      console.error(err);
    }
  };

  const loadTeams = async (tId) => {
    if (!tId) return;
    try {
      const data = await api.listTeams(tId);
      setTeams(Array.isArray(data) ? data : data.teams || []);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    if (user) loadTournaments();
  }, [user]);

  useEffect(() => {
    if (selectedTournament) {
      loadTeams(selectedTournament.id || selectedTournament._id);
    } else {
      setTeams([]);
    }
  }, [selectedTournament]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError('');
    try {
      if (authMode === 'login') {
        const res = await api.login({ email: authForm.email, password: authForm.password });
        const token = res.access_token || res.token;
        if (!token) throw new Error('No token returned from /api/auth/login');
        onAuthSuccess(token, res.user || { email: authForm.email, role: res.role || 'member' });
      } else {
        const hasInviteCode = authForm.invite_code.trim().length > 0;
        const payload = {
          name: authForm.name,
          email: authForm.email,
          password: authForm.password,
          role: hasInviteCode ? 'organizer' : 'player',
        };
        if (hasInviteCode) {
          payload.invite_code = authForm.invite_code.trim();
        }
        await api.register(payload);
        setAuthMode('login');
        setStatusMsg({ type: 'success', text: 'Registered! Please sign in with your credentials.' });
      }
    } catch (err) {
      setAuthError(err.message);
    }
  };

  const handleCreateTournament = async (e) => {
    e.preventDefault();
    setStatusMsg({ type: '', text: '' });
    try {
      await api.createTournament(newTournament);
      setNewTournament({ name: '', sport: 'cricket', season: '2026', start_date: today });
      setStatusMsg({ type: 'success', text: 'Tournament created!' });
      loadTournaments();
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.message });
    }
  };

  const handleAddTeam = async (e) => {
    e.preventDefault();
    if (!selectedTournament || !teamName.trim()) return;
    try {
      const tId = selectedTournament.id || selectedTournament._id;
      await api.createTeam({
        name: teamName.trim(),
        tournament_id: tId,
      });
      setTeamName('');
      setStatusMsg({ type: 'success', text: 'Team added to tournament!' });
      loadTeams(tId);
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.message });
    }
  };

  const handleApproveTeam = async (teamId) => {
    try {
      await api.approveTeam(teamId);
      setStatusMsg({ type: 'success', text: 'Team approved!' });
      loadTeams(selectedTournament.id || selectedTournament._id);
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.message });
    }
  };

  const handleGenerateFixtures = async (tId) => {
    try {
      await api.generateFixtures(tId);
      setStatusMsg({ type: 'success', text: 'Round-robin fixtures generated!' });
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.message });
    }
  };

  if (!user) {
    return (
      <div className="glass-card animate-fade-in mx-auto mt-10 max-w-md rounded-3xl p-7">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-400 to-sky-500 text-slate-950 shadow-lg shadow-emerald-500/30">
            <Trophy className="h-8 w-8" />
          </div>
          <h1 className="text-2xl font-extrabold text-white">
            SportSphere <span className="bg-gradient-to-r from-emerald-400 to-sky-400 bg-clip-text text-transparent">AI</span>
          </h1>
          <p className="mt-1 text-sm text-slate-400">Sign in to manage tournaments, predictions & analytics</p>
        </div>

        <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-950/80 p-1">
          {['login', 'register'].map((mode) => (
            <button
              key={mode}
              onClick={() => { setAuthMode(mode); setAuthError(''); }}
              className={`rounded-lg py-2 text-sm font-semibold capitalize transition ${
                authMode === mode
                  ? 'bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 shadow'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              {mode}
            </button>
          ))}
        </div>

        {authError && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {authError}
          </div>
        )}

        <form onSubmit={handleAuthSubmit} className="space-y-3">
          {authMode === 'register' && (
            <input
              type="text"
              placeholder="Full Name"
              required
              value={authForm.name}
              onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
              className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white outline-none focus:border-emerald-400"
            />
          )}
          <input
            type="email"
            placeholder="Email address"
            required
            value={authForm.email}
            onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white outline-none focus:border-emerald-400"
          />
          <input
            type="password"
            placeholder="Password"
            required
            value={authForm.password}
            onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white outline-none focus:border-emerald-400"
          />
          {authMode === 'register' && (
            <input
              type="text"
              placeholder="Organizer Invite Code (optional)"
              value={authForm.invite_code}
              onChange={(e) => setAuthForm({ ...authForm, invite_code: e.target.value })}
              className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white outline-none focus:border-emerald-400"
            />
          )}
          <button
            type="submit"
            className="btn-glow-emerald w-full rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 py-2.5 text-sm font-bold text-slate-950 transition"
          >
            {authMode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="animate-fade-in space-y-6">
      <div className="relative overflow-hidden rounded-3xl border border-emerald-500/25 bg-gradient-to-r from-emerald-950/80 via-slate-900/90 to-sky-950/80 p-7 shadow-2xl">
        <div className="relative z-10 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" /> Multi-Sport AI Platform
            </span>
            <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-white">
              Tournament Dashboard
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-300">
              Create Cricket & Football tournaments, register teams, generate round-robin fixtures, and track live standings.
            </p>
          </div>
          <div className="flex gap-3">
            <div className="rounded-2xl border border-white/10 bg-slate-950/60 px-4 py-3 text-center backdrop-blur">
              <p className="text-2xl font-extrabold text-emerald-400">{tournaments.length}</p>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Tournaments</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-slate-950/60 px-4 py-3 text-center backdrop-blur">
              <p className="text-2xl font-extrabold text-sky-400">2</p>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Sports Live</p>
            </div>
          </div>
        </div>
      </div>

      {statusMsg.text && (
        <div
          className={`flex items-center gap-2 rounded-xl border p-3.5 text-sm font-medium ${
            statusMsg.type === 'error'
              ? 'border-red-500/40 bg-red-500/10 text-red-300'
              : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
          }`}
        >
          {statusMsg.type === 'error' ? <AlertCircle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
          {statusMsg.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={handleCreateTournament} className="glass-card space-y-3.5 rounded-2xl p-5">
          <h2 className="flex items-center gap-2 text-base font-bold text-white">
            <Plus className="h-4 w-4 text-emerald-400" /> New Tournament
          </h2>
          <input
            type="text"
            placeholder="Tournament Name"
            required
            value={newTournament.name}
            onChange={(e) => setNewTournament({ ...newTournament, name: e.target.value })}
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
          />
          <select
            value={newTournament.sport}
            onChange={(e) => setNewTournament({ ...newTournament, sport: e.target.value })}
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
          >
            <option value="cricket">Cricket</option>
            <option value="football">Football</option>
          </select>
          <input
            type="text"
            placeholder="Season (e.g. 2026)"
            value={newTournament.season}
            onChange={(e) => setNewTournament({ ...newTournament, season: e.target.value })}
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
          />
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">Start Date</label>
            <input
              type="date"
              required
              value={newTournament.start_date}
              onChange={(e) => setNewTournament({ ...newTournament, start_date: e.target.value })}
              className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
            />
          </div>
          <button
            type="submit"
            className="btn-glow-emerald w-full rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 py-2.5 text-sm font-bold text-slate-950 transition"
          >
            Create Tournament
          </button>
        </form>

        <div className="glass-card space-y-4 rounded-2xl p-5 lg:col-span-2">
          <h2 className="flex items-center gap-2 text-base font-bold text-white">
            <Trophy className="h-4 w-4 text-emerald-400" /> Active Tournaments ({tournaments.length})
          </h2>

          {tournaments.length === 0 ? (
            <p className="text-sm text-slate-400">No tournaments yet. Create one on the left to get started.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {tournaments.map((t) => {
                const id = t.id || t._id;
                const isSelected = (selectedTournament?.id || selectedTournament?._id) === id;
                const isCricket = t.sport === 'cricket';
                return (
                  <div
                    key={id}
                    onClick={() => setSelectedTournament(t)}
                    className={`cursor-pointer rounded-2xl border p-4 transition-all duration-200 ${
                      isSelected
                        ? isCricket
                          ? 'border-amber-400 bg-amber-500/15 shadow-lg shadow-amber-500/10'
                          : 'border-sky-400 bg-sky-500/15 shadow-lg shadow-sky-500/10'
                        : 'border-slate-800 bg-slate-950/75 hover:border-slate-600'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-bold text-white">{t.name}</p>
                        <p className={`mt-1 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold uppercase tracking-wider ${
                          isCricket ? 'bg-amber-500/20 text-amber-300' : 'bg-sky-500/20 text-sky-300'
                        }`}>
                          {isCricket ? <Flame className="h-3 w-3" /> : <Shield className="h-3 w-3" />}
                          {t.sport} {t.start_date ? `• ${t.start_date}` : ''}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); handleGenerateFixtures(id); }}
                        className="flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-slate-200 transition hover:border-emerald-400 hover:text-emerald-300"
                      >
                        <Calendar className="h-3 w-3" /> Fixtures
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {selectedTournament && (
            <div className="mt-4 space-y-3 border-t border-slate-800/80 pt-4">
              <form onSubmit={handleAddTeam} className="flex gap-2">
                <input
                  type="text"
                  placeholder={`Add team to "${selectedTournament.name}"...`}
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value)}
                  className="flex-1 rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
                />
                <button
                  type="submit"
                  className="flex items-center gap-1.5 rounded-xl bg-slate-800 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700"
                >
                  <Users className="h-4 w-4 text-emerald-400" /> Add Team
                </button>
              </form>

              {teams.length > 0 && (
                <div className="space-y-2">
                  {teams.map((team) => {
                    const tid = team.id || team._id;
                    const isApproved = team.status === 'approved' || team.approved === true;
                    return (
                      <div
                        key={tid}
                        className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/75 px-3.5 py-2.5 text-sm"
                      >
                        <span className="font-medium text-slate-100">{team.name}</span>
                        {isApproved ? (
                          <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-bold text-emerald-300">Approved</span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleApproveTeam(tid)}
                            className="rounded-lg bg-emerald-500 px-2.5 py-1 text-xs font-bold text-slate-950 hover:bg-emerald-400"
                          >
                            Approve
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}