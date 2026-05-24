import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Clock, Activity, ShieldAlert, Sliders, ShieldCheck, Crosshair } from 'lucide-react';

export default function TemporalAnalysisPanel() {
  const [lat, setLat] = useState<string>('40.7128'); // Default NY
  const [lon, setLon] = useState<string>('-74.0060');
  const [radius, setRadius] = useState<string>('500');
  
  const [windowMinutes, setWindowMinutes] = useState<number>(5);
  const [threshold, setThreshold] = useState<number>(3);
  
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [results, setResults] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAnalyze = async () => {
    setIsAnalyzing(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/temporal/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lat: parseFloat(lat),
          lon: parseFloat(lon),
          radius_km: parseFloat(radius),
          window_minutes: windowMinutes,
          threshold: threshold
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);
      setResults(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className="w-full max-w-5xl mx-auto space-y-8">
      {/* HEADER SECTION */}
      <div className="glass-panel p-8 text-center relative overflow-hidden">
        <div className="absolute inset-0 bg-rose-500 blur-[100px] opacity-10 pointer-events-none" />
        <h2 className="text-3xl font-bold text-white mb-2 flex items-center justify-center gap-3">
          <Clock className="text-rose-400" /> Fase 4: Fusión Espacio-Temporal
        </h2>
        <p className="text-slate-400">
          Correlación de proximidad física con sincronía temporal para detectar botnets.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        {/* CONTROL PANEL */}
        <div className="glass-panel p-6 lg:col-span-1 space-y-6">
          <h3 className="text-xl font-semibold text-white flex items-center gap-2 mb-6">
            <Sliders size={20} className="text-rose-400" /> Controles del Modelo
          </h3>

          <div className="space-y-4">
            <h4 className="text-sm font-bold text-slate-500 uppercase">1. Filtro Espacial (KD-Tree)</h4>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Latitud</label>
                <input type="number" value={lat} onChange={e => setLat(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-1.5 text-white focus:outline-none focus:border-rose-500 text-sm" />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Longitud</label>
                <input type="number" value={lon} onChange={e => setLon(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-1.5 text-white focus:outline-none focus:border-rose-500 text-sm" />
              </div>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Radio (km)</label>
              <input type="number" value={radius} onChange={e => setRadius(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-1.5 text-white focus:outline-none focus:border-rose-500 text-sm" />
            </div>
          </div>

          <div className="h-px w-full bg-slate-800" />

          <div className="space-y-4">
            <h4 className="text-sm font-bold text-slate-500 uppercase">2. Ventana Temporal (Time-Binning)</h4>
            <div>
              <label className="block text-xs text-slate-400 mb-2">Intervalo de Agrupación</label>
              <div className="flex gap-2">
                {[5, 15, 30, 60].map(mins => (
                  <button
                    key={mins}
                    onClick={() => setWindowMinutes(mins)}
                    className={`flex-1 py-1.5 rounded-md text-xs font-medium transition-all ${windowMinutes === mins ? 'bg-rose-600 text-white shadow-[0_0_10px_rgba(225,29,72,0.4)]' : 'bg-slate-800 text-slate-400 hover:bg-slate-700'}`}
                  >
                    {mins}m
                  </button>
                ))}
              </div>
            </div>
            
            <div className="pt-2">
              <label className="flex justify-between text-xs text-slate-400 mb-2">
                <span>Umbral de Campaña (Threshold)</span>
                <span className="text-rose-400 font-bold">{threshold} ataques</span>
              </label>
              <input 
                type="range" min="2" max="20" step="1" 
                value={threshold} 
                onChange={e => setThreshold(parseInt(e.target.value))}
                className="w-full accent-rose-500"
              />
              <p className="text-[10px] text-slate-500 mt-1 leading-tight">
                Si detectamos {threshold} o más ataques en {windowMinutes} mins desde esta misma zona, se considerará una botnet coordinada.
              </p>
            </div>
          </div>

          <button
            onClick={handleAnalyze}
            disabled={isAnalyzing}
            className="w-full py-3 mt-4 bg-rose-600 hover:bg-rose-500 text-white font-medium rounded-lg transition-all shadow-[0_0_15px_rgba(225,29,72,0.3)] flex justify-center items-center gap-2 disabled:opacity-50"
          >
            {isAnalyzing ? <span className="animate-pulse">Fusionando datos...</span> : <><Crosshair size={18} /> Iniciar Detección</>}
          </button>
          
          {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
        </div>

        {/* RESULTS PANEL */}
        <div className="glass-panel p-6 lg:col-span-2 relative min-h-[500px]">
          {results ? (
            <div className="space-y-6 h-full flex flex-col">
              {/* Resumen */}
              <div className="grid grid-cols-3 gap-4 border-b border-slate-800 pb-6">
                <div className="text-center">
                  <p className="text-xs text-slate-500 uppercase">Eventos Zona</p>
                  <p className="text-2xl font-bold text-white">{results.data.summary.total_events}</p>
                </div>
                <div className="text-center border-x border-slate-800">
                  <p className="text-xs text-rose-500 uppercase font-bold flex justify-center items-center gap-1"><ShieldAlert size={12}/> Campañas</p>
                  <p className="text-2xl font-bold text-rose-400">{results.data.summary.campaigns_detected}</p>
                </div>
                <div className="text-center">
                  <p className="text-xs text-slate-500 uppercase flex justify-center items-center gap-1"><ShieldCheck size={12}/> Aislados</p>
                  <p className="text-2xl font-bold text-emerald-400">{results.data.summary.isolated_attacks}</p>
                </div>
              </div>

              {/* Timeline Cronológico */}
              <div className="flex-1 overflow-y-auto custom-scrollbar pr-2 space-y-4">
                <h4 className="text-sm font-semibold text-slate-400 uppercase tracking-widest sticky top-0 bg-slate-900/90 py-2 backdrop-blur z-10">Línea de Tiempo ({windowMinutes}m)</h4>
                
                {results.data.timeline.length === 0 ? (
                  <p className="text-center text-slate-500 py-10">No hay ataques registrados en esta zona espacial.</p>
                ) : (
                  results.data.timeline.map((event: any, idx: number) => (
                    <motion.div 
                      key={idx}
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: idx * 0.05 }}
                      className={`p-4 rounded-xl border flex items-center justify-between
                        ${event.is_campaign 
                          ? 'bg-rose-500/10 border-rose-500/30 shadow-[0_0_20px_rgba(225,29,72,0.15)]' 
                          : 'bg-slate-800/30 border-slate-700/50'}`}
                    >
                      <div className="flex items-center gap-4">
                        <div className={`p-2 rounded-lg ${event.is_campaign ? 'bg-rose-500/20 text-rose-400' : 'bg-slate-700/50 text-slate-400'}`}>
                          {event.is_campaign ? <ShieldAlert size={20} /> : <Activity size={20} />}
                        </div>
                        <div>
                          <p className="text-white font-mono text-sm">{event.window_start}</p>
                          <div className="flex gap-2 mt-1">
                            <span className="text-xs px-2 py-0.5 rounded bg-slate-900/50 text-slate-300">
                              {event.unique_ips_count} IPs diferentes
                            </span>
                            <span className="text-xs px-2 py-0.5 rounded bg-slate-900/50 text-slate-300">
                              {event.predominant_label}
                            </span>
                          </div>
                        </div>
                      </div>
                      
                      <div className="text-right">
                        <p className={`text-2xl font-bold ${event.is_campaign ? 'text-rose-400' : 'text-slate-300'}`}>
                          {event.attack_count}
                        </p>
                        <p className="text-[10px] text-slate-500 uppercase">Ataques</p>
                      </div>
                    </motion.div>
                  ))
                )}
              </div>
            </div>
          ) : (
             <div className="h-full flex flex-col items-center justify-center text-slate-600">
               <Clock size={64} className="mb-4 opacity-20" />
               <p className="text-lg">Configura el espacio y el tiempo</p>
               <p className="text-sm">El motor detectará qué ataques están coordinados (botnets).</p>
             </div>
          )}
        </div>
      </div>
    </div>
  );
}
