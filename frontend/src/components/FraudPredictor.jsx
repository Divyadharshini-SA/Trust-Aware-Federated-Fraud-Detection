import React, { useState } from 'react';
import { api } from '../services/api';
import { ShieldCheck, ShieldAlert, FileText, Send, Sparkles, AlertCircle, ChevronDown, ChevronUp } from 'lucide-react';
import { GlassCard } from './ui/GlassCard';
import { ProgressBar } from './ui/ProgressBar';

// ── SHAP Direction Badge ─────────────────────────────────────────────────────
const DirectionBadge = ({ direction }) => {
  const isFraud = direction === 'increases_fraud';
  return (
    <span className={`inline-flex items-center gap-1 text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full ${
      isFraud ? 'bg-cyber-red/10 text-cyber-red border border-cyber-red/20' : 'bg-cyber-green/10 text-cyber-green border border-cyber-green/20'
    }`}>
      {isFraud ? '↑ Fraud' : '↓ Fraud'}
    </span>
  );
};

// ── SHAP Bar ─────────────────────────────────────────────────────────────────
const ShapBar = ({ value, maxAbs }) => {
  const pct = Math.min(Math.abs(value) / maxAbs * 100, 100);
  const isPos = value >= 0;
  return (
    <div className="relative h-1.5 bg-slate-800 rounded-full overflow-hidden w-24">
      <div
        className={`absolute top-0 h-full rounded-full transition-all ${isPos ? 'bg-cyber-red' : 'bg-cyber-green'}`}
        style={{ width: `${pct}%`, left: isPos ? 0 : undefined, right: isPos ? undefined : 0 }}
      />
    </div>
  );
};

// ── SHAP Explanation Panel ───────────────────────────────────────────────────
const ShapPanel = ({ shap, prediction }) => {
  const [expanded, setExpanded] = useState(true);

  if (!shap) return null;
  if (shap.error) {
    return (
      <GlassCard glowColor="purple" className="text-xs text-slate-500 italic">
        ⚠ SHAP explanation unavailable: {shap.error}
      </GlassCard>
    );
  }

  const features = shap.top_features || [];
  if (features.length === 0) return null;

  const maxAbs = Math.max(...features.map(f => Math.abs(f.shap_value)), 1e-9);

  return (
    <GlassCard glowColor="cyan" className="space-y-4">
      {/* Header */}
      <button
        type="button"
        onClick={() => setExpanded(e => !e)}
        className="w-full flex items-center justify-between cursor-pointer"
      >
        <div className="flex items-center gap-2">
          <Sparkles size={13} className="text-cyber-cyan" />
          <span className="text-[10px] font-extrabold uppercase tracking-widest text-slate-300">
            SHAP Explanation — Why {prediction}?
          </span>
        </div>
        <div className="text-slate-500">
          {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        </div>
      </button>

      {expanded && (
        <>
          {/* Explainer badge */}
          <div className="flex items-center gap-2">
            <span className="text-[9px] text-slate-500">Explainer:</span>
            <span className="text-[9px] font-bold text-cyber-cyan">{shap.explainer || 'SHAP'}</span>
            {shap.base_value != null && (
              <>
                <span className="text-[9px] text-slate-500 ml-4">Base value:</span>
                <span className="text-[9px] font-bold text-slate-300 font-mono">{Number(shap.base_value).toFixed(4)}</span>
              </>
            )}
          </div>

          {/* Feature table */}
          <div className="overflow-x-auto">
            <table className="w-full text-[10px] font-mono">
              <thead>
                <tr className="border-b border-slate-800">
                  <th className="text-left text-slate-500 uppercase tracking-wider pb-2 pr-3">Feature</th>
                  <th className="text-right text-slate-500 uppercase tracking-wider pb-2 pr-3">Value</th>
                  <th className="text-right text-slate-500 uppercase tracking-wider pb-2 pr-3">SHAP</th>
                  <th className="text-center text-slate-500 uppercase tracking-wider pb-2 pr-3">Impact</th>
                  <th className="text-left text-slate-500 uppercase tracking-wider pb-2">Direction</th>
                </tr>
              </thead>
              <tbody>
                {features.map((f, i) => (
                  <tr key={i} className="border-b border-slate-900 hover:bg-slate-900/40 transition-colors">
                    <td className="py-2 pr-3 font-bold text-slate-200 whitespace-nowrap">{f.feature}</td>
                    <td className="py-2 pr-3 text-right text-slate-400 font-mono-numbers">{f.value}</td>
                    <td className={`py-2 pr-3 text-right font-bold font-mono-numbers ${
                      f.shap_value > 0 ? 'text-cyber-red' : 'text-cyber-green'
                    }`}>
                      {f.shap_value > 0 ? '+' : ''}{f.shap_value}
                    </td>
                    <td className="py-2 pr-3">
                      <div className="flex justify-center">
                        <ShapBar value={f.shap_value} maxAbs={maxAbs} />
                      </div>
                    </td>
                    <td className="py-2">
                      <DirectionBadge direction={f.direction} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Legend */}
          <div className="flex items-center gap-6 text-[9px] text-slate-500 pt-1 border-t border-slate-800">
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-cyber-red inline-block" />
              Positive SHAP = pushes toward Fraud
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-cyber-green inline-block" />
              Negative SHAP = pushes toward Non-Fraud
            </div>
          </div>
        </>
      )}
    </GlassCard>
  );
};

// ── Main Component ───────────────────────────────────────────────────────────
export const FraudPredictor = ({ banks }) => {
  const [modelType, setModelType] = useState('xgboost');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  // Form states with default clean template values
  const [formData, setFormData] = useState({
    TransactionDT: 86400 * 5,
    TransactionAmt: 150.0,
    ProductCD: 'W',
    card1: 15000,
    card4: 'visa',
    card6: 'debit',
    P_emaildomain: 'gmail.com',
    C1: 1,
    C2: 1,
    C13: 5,
    D1: 10,
    D2: 5,
  });

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: ['TransactionDT', 'TransactionAmt', 'card1', 'C1', 'C2', 'C13', 'D1', 'D2'].includes(name)
        ? Number(value)
        : value
    }));
  };

  // Real data rows extracted from ieee_cis_fraud.csv (not invented values)
  const autofillTemplate = (type) => {
    if (type === 'legit') {
      // Actual non-fraud row from ieee_cis_fraud.csv
      setFormData({
        TransactionDT: 90000,
        TransactionAmt: 56.14,
        ProductCD: 'W',
        card1: 5149,
        card4: 'mastercard',
        card6: 'debit',
        P_emaildomain: 'gmail.com',
        C1: 3,
        C2: 2,
        C13: 20,
        D1: 7.88,
        D2: 8.03,
      });
    } else {
      // Actual fraud row from ieee_cis_fraud.csv
      setFormData({
        TransactionDT: 120500,
        TransactionAmt: 278.51,
        ProductCD: 'H',
        card1: 7551,
        card4: 'american express',
        card6: 'debit',
        P_emaildomain: 'yahoo.com',
        C1: 3,
        C2: 1,
        C13: 14,
        D1: 37.73,
        D2: 0,
      });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await api.predictFraud(formData, modelType);
      setResult(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Inference failed. Ensure centralized baseline models or federated models have been trained.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      
      {/* Title */}
      <div className="border-b border-slate-800 pb-4">
        <h1 className="text-xl font-black text-white tracking-widest uppercase">Inference Threat Engine</h1>
        <p className="text-xs text-slate-500">Submit a transaction to receive a fraud prediction and SHAP feature attribution explanation.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Form Panel */}
        <form onSubmit={handleSubmit} className="lg:col-span-2 space-y-4">
          <GlassCard glowColor="cyan" className="space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-455">
                Transaction Features
              </h2>
              <div className="flex space-x-2.5">
                <button
                  type="button"
                  onClick={() => autofillTemplate('legit')}
                  className="bg-cyber-green/10 hover:bg-cyber-green/20 text-cyber-green text-[10px] font-bold uppercase tracking-wider px-3.5 py-1.5 rounded-xl border border-cyber-green/20 cursor-pointer transition-colors"
                >
                  Real Legit Row
                </button>
                <button
                  type="button"
                  onClick={() => autofillTemplate('fraud')}
                  className="bg-cyber-red/10 hover:bg-cyber-red/20 text-cyber-red text-[10px] font-bold uppercase tracking-wider px-3.5 py-1.5 rounded-xl border border-cyber-red/20 cursor-pointer transition-colors"
                >
                  Real Fraud Row
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">Transaction Amt ($)</label>
                <input
                  type="number"
                  step="any"
                  name="TransactionAmt"
                  value={formData.TransactionAmt}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:border-cyber-cyan outline-none transition-colors font-mono-numbers"
                  required
                />
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">Product Code</label>
                <select
                  name="ProductCD"
                  value={formData.ProductCD}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-xl px-3.5 py-2.5 text-xs focus:border-cyber-cyan outline-none transition-colors cursor-pointer"
                >
                  <option value="W">W (Web)</option>
                  <option value="H">H (Home)</option>
                  <option value="C">C (Cash/Crypto)</option>
                  <option value="S">S (Store)</option>
                  <option value="R">R (Retail)</option>
                </select>
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">card1 (Issuer ID)</label>
                <input
                  type="number"
                  name="card1"
                  value={formData.card1}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:border-cyber-cyan outline-none transition-colors font-mono-numbers"
                  required
                />
              </div>

              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">Card Network</label>
                <select
                  name="card4"
                  value={formData.card4}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-xl px-3.5 py-2.5 text-xs focus:border-cyber-cyan outline-none transition-colors cursor-pointer"
                >
                  <option value="visa">Visa</option>
                  <option value="mastercard">MasterCard</option>
                  <option value="american express">American Express</option>
                  <option value="discover">Discover</option>
                </select>
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">Card Type</label>
                <select
                  name="card6"
                  value={formData.card6}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-xl px-3.5 py-2.5 text-xs focus:border-cyber-cyan outline-none transition-colors cursor-pointer"
                >
                  <option value="debit">Debit</option>
                  <option value="credit">Credit</option>
                </select>
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">Email Domain</label>
                <select
                  name="P_emaildomain"
                  value={formData.P_emaildomain}
                  onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-xl px-3.5 py-2.5 text-xs focus:border-cyber-cyan outline-none transition-colors cursor-pointer"
                >
                  <option value="gmail.com">gmail.com</option>
                  <option value="yahoo.com">yahoo.com</option>
                  <option value="outlook.com">outlook.com</option>
                  <option value="anonymous.com">anonymous.com</option>
                  <option value="aol.com">aol.com</option>
                  <option value="Unknown">Unknown/Empty</option>
                </select>
              </div>

              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">C1 (Velocity Count)</label>
                <input type="number" name="C1" value={formData.C1} onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:border-cyber-cyan outline-none transition-colors font-mono-numbers" />
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">C13 (Frequency Count)</label>
                <input type="number" name="C13" value={formData.C13} onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:border-cyber-cyan outline-none transition-colors font-mono-numbers" />
              </div>
              
              <div>
                <label className="block text-[9px] font-bold text-slate-500 uppercase tracking-widest mb-1.5">D1 (Days Since Last Tx)</label>
                <input type="number" step="any" name="D1" value={formData.D1} onChange={handleInputChange}
                  className="w-full bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:border-cyber-cyan outline-none transition-colors font-mono-numbers" />
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pt-4 border-t border-slate-850 gap-4">
              <div className="flex items-center space-x-2">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Model:</span>
                <select
                  value={modelType}
                  onChange={(e) => setModelType(e.target.value)}
                  className="bg-slate-950 border border-slate-800 text-cyber-cyan font-bold rounded-lg px-2.5 py-1.5 text-xs outline-none focus:border-slate-600 transition-colors cursor-pointer"
                >
                  <option value="xgboost">XGBoost (+ TreeExplainer SHAP)</option>
                  <option value="trust-fl">Trust-FL MLP (+ KernelExplainer SHAP)</option>
                  <option value="fedavg">FedAvg MLP (+ KernelExplainer SHAP)</option>
                  <option value="mlp_centralized">Centralized MLP (+ KernelExplainer SHAP)</option>
                </select>
              </div>
              
              <button
                type="submit"
                disabled={loading}
                className="bg-gradient-to-r from-cyber-cyan to-indigo-500 hover:opacity-90 disabled:opacity-50 text-white font-bold py-2.5 px-6 rounded-xl flex items-center justify-center space-x-2 transition-all glow-teal cursor-pointer shadow-md"
              >
                <Send className="h-4 w-4" />
                <span className="uppercase text-xs tracking-wider">{loading ? "Computing SHAP..." : "Run Inference"}</span>
              </button>
            </div>
          </GlassCard>
        </form>

        {/* Prediction Results Column */}
        <div className="lg:col-span-1">
          <GlassCard glowColor="purple" className="flex flex-col justify-between h-full min-h-[300px]">
            <div>
              <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-455 mb-4">Inference Output</h2>
            </div>
            
            <div className="flex-grow flex flex-col justify-center py-6">
              {error && (
                <div className="bg-cyber-red/10 border border-cyber-red/20 rounded-2xl p-4 text-cyber-red text-xs text-center flex items-center space-x-2 glow-rose">
                  <AlertCircle size={18} className="text-cyber-red shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {!result && !error && (
                <div className="text-slate-500 text-xs text-center flex flex-col items-center justify-center space-y-3.5">
                  <div className="bg-slate-900 border border-slate-800 p-3.5 rounded-2xl text-slate-500">
                    <FileText size={24} />
                  </div>
                  <p className="leading-relaxed">Submit a transaction to see the fraud prediction and SHAP attribution.</p>
                </div>
              )}

              {result && (
                <div className="space-y-6 text-center animate-fade-in">
                  <div className="flex justify-center">
                    {result.is_fraud === 1 ? (
                      <div className="p-4 rounded-full bg-cyber-red/10 border border-cyber-red/20 text-cyber-red animate-pulse glow-rose">
                        <ShieldAlert size={36} />
                      </div>
                    ) : (
                      <div className="p-4 rounded-full bg-cyber-green/10 border border-cyber-green/20 text-cyber-green glow-emerald">
                        <ShieldCheck size={36} />
                      </div>
                    )}
                  </div>

                  <div>
                    <span className="text-[9px] text-slate-500 uppercase tracking-widest font-bold">Prediction</span>
                    <div className={`text-2xl font-black mt-1 uppercase ${result.is_fraud === 1 ? 'text-cyber-red' : 'text-cyber-green'}`}>
                      {result.prediction}
                    </div>
                  </div>

                  <div className="bg-slate-950/65 p-4 rounded-2xl border border-slate-850 space-y-3 font-mono text-[10px] text-left">
                    <div className="flex justify-between">
                      <span className="text-slate-500">MODEL:</span>
                      <span className="text-white font-bold uppercase">{result.model_type}</span>
                    </div>
                    <div className="space-y-1.5 pt-1">
                      <div className="flex justify-between text-slate-500">
                        <span>FRAUD PROB:</span>
                        <span className="text-white font-bold font-mono-numbers">
                          {result.fraud_probability != null
                            ? (result.fraud_probability * 100).toFixed(2)
                            : result.probability.toFixed(1)}%
                        </span>
                      </div>
                      <ProgressBar progress={result.probability} color={result.is_fraud === 1 ? 'rose' : 'emerald'} size="sm" />
                    </div>
                    <div className="space-y-1.5 pt-1">
                      <div className="flex justify-between text-slate-500">
                        <span>CONFIDENCE:</span>
                        <span className="text-white font-bold font-mono-numbers">{result.confidence.toFixed(1)}%</span>
                      </div>
                      <ProgressBar progress={result.confidence} color="cyan" size="sm" />
                    </div>
                    {result.fraud_probability != null && (
                      <div className="flex justify-between text-slate-500 pt-1 border-t border-slate-800">
                        <span>NON-FRAUD PROB:</span>
                        <span className="text-white font-bold font-mono-numbers">
                          {(result.non_fraud_probability * 100).toFixed(2)}%
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
            
            <div className="text-center text-[9px] text-slate-500 font-mono flex items-center justify-center space-x-1 border-t border-slate-850 pt-3 mt-4">
              <Sparkles size={12} className="text-cyber-purple" />
              <span>Prediction via trained model · SHAP via {modelType === 'xgboost' ? 'TreeExplainer' : 'KernelExplainer'}</span>
            </div>
          </GlassCard>
        </div>

      </div>

      {/* SHAP Explanation — full-width below the grid */}
      {result?.shap && (
        <ShapPanel shap={result.shap} prediction={result.prediction} />
      )}

    </div>
  );
};
