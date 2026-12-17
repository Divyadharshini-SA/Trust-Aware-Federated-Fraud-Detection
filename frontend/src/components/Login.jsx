import React, { useState } from 'react';
import { api } from '../services/api';
import { ShieldAlert, Key, User, AlertCircle, RefreshCw } from 'lucide-react';
import { GlassCard } from './ui/GlassCard';

export const Login = ({ onLoginSuccess }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await api.login(username, password);
      onLoginSuccess();
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid username or password credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-[#060D1A] flex items-center justify-center p-4 relative overflow-hidden font-sans">
      
      {/* Background Neon Glows */}
      <div className="absolute top-1/4 left-1/4 w-80 h-80 rounded-full bg-cyber-purple/10 blur-[120px] pointer-events-none"></div>
      <div className="absolute bottom-1/4 right-1/4 w-80 h-80 rounded-full bg-cyber-cyan/10 blur-[120px] pointer-events-none"></div>

      <div className="w-full max-w-md relative z-10">
        
        {/* Logo Section */}
        <div className="text-center mb-8">
          <div className="bg-[#00D4FF]/10 p-3 rounded-2xl text-[#00D4FF] border border-[#00D4FF]/20 shadow-[0_0_20px_rgba(0,212,255,0.15)] inline-block mb-3.5 animate-pulse">
            <ShieldAlert size={28} />
          </div>
          <h1 className="text-2xl font-black text-white tracking-widest uppercase">TRUST-FL</h1>
          <span className="text-[10px] text-cyber-cyan font-mono tracking-widest uppercase block mt-1">Consensus Gateway</span>
        </div>

        {/* Login Form Card */}
        <GlassCard glowColor="cyan" className="p-8 space-y-6">
          <div className="border-b border-slate-800 pb-3">
            <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400">Node Authentication</h2>
            <p className="text-[10px] text-slate-500 font-mono mt-1">Unlock trust-weighted federated simulation dashboard</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            
            {/* Username Input */}
            <div>
              <label className="block text-[9px] font-mono text-slate-500 uppercase tracking-widest mb-1.5">Username</label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-500">
                  <User size={14} />
                </div>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="admin"
                  className="w-full bg-slate-950/80 border border-slate-850 focus:border-cyber-cyan text-white text-xs rounded-xl pl-10 pr-4 py-3 outline-none transition-colors placeholder:text-slate-700"
                />
              </div>
            </div>

            {/* Password Input */}
            <div>
              <label className="block text-[9px] font-mono text-slate-500 uppercase tracking-widest mb-1.5">Password</label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-500">
                  <Key size={14} />
                </div>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full bg-slate-950/80 border border-slate-850 focus:border-cyber-cyan text-white text-xs rounded-xl pl-10 pr-4 py-3 outline-none transition-colors placeholder:text-slate-700"
                />
              </div>
            </div>

            {/* Error Message */}
            {error && (
              <div className="p-3 bg-cyber-red/10 border border-cyber-red/20 rounded-xl flex items-center space-x-2 text-[10px] text-cyber-red leading-relaxed">
                <AlertCircle size={14} className="shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {/* Submit Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-gradient-to-r from-cyber-cyan to-indigo-600 hover:opacity-90 disabled:opacity-50 text-slate-950 font-black py-3.5 rounded-xl text-xs uppercase tracking-wider transition-colors shadow-lg glow-cyan flex items-center justify-center space-x-2 cursor-pointer mt-6"
            >
              {loading ? (
                <RefreshCw size={14} className="animate-spin text-slate-950" />
              ) : (
                <span>Establish Handshake</span>
              )}
            </button>

          </form>
        </GlassCard>

        {/* Footer */}
        <div className="text-center mt-6">
          <span className="text-[8px] text-slate-600 font-mono tracking-widest uppercase">
            SECURE ACCESS GATEWAY // SSL SYNCED
          </span>
        </div>

      </div>
    </div>
  );
};
