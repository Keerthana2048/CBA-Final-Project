import { useEffect, useState } from 'react';
import { api } from './api';
import { BarChart3, Upload, Database, RefreshCw } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';

export default function Analytics({ user }) {
  const [tournaments, setTournaments] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [pointsTable, setPointsTable] = useState([]);
  const [winRates, setWinRates] = useState([]);
  const [warehouseSummary, setWarehouseSummary] = useState(null);

  const [csvSport, setCsvSport] = useState('cricket');
  const [csvFile, setCsvFile] = useState(null);
  const [uploadMsg, setUploadMsg] = useState('');

  useEffect(() => {
    if (!user) return;
    api.listTournaments().then((data) => {
      const list = Array.isArray(data) ? data : data.tournaments || [];
      setTournaments(list);
      if (list.length > 0) setSelectedId(list[0].id || list[0]._id);
    });
    api.getWarehouseSummary().then(setWarehouseSummary).catch(() => {});
  }, [user]);

  const loadAnalytics = async (tId) => {
    if (!tId) return;
    try {
      const [pt, wr] = await Promise.all([
        api.getPointsTable(tId),
        api.getTeamWinRates(tId),
      ]);
      setPointsTable(Array.isArray(pt) ? pt : pt.standings || pt.table || []);
      setWinRates(Array.isArray(wr) ? wr : wr.win_rates || wr.teams || []);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    if (selectedId) loadAnalytics(selectedId);
  }, [selectedId]);

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setUploadMsg('Uploading...');
    try {
      const res = await api.uploadCsv(csvSport, csvFile);
      setUploadMsg(`Uploaded successfully! ${JSON.stringify(res)}`);
      api.getWarehouseSummary().then(setWarehouseSummary).catch(() => {});
    } catch (err) {
      setUploadMsg(`Error: ${err.message}`);
    }
  };

  if (!user) {
    return <p className="text-sm text-slate-400">Please sign in on the Home page to view Analytics.</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-emerald-500/20 p-2.5 text-emerald-400">
            <BarChart3 className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">Analytics & Data Warehouse</h1>
            <p className="text-sm text-slate-400">Standings, team win rates, and CSV dataset ingestion</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
          >
            {tournaments.map((t) => (
              <option key={t.id || t._id} value={t.id || t._id}>
                {t.name} ({t.sport})
              </option>
            ))}
          </select>
          <button
            onClick={() => loadAnalytics(selectedId)}
            className="rounded-lg border border-slate-700 bg-slate-900 p-2 text-slate-300 hover:text-emerald-400"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-4 text-base font-semibold text-white">Points Table</h2>
          {pointsTable.length === 0 ? (
            <p className="text-sm text-slate-400">No standings data yet for this tournament.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="py-2">Team</th>
                    <th className="py-2">P</th>
                    <th className="py-2">W</th>
                    <th className="py-2">L</th>
                    <th className="py-2 text-emerald-400">Pts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {pointsTable.map((row, idx) => (
                    <tr key={idx} className="text-slate-200">
                      <td className="py-2 font-medium">{row.team_name || row.team || row.name}</td>
                      <td className="py-2">{row.played ?? row.matches ?? 0}</td>
                      <td className="py-2">{row.won ?? row.wins ?? 0}</td>
                      <td className="py-2">{row.lost ?? row.losses ?? 0}</td>
                      <td className="py-2 font-bold text-emerald-400">{row.points ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-4 text-base font-semibold text-white">Team Win Rates (%)</h2>
          {winRates.length === 0 ? (
            <p className="text-sm text-slate-400">No win rate data available yet.</p>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={winRates}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="team" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: 8 }}
                  />
                  <Bar dataKey="win_rate" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleCsvUpload} className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="flex items-center gap-2 text-base font-semibold text-white">
            <Upload className="h-4 w-4 text-emerald-400" /> Upload Dataset CSV (Organizer)
          </h2>
          <div className="flex gap-2">
            <select
              value={csvSport}
              onChange={(e) => setCsvSport(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="cricket">Cricket</option>
              <option value="football">Football</option>
            </select>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-300"
            />
          </div>
          <button
            type="submit"
            disabled={!csvFile}
            className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
          >
            Upload to Backend & Warehouse
          </button>
          {uploadMsg && <p className="break-all text-xs text-emerald-400">{uploadMsg}</p>}
        </form>

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
            <Database className="h-4 w-4 text-sky-400" /> SQL Warehouse Summary
          </h2>
          {warehouseSummary ? (
            <pre className="max-h-48 overflow-auto rounded-xl border border-slate-800 bg-slate-950 p-3 text-xs text-sky-300">
              {JSON.stringify(warehouseSummary, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-slate-400">Upload a CSV or run ETL to populate warehouse metrics.</p>
          )}
        </div>
      </div>
    </div>
  );
}
