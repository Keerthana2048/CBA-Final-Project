import { useState } from 'react';
import { api } from './api';
import { Shield, Sparkles, AlertCircle, Save } from 'lucide-react';

export default function Football({ user }) {
  const [teamA, setTeamA] = useState('Arsenal');
  const [teamB, setTeamB] = useState('Chelsea');
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [matchId, setMatchId] = useState('');
  const [goalsA, setGoalsA] = useState(2);
  const [goalsB, setGoalsB] = useState(1);
  const [scoreMsg, setScoreMsg] = useState('');

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setPrediction(null);
    try {
      const res = await api.predictMatch({
        sport: 'football',
        team_a: teamA,
        team_b: teamB,
      });
      setPrediction(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateScore = async (e) => {
    e.preventDefault();
    setScoreMsg('');
    try {
      await api.updateMatch(matchId.trim(), {
        status: 'completed',
        scorecard: { team_a_goals: Number(goalsA), team_b_goals: Number(goalsB) },
      });
      setScoreMsg('Football score updated successfully!');
    } catch (err) {
      setScoreMsg(`Error: ${err.message}`);
    }
  };

  if (!user) {
    return <p className="text-sm text-slate-400">Please sign in on the Home page to use Football AI predictions.</p>;
  }

  return (
    <div className="animate-fade-in space-y-6">
      <div className="flex items-center gap-3.5 rounded-3xl border border-sky-500/25 bg-gradient-to-r from-sky-950/70 via-slate-900/90 to-indigo-950/60 p-6 shadow-xl">
        <div className="rounded-2xl bg-gradient-to-br from-sky-400 to-indigo-500 p-3 text-slate-950 shadow-lg shadow-sky-500/30">
          <Shield className="h-6 w-6" />
        </div>
        <div>
          <h1 className="text-2xl font-extrabold text-white">Football Hub & AI Predictor</h1>
          <p className="text-sm text-sky-200/80">End-to-end winner & goals prediction powered by your ML container</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handlePredict} className="glass-card glass-card-sky space-y-4 rounded-2xl p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-white">
            <Sparkles className="h-4 w-4 text-sky-400" /> Predict Football Match
          </h2>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Home Team</label>
              <input
                value={teamA}
                onChange={(e) => setTeamA(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-sky-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Away Team</label>
              <input
                value={teamB}
                onChange={(e) => setTeamB(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-sky-400"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn-glow-sky w-full rounded-xl bg-gradient-to-r from-sky-500 to-indigo-400 py-2.5 text-sm font-bold text-slate-950 transition disabled:opacity-50"
          >
            {loading ? 'Running Football ML Model...' : 'Predict Winner & Goals'}
          </button>

          {error && (
            <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
              <AlertCircle className="h-4 w-4 shrink-0" /> {error}
            </div>
          )}

          {prediction && (
            <div className="space-y-3">
              {prediction.predicted_result && (
                <div className="flex items-center justify-between rounded-xl border border-sky-400/30 bg-sky-500/10 p-4">
                  <div>
                    <p className="text-[11px] font-bold uppercase tracking-wider text-sky-300">Predicted Result</p>
                    <p className="text-lg font-extrabold text-white">{prediction.predicted_result}</p>
                  </div>
                  {prediction.expected_total_goals !== undefined && (
                    <div className="text-right">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Expected Goals</p>
                      <p className="text-lg font-extrabold text-sky-400">{prediction.expected_total_goals}</p>
                    </div>
                  )}
                </div>
              )}
              <pre className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950/90 p-4 text-xs text-sky-300">
                {JSON.stringify(prediction, null, 2)}
              </pre>
            </div>
          )}
        </form>

        <form onSubmit={handleUpdateScore} className="glass-card space-y-4 rounded-2xl p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-white">
            <Save className="h-4 w-4 text-emerald-400" /> Update Football Score
          </h2>

          <input
            placeholder="Match ID"
            value={matchId}
            onChange={(e) => setMatchId(e.target.value)}
            required
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
          />

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Team A Goals</label>
              <input
                type="number"
                min="0"
                value={goalsA}
                onChange={(e) => setGoalsA(e.target.value)}
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Team B Goals</label>
              <input
                type="number"
                min="0"
                value={goalsB}
                onChange={(e) => setGoalsB(e.target.value)}
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
              />
            </div>
          </div>

          <button
            type="submit"
            className="btn-glow-emerald w-full rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 py-2.5 text-sm font-bold text-slate-950 transition"
          >
            Save Score
          </button>
          {scoreMsg && <p className="text-xs font-medium text-emerald-400">{scoreMsg}</p>}
        </form>
      </div>
    </div>
  );
}