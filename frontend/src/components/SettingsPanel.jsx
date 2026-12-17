import React, { useState } from 'react';
import { api, API_BASE } from '../services/api';
import { Upload, Database, Settings, ShieldCheck, AlertCircle, RefreshCw, FileCode2 } from 'lucide-react';
import { GlassCard } from './ui/GlassCard';

export const SettingsPanel = ({ banks, onDatasetReload }) => {
  const [file, setFile] = useState(null);
  const [numBanks, setNumBanks] = useState(5);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  
  const [bankConfigs, setBankConfigs] = useState([]);
  const [configSaving, setConfigSaving] = useState(false);
  const [configMessage, setConfigMessage] = useState(null);

  React.useEffect(() => {
    if (banks && banks.length > 0) {
      setBankConfigs(banks.map(b => ({
        id: b.id,
        behavior_profile: b.behavior_profile || 'honest',
        dp_enabled: b.dp_enabled || false,
        dp_epsilon: b.dp_epsilon || 1.0
      })));
    }
  }, [banks]);

  const handleConfigChange = (bankId, field, value) => {
    setBankConfigs(prev => prev.map(c => c.id === bankId ? { ...c, [field]: value } : c));
  };

  const handleSaveConfigs = async () => {
    setConfigSaving(true);
    setConfigMessage(null);
    try {
      await api.configureBanks(bankConfigs);
      setConfigMessage({ type: 'success', text: "Bank node configurations updated successfully." });
      onDatasetReload();
    } catch (err) {
      setConfigMessage({ type: 'error', text: err.response?.data?.detail || "Failed to save bank node configurations." });
    } finally {
      setConfigSaving(false);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  // Kaggle real dataset state
  const [kaggleTxFile, setKaggleTxFile] = useState(null);
  const [kaggleIdFile, setKaggleIdFile] = useState(null);
  const [kaggleLoading, setKaggleLoading] = useState(false);
  const [kaggleMessage, setKaggleMessage] = useState(null);

  const handleKaggleUpload = async (e) => {
    e.preventDefault();
    if (!kaggleTxFile) {
      setKaggleMessage({ type: 'error', text: 'Please select train_transaction.csv first.' });
      return;
    }
    setKaggleLoading(true);
    setKaggleMessage(null);
    try {
      const formData = new FormData();
      formData.append('transaction_file', kaggleTxFile);
      if (kaggleIdFile) formData.append('identity_file', kaggleIdFile);
      formData.append('num_banks', numBanks.toString());
      const { default: axios } = await import('axios');
      await axios.post(`${API_BASE}/dataset/load-kaggle`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setKaggleMessage({ type: 'success', text: `Kaggle dataset processed and split into ${numBanks} bank shards!` });
      onDatasetReload();
    } catch (err) {
      setKaggleMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to load Kaggle dataset.' });
    } finally {
      setKaggleLoading(false);
    }
  };

  const handleInitializeDataset = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage(null);
    try {
      await api.uploadDataset(file || undefined, numBanks);
      setMessage({
        type: 'success',
        text: file 
          ? `Dataset "${file.name}" uploaded and split into ${numBanks} non-IID shards successfully.`
          : `IEEE-CIS credit card fraud dataset generated and split into ${numBanks} non-IID bank shards.`
      });
      onDatasetReload();
    } catch (err) {
      setMessage({
        type: 'error',
        text: err.response?.data?.detail || "Failed to initialize dataset partition shards."
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      
      {/* Title */}
      <div className="border-b border-slate-800 pb-4">
        <h1 className="text-xl font-black text-white tracking-widest uppercase">Configuration Matrix</h1>
        <p className="text-xs text-slate-500">Configure bank node instances, generate transaction partitions, and inspect SMOTE oversampling ratios.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Dataset Loader Card */}
        <div className="lg:col-span-1">
          <GlassCard glowColor="purple" className="flex flex-col justify-between h-full space-y-6">
            <div>
              <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-455 mb-5 flex items-center space-x-2">
                <Database className="h-5 w-5 text-cyber-purple" />
                <span>Dataset Loader Shard</span>
              </h2>

              <form onSubmit={handleInitializeDataset} className="space-y-4">
                {/* File Picker */}
                <div>
                  <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-2">Upload custom CSV (Optional)</label>
                  <div className="border border-dashed border-slate-800 hover:border-slate-700 bg-slate-950/60 rounded-2xl p-4 text-center cursor-pointer transition-colors relative">
                    <input
                      type="file"
                      accept=".csv"
                      onChange={handleFileChange}
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                    />
                    <Upload className="h-6 w-6 text-slate-505 mx-auto mb-2" />
                    <p className="text-xs text-slate-300 font-medium">
                      {file ? file.name : "Click or drag CSV file here"}
                    </p>
                    <p className="text-[9px] text-slate-550 mt-1 font-mono">Defaults to synthetic IEEE-CIS template if blank.</p>
                  </div>
                </div>

                {/* Bank Clients Counts */}
                <div>
                  <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-2">Simulated Bank Clients (Non-IID)</label>
                  <select
                    value={numBanks}
                    onChange={(e) => setNumBanks(Number(e.target.value))}
                    disabled={loading}
                    className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-xl px-3.5 py-2 text-xs outline-none focus:border-purple-500 transition-colors cursor-pointer"
                  >
                    <option value="3">3 Banks Nodes</option>
                    <option value="4">4 Banks Nodes</option>
                    <option value="5">5 Banks Nodes</option>
                  </select>
                </div>

                {/* Status report */}
                {message && (
                  <div className={`p-3.5 rounded-xl border text-[11px] flex items-start space-x-2 leading-relaxed ${
                    message.type === 'success' 
                      ? 'bg-cyber-green/10 border-cyber-green/20 text-cyber-green glow-emerald' 
                      : 'bg-cyber-red/10 border-cyber-red/20 text-cyber-red glow-rose'
                  }`}>
                    {message.type === 'success' ? (
                      <ShieldCheck className="h-4.5 w-4.5 text-cyber-green shrink-0 mt-0.5" />
                    ) : (
                      <AlertCircle className="h-4.5 w-4.5 text-cyber-red shrink-0 mt-0.5" />
                    )}
                    <span>{message.text}</span>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full bg-gradient-to-r from-cyber-purple to-indigo-500 hover:opacity-90 disabled:opacity-50 text-white font-bold py-3 px-4 rounded-xl flex items-center justify-center space-x-2 transition-colors cursor-pointer shadow-lg glow-purple"
                >
                  {loading && <RefreshCw className="h-4 w-4 animate-spin" />}
                  <span className="uppercase text-xs tracking-wider">{loading ? "Re-partitioning..." : "Initialize Dataset"}</span>
                </button>
              </form>
            </div>

            <div className="bg-slate-950/65 p-3.5 rounded-xl border border-slate-855 text-[10px] text-slate-400 leading-relaxed font-mono space-y-1">
              <span className="text-[9px] font-bold text-cyber-purple uppercase tracking-widest block mb-1">Preprocessing Telemetry</span>
              <div>1. Clean missing values (Median/Mode replacement)</div>
              <div>2. Feature encodes (ProductCD, card4, card6, Email)</div>
              <div>3. Normalize metrics (StandardScaler on numeric values)</div>
              <div>4. Non-IID Split (Card1 sorted index slicing)</div>
              <div>5. Local Oversampling (SMOTE balanced per Bank node)</div>
            </div>
          </GlassCard>
        </div>

        {/* SMOTE Report Card */}
        <div className="lg:col-span-2">
          <GlassCard glowColor="cyan" className="flex flex-col h-full">
            <div className="flex items-center justify-between mb-4 border-b border-slate-800 pb-3">
              <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400 flex items-center space-x-2">
                <Settings className="h-5 w-5 text-cyber-cyan" />
                <span>Simulated Node Configurations</span>
              </h2>
              <button
                onClick={handleSaveConfigs}
                disabled={configSaving}
                className="bg-gradient-to-r from-cyber-cyan to-blue-500 hover:opacity-90 disabled:opacity-50 text-slate-950 font-black px-4 py-1.5 rounded-lg text-[9px] uppercase tracking-wider glow-cyan transition-all flex items-center space-x-1 cursor-pointer"
              >
                {configSaving && <RefreshCw className="h-3 w-3 animate-spin mr-1 text-slate-950" />}
                <span>{configSaving ? "Applying..." : "Apply Configurations"}</span>
              </button>
            </div>

            {configMessage && (
              <div className={`p-3.5 mb-4 rounded-xl border text-[10px] flex items-start space-x-2 leading-relaxed ${
                configMessage.type === 'success' 
                  ? 'bg-cyber-green/10 border-cyber-green/20 text-cyber-green glow-emerald' 
                  : 'bg-cyber-red/10 border-cyber-red/20 text-cyber-red glow-rose'
              }`}>
                {configMessage.type === 'success' ? (
                  <ShieldCheck className="h-4 w-4 text-cyber-green shrink-0 mt-0.5" />
                ) : (
                  <AlertCircle className="h-4 w-4 text-cyber-red shrink-0 mt-0.5" />
                )}
                <span>{configMessage.text}</span>
              </div>
            )}

            {banks.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 overflow-y-auto max-h-[420px] pr-1 scrollbar">
                {banks.map((bank) => {
                  const currentCfg = bankConfigs.find(c => c.id === bank.id) || {
                    behavior_profile: 'honest',
                    dp_enabled: false,
                    dp_epsilon: 1.0
                  };
                  return (
                    <div 
                      key={bank.id} 
                      className="bg-slate-950/45 border border-slate-850 rounded-xl p-3.5 hover:border-slate-800 transition-colors flex flex-col justify-between"
                    >
                      <div className="space-y-3">
                        <h3 className="text-xs font-bold text-white flex items-center justify-between">
                          <span>{bank.name}</span>
                          <span className="text-[9px] text-cyber-cyan font-mono">NODE_PART_0{bank.id}</span>
                        </h3>
                        
                        {/* Behavior Profile Selection */}
                        <div>
                          <label className="block text-[8px] font-mono text-slate-500 uppercase tracking-widest mb-1.5">Behavior Profile</label>
                          <select
                            value={currentCfg.behavior_profile}
                            onChange={(e) => handleConfigChange(bank.id, 'behavior_profile', e.target.value)}
                            className="w-full bg-slate-950 border border-slate-850 text-slate-200 rounded-lg px-2 py-1.5 text-[10px] outline-none focus:border-cyan-500 cursor-pointer"
                          >
                            <option value="honest">Honest Node</option>
                            <option value="label-flip">Label Flipping (Malicious)</option>
                            <option value="noisy-gradient">Noisy Gradients (Malicious)</option>
                            <option value="intermittent-dropout">Intermittent Dropout (Faulty)</option>
                          </select>
                        </div>

                        {/* Differential Privacy Selection */}
                        <div className="bg-slate-900/60 p-2.5 border border-slate-850 rounded-xl space-y-2">
                          <div className="flex items-center justify-between">
                            <label className="block text-[8px] font-mono text-slate-500 uppercase tracking-widest">Differential Privacy</label>
                            <input
                              type="checkbox"
                              checked={currentCfg.dp_enabled}
                              onChange={(e) => handleConfigChange(bank.id, 'dp_enabled', e.target.checked)}
                              className="rounded border-slate-800 bg-slate-950 text-cyber-cyan focus:ring-cyber-cyan h-3.5 w-3.5 cursor-pointer"
                            />
                          </div>
                          {currentCfg.dp_enabled && (
                            <div className="space-y-1.5">
                              <div className="flex justify-between text-[8px] font-mono text-slate-450">
                                <span>Privacy Budget (ε-Epsilon)</span>
                                <span className="text-cyber-cyan font-bold font-mono-numbers">{currentCfg.dp_epsilon}</span>
                              </div>
                              <input
                                type="range"
                                min="0.1"
                                max="10.0"
                                step="0.1"
                                value={currentCfg.dp_epsilon}
                                onChange={(e) => handleConfigChange(bank.id, 'dp_epsilon', parseFloat(e.target.value))}
                                className="w-full h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-cyber-cyan"
                              />
                            </div>
                          )}
                        </div>

                        {/* Ratios Info */}
                        <div className="grid grid-cols-2 gap-2 text-[9px] font-mono text-slate-400 mt-2 bg-slate-900/60 p-2.5 border border-slate-850 rounded-xl">
                          <div>
                            <div className="text-slate-550 uppercase font-bold leading-none mb-1 text-[8px]">Original</div>
                            <div className="font-semibold text-slate-350 leading-relaxed font-mono-numbers">
                              Legit: <span className="text-white">{(bank.transaction_count - bank.fraud_count).toLocaleString()}</span><br />
                              Fraud: <span className="text-cyber-red font-bold">{bank.fraud_count.toLocaleString()}</span>
                            </div>
                          </div>
                          <div>
                            <div className="text-slate-550 uppercase font-bold leading-none mb-1 text-[8px]">Balanced (SMOTE)</div>
                            <div className="font-semibold text-slate-350 leading-relaxed font-mono-numbers">
                              Legit: <span className="text-white">{(bank.transaction_count - bank.fraud_count).toLocaleString()}</span><br />
                              Fraud: <span className="text-cyber-green font-bold">{(bank.transaction_count - bank.fraud_count).toLocaleString()}</span>
                            </div>
                          </div>
                        </div>
                      </div>
                      
                      {/* SMOTE distribution visual image */}
                      <div className="mt-3 overflow-hidden rounded-lg border border-slate-850 aspect-[3/2] flex items-center justify-center bg-slate-900/80">
                        <img 
                          src={`${API_BASE}/static/bank_${bank.id}_smote.png`}
                          alt={`${bank.name} SMOTE distribution`}
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            e.target.style.display = 'none';
                            const parent = e.target.parentElement;
                            if (parent) {
                              const text = document.createElement('span');
                              text.className = 'text-[9px] text-slate-500 italic p-3 text-center font-mono';
                              text.innerText = 'SMOTE distribution telemetry sync...';
                              parent.appendChild(text);
                            }
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="flex-grow flex items-center justify-center text-slate-500 text-xs font-mono border border-dashed border-slate-800 rounded-xl py-12">
                Awaiting dataset shards. Initialize dataset to visualize SMOTE dimensions.
              </div>
            )}
          </GlassCard>
        </div>

      </div>

      {/* Kaggle Real Dataset Loader */}
      <GlassCard glowColor="amber">
        <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400 mb-4 flex items-center space-x-2">
          <FileCode2 className="h-5 w-5 text-cyber-amber" />
          <span>Real Kaggle IEEE-CIS Dataset (Optional)</span>
        </h2>
        <p className="text-[10px] text-slate-500 font-mono mb-4">
          Upload the real Kaggle IEEE-CIS Fraud Detection files (<code className="text-cyber-amber">train_transaction.csv</code> + optional <code className="text-cyber-amber">train_identity.csv</code>) for production-grade evaluation.
        </p>
        <form onSubmit={handleKaggleUpload} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-[9px] font-mono text-slate-500 uppercase tracking-widest mb-2">train_transaction.csv *</label>
            <div className="border border-dashed border-slate-800 hover:border-slate-700 bg-slate-950/60 rounded-xl p-3 text-center cursor-pointer relative">
              <input type="file" accept=".csv" className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                onChange={(e) => setKaggleTxFile(e.target.files?.[0] || null)} />
              <p className="text-[10px] text-slate-400">{kaggleTxFile ? kaggleTxFile.name : "Click to select"}</p>
            </div>
          </div>
          <div>
            <label className="block text-[9px] font-mono text-slate-500 uppercase tracking-widest mb-2">train_identity.csv (optional)</label>
            <div className="border border-dashed border-slate-800 hover:border-slate-700 bg-slate-950/60 rounded-xl p-3 text-center cursor-pointer relative">
              <input type="file" accept=".csv" className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                onChange={(e) => setKaggleIdFile(e.target.files?.[0] || null)} />
              <p className="text-[10px] text-slate-400">{kaggleIdFile ? kaggleIdFile.name : "Click to select"}</p>
            </div>
          </div>
          <div>
            {kaggleMessage && (
              <div className={`p-2.5 mb-2 rounded-lg border text-[10px] flex items-center space-x-1.5 ${
                kaggleMessage.type === 'success' ? 'bg-cyber-green/10 border-cyber-green/20 text-cyber-green' : 'bg-cyber-red/10 border-cyber-red/20 text-cyber-red'
              }`}>
                {kaggleMessage.type === 'success' ? <ShieldCheck className="h-3.5 w-3.5 shrink-0" /> : <AlertCircle className="h-3.5 w-3.5 shrink-0" />}
                <span>{kaggleMessage.text}</span>
              </div>
            )}
            <button type="submit" disabled={kaggleLoading}
              className="w-full bg-gradient-to-r from-cyber-amber to-orange-500 hover:opacity-90 disabled:opacity-50 text-slate-950 font-black py-2.5 px-4 rounded-xl flex items-center justify-center space-x-2 transition-colors cursor-pointer shadow-lg text-xs uppercase tracking-wider">
              {kaggleLoading && <RefreshCw className="h-3.5 w-3.5 animate-spin" />}
              <span>{kaggleLoading ? "Processing..." : "Load Kaggle Dataset"}</span>
            </button>
          </div>
        </form>
      </GlassCard>
    </div>
  );
};
