import { useState } from 'react';
import { api } from './api';
import { Flame, Sparkles, AlertCircle, Save, Trophy } from 'lucide-react';

export default function Cricket({ user }) {
  const [teamA, setTeamA] = useState('Royal Challengers Bangalore');
  const [teamB, setTeamB] = useState('Mumbai Indians');
  const [venue, setVenue] = useState('M Chinnaswamy Stadium');
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [matchId, setMatchId] = useState('');
  const [scorecard, setScorecard] = useState({
    team_a: { runs: 160, wickets: 5, overs: 19.3 },
    team_b: { runs: 154, wickets: 7, overs: 20.0 },
  });
  const [scoreMsg, setScoreMsg] = useState('');

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setPrediction(null);
    try {
      const res = await api.predictMatch({
        sport: 'cricket',
        team_a: teamA,
        team_b: teamB,
        venue,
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
        scorecard,
      });
      setScoreMsg('Scorecard updated successfully!');
    } catch (err) {
      setScoreMsg(`Error: ${err.message}`);
    }
  };

  if (!user) {
    return <p className="text-sm text-slate-400">Please sign in on the Home page to use Cricket AI predictions.</p>;
  }

  return (
    <div className="animate-fade-in space-y-6">
      <div className="flex items-center gap-3.5 rounded-3xl border border-amber-500/25 bg-gradient-to-r from-amber-950/60 via-slate-900/90 to-orange-950/50 p-6 shadow-xl">
        <div className="rounded-2xl bg-gradient-to-br from-amber-400 to-orange-500 p-3 text-slate-950 shadow-lg shadow-amber-500/30">
          <Flame className="h-6 w-6" />
        </div>
        <div>
          <h1 className="text-2xl font-extrabold text-white">Cricket Hub & AI Predictor</h1>
          <p className="text-sm text-amber-200/80">IPL score & winner predictions plus live scorecard updates (e.g. 19.3 overs)</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handlePredict} className="glass-card glass-card-amber space-y-4 rounded-2xl p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-white">
            <Sparkles className="h-4 w-4 text-amber-400" /> Predict Match Outcome
          </h2>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Team A</label>
              <input
                value={teamA}
                onChange={(e) => setTeamA(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-amber-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Team B</label>
              <input
                value={teamB}
                onChange={(e) => setTeamB(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-amber-400"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">Venue</label>
            <input
              value={venue}
              onChange={(e) => setVenue(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-amber-400"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn-glow-amber w-full rounded-xl bg-gradient-to-r from-amber-500 to-orange-400 py-2.5 text-sm font-bold text-slate-950 transition disabled:opacity-50"
          >
            {loading ? 'Running Cricket ML Model...' : 'Predict Winner & Score'}
          </button>

          {error && (
            <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
              <AlertCircle className="h-4 w-4 shrink-0" /> {error}
            </div>
          )}

          {prediction && (
            <div className="space-y-3">
              {prediction.predicted_winner && (
                <div className="flex items-center justify-between rounded-xl border border-amber-400/30 bg-amber-500/10 p-4">
                  <div>
                    <p className="text-[11px] font-bold uppercase tracking-wider text-amber-300">Predicted Winner</p>
                    <p className="text-lg font-extrabold text-white">{prediction.predicted_winner}</p>
                  </div>
                  {prediction.expected_first_innings_runs !== undefined && (
                    <div className="text-right">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Expected Score</p>
                      <p className="text-lg font-extrabold text-amber-400">{prediction.expected_first_innings_runs}</p>
                    </div>
                  )}
                </div>
              )}
              <pre className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950/90 p-4 text-xs text-emerald-300">
                {JSON.stringify(prediction, null, 2)}
              </pre>
            </div>
          )}
        </form>

        <form onSubmit={handleUpdateScore} className="glass-card space-y-4 rounded-2xl p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-white">
            <Save className="h-4 w-4 text-emerald-400" /> Update Match Scorecard
          </h2>

          <input
            placeholder="Match ID"
            value={matchId}
            onChange={(e) => setMatchId(e.target.value)}
            required
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 px-3.5 py-2 text-sm text-white outline-none focus:border-emerald-400"
          />

          {['team_a', 'team_b'].map((key) => (
            <div key={key} className="rounded-xl border border-slate-800 bg-slate-950/80 p-3.5">
              <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase text-amber-300">
                <Trophy className="h-3.5 w-3.5" /> {key.replace('_', ' ')}
              </p>
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="number"
                  placeholder="Runs"
                  value={scorecard[key].runs}
                  onChange={(e) =>
                    setScorecard({
                      ...scorecard,
                      [key]: { ...scorecard[key], runs: Number(e.target.value) },
                    })
                  }
                  className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white outline-none focus:border-emerald-400"
                />
                <input
                  type="number"
                  placeholder="Wickets"
                  value={scorecard[key].wickets}
                  onChange={(e) =>
                    setScorecard({
                      ...scorecard,
                      [key]: { ...scorecard[key], wickets: Number(e.target.value) },
                    })
                  }
                  className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white outline-none focus:border-emerald-400"
                />
                <input
                  type="number"
                  step="0.1"
                  placeholder="Overs"
                  value={scorecard[key].overs}
                  onChange={(e) =>
                    setScorecard({
                      ...scorecard,
                      [key]: { ...scorecard[key], overs: Number(e.target.value) },
                    })
                  }
                  className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white outline-none focus:border-emerald-400"
                />
              </div>
            </div>
          ))}

          <button
            type="submit"
            className="btn-glow-emerald w-full rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 py-2.5 text-sm font-bold text-slate-950 transition"
          >
            Save Scorecard
          </button>

          {scoreMsg && <p className="text-xs font-medium text-emerald-400">{scoreMsg}</p>}
        </form>
      </div>
    </div>
  );
}