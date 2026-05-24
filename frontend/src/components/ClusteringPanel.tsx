import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Network, Sliders, ShieldAlert, Cpu, Globe2, AlertTriangle, Layers } from 'lucide-react';

export default function ClusteringPanel() {
  const [epsKm, setEpsKm] = useState<number>(100);
  const [minSamples, setMinSamples] = useState<number>(15);
  
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [results, setResults] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAnalyze = async () => {
    setIsAnalyzing(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/clustering/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          eps_km: epsKm,
          min_samples: minSamples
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
    <div className="w-full max-w-6xl mx-auto space-y-8">
      {/* HEADER */}
      <div className="glass-panel p-8 text-center relative overflow-hidden">
        <div className="absolute inset-0 bg-fuchsia-500 blur-[100px] opacity-10 pointer-events-none" />
        <h2 className="text-3xl font-bold text-white mb-2 flex items-center justify-center gap-3">
          <Network className="text-fuchsia-400" /> Fase 6: Clustering y Patrones (DBSCAN)
        </h2>
        <p className="text-slate-400">
          Algoritmo nativo de densidad para aislar macro-campañas e identificar Proveedores de Internet (ASN) comprometidos.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
        
        {/* CONTROL PANEL */}
        <div className="glass-panel p-6 lg:col-span-1 space-y-6">
          <h3 className="text-xl font-semibold text-white flex items-center gap-2 mb-6">
            <Sliders size={20} className="text-fuchsia-400" /> Hiperparámetros
          </h3>

          <div className="space-y-6">
            <div>
              <label className="flex justify-between text-sm text-slate-400 mb-2">
                <span>Épsilon (Radio)</span>
                <span className="text-fuchsia-400 font-bold">{epsKm} km</span>
              </label>
              <input 
                type="range" min="10" max="500" step="10" 
                value={epsKm} 
                onChange={e => setEpsKm(parseInt(e.target.value))}
                className="w-full accent-fuchsia-500"
              />
              <p className="text-[10px] text-slate-500 mt-1">Distancia máxima entre dos atacantes para considerarlos del mismo grupo.</p>
            </div>
            
            <div className="pt-2">
              <label className="flex justify-between text-sm text-slate-400 mb-2">
                <span>MinPts (Densidad)</span>
                <span className="text-fuchsia-400 font-bold">{minSamples} ataques</span>
              </label>
              <input 
                type="range" min="5" max="100" step="5" 
                value={minSamples} 
                onChange={e => setMinSamples(parseInt(e.target.value))}
                className="w-full accent-fuchsia-500"
              />
              <p className="text-[10px] text-slate-500 mt-1">Mínimo de ataques muy juntos para que dejen de ser "Ruido" y formen un Cluster oficial.</p>
            </div>
          </div>

          <button
            onClick={handleAnalyze}
            disabled={isAnalyzing}
            className="w-full py-4 mt-6 bg-fuchsia-600 hover:bg-fuchsia-500 text-white font-bold rounded-xl transition-all shadow-[0_0_20px_rgba(192,38,211,0.3)] flex justify-center items-center gap-2 disabled:opacity-50"
          >
            {isAnalyzing ? <span className="animate-pulse">Calculando DBSCAN...</span> : <><Cpu size={20} /> Ejecutar Clustering</>}
          </button>
          
          {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
        </div>

        {/* RESULTS PANEL */}
        <div className="glass-panel p-6 lg:col-span-3 min-h-[500px]">
          {results ? (
            <div className="space-y-6 h-full flex flex-col">
              {/* Resumen Global */}
              <div className="grid grid-cols-4 gap-4 border-b border-slate-800 pb-6">
                <div className="text-center border-r border-slate-800">
                  <p className="text-xs text-slate-500 uppercase">Eventos Analizados</p>
                  <p className="text-2xl font-bold text-white">{results.data.summary.total_analyzed.toLocaleString()}</p>
                </div>
                <div className="text-center border-r border-slate-800">
                  <p className="text-xs text-fuchsia-500 uppercase font-bold flex justify-center items-center gap-1"><Layers size={12}/> Clusters (Botnets)</p>
                  <p className="text-2xl font-bold text-fuchsia-400">{results.data.summary.clusters_found}</p>
                </div>
                <div className="text-center border-r border-slate-800">
                  <p className="text-xs text-rose-500 uppercase flex justify-center items-center gap-1"><ShieldAlert size={12}/> Ataques Agrupados</p>
                  <p className="text-2xl font-bold text-rose-400">{results.data.summary.clustered_attacks.toLocaleString()}</p>
                </div>
                <div className="text-center">
                  <p className="text-xs text-slate-500 uppercase flex justify-center items-center gap-1"><AlertTriangle size={12}/> Ruido (Aislados)</p>
                  <p className="text-2xl font-bold text-slate-400">{results.data.summary.noise_attacks.toLocaleString()}</p>
                </div>
              </div>

              {/* Lista de Clusters */}
              <div className="flex-1 overflow-y-auto custom-scrollbar pr-2 space-y-6">
                <div className="flex justify-between items-center sticky top-0 bg-slate-900/90 py-2 backdrop-blur z-10">
                  <h4 className="text-sm font-semibold text-slate-400 uppercase tracking-widest">Macro-Campañas Identificadas</h4>
                  <p className="text-xs font-mono text-fuchsia-400">Tiempo: {results.analysis_time_seconds}s</p>
                </div>
                
                {results.data.clusters.length === 0 ? (
                  <div className="text-center py-12 text-slate-500">
                    <p>No se formó ningún cluster con esos parámetros.</p>
                    <p className="text-xs mt-2">Intenta aumentar el Radio o disminuir la Densidad Mínima.</p>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {results.data.clusters.map((cluster: any, idx: number) => (
                      <motion.div 
                        key={idx}
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ delay: idx * 0.05 }}
                        className="bg-slate-800/30 border border-fuchsia-500/20 rounded-xl p-5 hover:bg-slate-800/50 transition-colors"
                      >
                        <div className="flex justify-between items-start mb-4">
                          <div className="flex items-center gap-2">
                            <div className="p-2 bg-fuchsia-500/10 rounded-lg text-fuchsia-400">
                              <Network size={20} />
                            </div>
                            <div>
                              <h5 className="font-bold text-white">Cluster #{cluster.id}</h5>
                              <p className="text-xs text-slate-400 flex items-center gap-1"><Globe2 size={10}/> {cluster.countries.join(', ')}</p>
                            </div>
                          </div>
                          <div className="text-right">
                            <p className="text-xl font-black text-rose-400">{cluster.total_attacks.toLocaleString()}</p>
                            <p className="text-[10px] text-slate-500 uppercase">Ataques Totales</p>
                          </div>
                        </div>

                        <div className="bg-slate-900/50 rounded-lg p-3 border border-slate-700/50">
                          <p className="text-[10px] font-bold text-slate-400 uppercase mb-2">Proveedores Involucrados (ASN)</p>
                          <div className="space-y-1">
                            {cluster.top_asns.map((asnObj: any, i: number) => (
                              <div key={i} className="flex justify-between items-center text-xs">
                                <span className="font-mono text-slate-300">AS{asnObj.asn}</span>
                                <span className="text-emerald-400">{asnObj.count} nodos</span>
                              </div>
                            ))}
                          </div>
                        </div>
                        
                        <div className="mt-3 flex justify-between text-[10px] text-slate-500">
                          <span>IPs Únicas: {cluster.total_ips}</span>
                          <span>Centroide: {cluster.centroid[0]}°, {cluster.centroid[1]}°</span>
                        </div>
                      </motion.div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
             <div className="h-full flex flex-col items-center justify-center text-slate-600">
               <Network size={64} className="mb-4 opacity-20" />
               <p className="text-lg">Configura el motor DBSCAN</p>
               <p className="text-sm">Se agruparán ataques masivos y se extraerán sus ASN.</p>
             </div>
          )}
        </div>
      </div>
    </div>
  );
}
