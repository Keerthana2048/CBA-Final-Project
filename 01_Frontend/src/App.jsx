import { useEffect, useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { api, getToken, setToken } from './api';
import Navbar from './Navbar';
import Home from './Home';
import Cricket from './Cricket';
import Football from './Football';
import Analytics from './Analytics';
import ChatBox from './ChatBox';

export default function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setAuthLoading(false);
      return;
    }
    api.me()
      .then((data) => setUser(data))
      .catch(() => {
        setToken(null);
        setUser(null);
      })
      .finally(() => setAuthLoading(false));
  }, []);

  const handleAuthSuccess = (token, userData) => {
    setToken(token);
    setUser(userData);
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
  };

  if (authLoading) {
    return (
      <div className="sports-canvas flex min-h-screen items-center justify-center text-slate-200">
        <div className="glass-card rounded-2xl px-6 py-4 text-sm font-medium tracking-wide">
          Loading SportSphere <span className="text-emerald-400">AI</span>...
        </div>
      </div>
    );
  }

  return (
    <div className="sports-canvas min-h-screen text-slate-100">
      <Navbar user={user} onLogout={handleLogout} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <Routes>
          <Route
            path="/"
            element={<Home user={user} onAuthSuccess={handleAuthSuccess} />}
          />
          <Route path="/cricket" element={<Cricket user={user} />} />
          <Route path="/football" element={<Football user={user} />} />
          <Route path="/analytics" element={<Analytics user={user} />} />
          <Route path="/chat" element={<ChatBox user={user} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}