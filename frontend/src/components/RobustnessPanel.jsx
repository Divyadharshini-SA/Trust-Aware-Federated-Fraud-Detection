import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { ShieldAlert, RefreshCw, AlertTriangle, HelpCircle, Activity } from 'lucide-react';
import { GlassCard } from './ui/GlassCard';
import { api } from '../services/api';

export const RobustnessPanel = ({ roundHistory }) => {
  const [trustHistoryData, setTrustHistoryData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Fetch histories of all bank nodes
  const fetchTrustHistories = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getBanksTrustHistory();
      
      // Pivot data for Recharts: [{ round: 1, 'Bank 1': 0.9, 'Bank 2': 0.8 }, ...]
      const pivoted = {};
      Object.keys(data).forEach((bankId) => {
        const bankName = data[bankId].name;
        const history = data[bankId].history || [];
        
        history.forEach((h) => {
          const r = h.round;
          if (!pivoted[r]) {
            pivoted[r] = { round: r };
          }
          pivoted[r][bankName] = parseFloat((h.trust_score).toFixed(3));
          pivoted[r][`${bankName}_profile`] = data[bankId].behavior_profile;
        });
      });
      
      const chartArray = Object.values(pivoted).sort((a, b) => a.round - b.round);
      setTrustHistoryData(chartArray);
    } catch (err) {
      console.error("Failed to load trust histories:", err);
      setError("Unable to load real-time trust histories from server.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTrustHistories();
    // Refresh history periodically if training is in progress
    const timer = setInterval(fetchTrustHistories, 5000);
    return () => clearInterval(timer);
  }, [roundHistory]);

  // Pivot global validation accuracy comparison: Trust-FL vs FedAvg
  const groupedDataMap = {};
  roundHistory.forEach((h) => {
    const r = h.round;
    if (!groupedDataMap[r]) {
      groupedDataMap[r] = { round: r };
    }
    if (h.method === 'FedAvg') {
      groupedDataMap[r]['FedAvg Accuracy'] = parseFloat((h.accuracy * 100).toFixed(2));
    } else if (h.method === 'Trust-FL') {
      groupedDataMap[r]['Trust-FL Accuracy'] = parseFloat((h.accuracy * 100).toFixed(2));
    }
  });
  const compareData = Object.values(groupedDataMap).sort((a, b) => a.round - b.round);

  const colors = ["#00D4FF", "#A855F7", "#22C55E", "#EAB308", "#EF4444"];

  return (
    <div className="space-y-6">
      
      {/* Title */}
      <div className="border-b border-slate-800 pb-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-black text-white tracking-widest uppercase">Adversarial Robustness Panel</h1>
          <p className="text-xs text-slate-500">Analyze global model resilience and examine individual bank consensus weighting degradation under simulated attack profiles.</p>
        </div>
        <button
          onClick={fetchTrustHistories}
          className="bg-slate-900 border border-slate-800 hover:border-slate-700 text-slate-300 font-bold px-3 py-1.5 rounded-lg text-[10px] flex items-center space-x-1.5 uppercase tracking-wider transition-colors cursor-pointer"
        >
          <RefreshCw size={12} className={loading ? "animate-spin" : ""} />
          <span>Sync telemetry</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* Trust score drop visualization */}
        <GlassCard glowColor="purple">
          <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400 mb-4 flex items-center space-x-2">
            <ShieldAlert className="h-5 w-5 text-cyber-purple" />
            <span>Trust Weight Degradation Dynamics</span>
          </h2>
          <div className="h-64 w-full relative">
            {loading && trustHistoryData.length === 0 ? (
              <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-xs italic">
                Syncing trust variables...
              </div>
            ) : error ? (
              <div className="absolute inset-0 flex items-center justify-center text-cyber-red text-xs italic">
                {error}
              </div>
            ) : trustHistoryData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trustHistoryData} margin={{ left: -25, right: 10, top: 10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255, 255, 255, 0.03)" />
                  <XAxis dataKey="round" stroke="#64748b" fontSize={9} />
                  <YAxis domain={[0.0, 1.0]} stroke="#64748b" fontSize={9} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'rgba(15, 23, 42, 0.95)',
                      border: '1px solid rgba(255, 255, 255, 0.1)',
                      borderRadius: '12px',
                      color: '#fff',
                      fontSize: '11px',
                      fontFamily: 'JetBrains Mono'
                    }}
                    itemStyle={{ color: '#fff' }}
                  />
                  <Legend verticalAlign="top" height={36} iconType="circle" wrapperStyle={{ fontSize: 9 }} />
                  {/* Generate lines for up to 5 banks dynamically */}
                  {Object.keys(trustHistoryData[0])
                    .filter(key => key !== 'round' && !key.endsWith('_profile'))
                    .map((bankName, idx) => (
                      <Line
                        key={bankName}
                        type="monotone"
                        dataKey={bankName}
                        name={`${bankName}`}
                        stroke={colors[idx % colors.length]}
                        strokeWidth={2.5}
                        activeDot={{ r: 5 }}
                      />
                    ))}
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="absolute inset-0 flex items-center justify-center text-slate-555 text-xs italic border border-dashed border-slate-800 rounded-2xl">
                Awaiting convergence rounds. Setup behavior settings first to view decay.
              </div>
            )}
          </div>
        </GlassCard>

        {/* Dynamic Accuracy comparison: FedAvg vs Trust-FL under attack */}
        <GlassCard glowColor="cyan">
          <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400 mb-4 flex items-center space-x-2">
            <Activity className="h-5 w-5 text-cyber-cyan" />
            <span>Robustness Benchmark (Accuracy under attack)</span>
          </h2>
          <div className="h-64 w-full relative">
            {compareData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={compareData} margin={{ left: -25, right: 10, top: 10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255, 255, 255, 0.03)" />
                  <XAxis dataKey="round" stroke="#64748b" fontSize={9} />
                  <YAxis domain={[50, 100]} stroke="#64748b" fontSize={9} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'rgba(15, 23, 42, 0.95)',
                      border: '1px solid rgba(255, 255, 255, 0.1)',
                      borderRadius: '12px',
                      color: '#fff',
                      fontSize: '11px',
                      fontFamily: 'JetBrains Mono'
                    }}
                    itemStyle={{ color: '#fff' }}
                  />
                  <Legend verticalAlign="top" height={36} iconType="circle" wrapperStyle={{ fontSize: 9 }} />
                  <Line type="monotone" dataKey="Trust-FL Accuracy" name="Trust-FL (Robust Aggregation)" stroke="#00E5FF" strokeWidth={2.5} />
                  <Line type="monotone" dataKey="FedAvg Accuracy" name="FedAvg (Vulnerable Aggregation)" stroke="#EF4444" strokeWidth={1.5} strokeDasharray="5 5" />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="absolute inset-0 flex items-center justify-center text-slate-555 text-xs italic border border-dashed border-slate-800 rounded-2xl">
                Awaiting side-by-side baseline runs. Run both training methods to view resilience curves.
              </div>
            )}
          </div>
        </GlassCard>

      </div>

      {/* Adversarial profile descriptions card */}
      <GlassCard glowColor="red">
        <h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-400 mb-4 flex items-center space-x-2">
          <HelpCircle className="h-5 w-5 text-cyber-red" />
          <span>Threat Vector Taxonomy</span>
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs font-mono">
          <div className="bg-slate-950/40 p-3 border border-slate-850 rounded-xl space-y-1">
            <span className="text-cyber-green font-bold block mb-1">HONEST CLIENT</span>
            <p className="text-[10px] text-slate-450 leading-relaxed">
              Standard participant. Trains models normally using balanced private local shards. Trust score remains high.
            </p>
          </div>
          <div className="bg-slate-950/40 p-3 border border-slate-850 rounded-xl space-y-1">
            <span className="text-cyber-red font-bold block mb-1">LABEL FLIPPING</span>
            <p className="text-[10px] text-slate-450 leading-relaxed">
              Adversarial poisoning. Inverts local fraud classification labels during local updates. Causes massive weight updates anomalies.
            </p>
          </div>
          <div className="bg-slate-950/40 p-3 border border-slate-850 rounded-xl space-y-1">
            <span className="text-cyber-red font-bold block mb-1">NOISY GRADIENTS</span>
            <p className="text-[10px] text-slate-450 leading-relaxed">
              Gaussian poisoning. Inject high-variance random noise directly into model update tensors, corrupting the descent trajectory.
            </p>
          </div>
          <div className="bg-slate-950/40 p-3 border border-slate-850 rounded-xl space-y-1">
            <span className="text-cyber-amber font-bold block mb-1">INTERMITTENT DROPOUT</span>
            <p className="text-[10px] text-slate-450 leading-relaxed">
              System fault. Randomly drops out of training rounds entirely. Trust score decays due to reliability metrics penalty.
            </p>
          </div>
        </div>
      </GlassCard>

    </div>
  );
};
