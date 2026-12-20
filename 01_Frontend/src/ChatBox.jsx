import { useEffect, useState } from 'react';
import { api } from './api';
import { MessageSquare, Send, FileText, Download } from 'lucide-react';

export default function ChatBox({ user }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! Select a tournament above and ask me anything about standings or match analytics. (Without LLM_API_KEY, I return grounded data-only answers.)',
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [reports, setReports] = useState([]);
  const [tournaments, setTournaments] = useState([]);
  const [selectedTournamentId, setSelectedTournamentId] = useState('');

  useEffect(() => {
    if (!user) return;
    api.listTournaments()
      .then((data) => {
        const list = Array.isArray(data) ? data : data.tournaments || [];
        setTournaments(list);
        if (list.length > 0) {
          setSelectedTournamentId(list[0].id || list[0]._id);
        }
      })
      .catch(() => {});

    api.listReports()
      .then((data) => setReports(Array.isArray(data) ? data : data.reports || []))
      .catch(() => {});
  }, [user]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    if (!selectedTournamentId) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Please create or select a tournament first so I can answer questions about it.' },
      ]);
      return;
    }

    const question = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: question }]);
    setLoading(true);
    try {
      const res = await api.chat({
        tournament_id: selectedTournamentId,
        message: question,
        question,
      });
      const reply = res.answer || res.response || res.reply || JSON.stringify(res, null, 2);
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', text: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  if (!user) {
    return <p className="text-sm text-slate-400">Please sign in on the Home page to chat with the AI Analyst.</p>;
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="flex h-[75vh] flex-col rounded-2xl border border-slate-800 bg-slate-900 lg:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <MessageSquare className="h-5 w-5 text-emerald-400" />
            <h1 className="text-base font-semibold text-white">Grounded AI Match Analyst</h1>
          </div>
          <select
            value={selectedTournamentId}
            onChange={(e) => setSelectedTournamentId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
          >
            {tournaments.length === 0 ? (
              <option value="">No tournaments available</option>
            ) : (
              tournaments.map((t) => (
                <option key={t.id || t._id} value={t.id || t._id}>
                  {t.name} ({t.sport})
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                m.role === 'user'
                  ? 'ml-auto bg-emerald-500 text-slate-950 font-medium'
                  : 'bg-slate-950 text-slate-200 border border-slate-800'
              }`}
            >
              {m.text}
            </div>
          ))}
          {loading && <p className="text-xs text-slate-400">Thinking...</p>}
        </div>

        <form onSubmit={handleSend} className="flex gap-2 border-t border-slate-800 p-4">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about win rates, top teams, or match insights..."
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
          />
          <button
            type="submit"
            disabled={loading}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
          >
            <Send className="h-4 w-4" /> Send
          </button>
        </form>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
        <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
          <FileText className="h-4 w-4 text-sky-400" /> Generated Reports
        </h2>
        {reports.length === 0 ? (
          <p className="text-sm text-slate-400">No saved reports yet.</p>
        ) : (
          <ul className="space-y-2">
            {reports.map((r) => {
              const id = r.id || r._id;
              return (
                <li
                  key={id}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950 p-3 text-xs"
                >
                  <span className="truncate text-slate-200">{r.title || `Report ${id}`}</span>
                  <a
                    href={api.downloadReportUrl(id)}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-2 flex items-center gap-1 text-emerald-400 hover:underline"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </a>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}