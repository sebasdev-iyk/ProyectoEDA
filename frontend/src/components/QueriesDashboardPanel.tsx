import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Terminal, Crosshair, Map, Activity, ShieldAlert, Navigation2, Zap, Server } from 'lucide-react';

export default function QueriesDashboardPanel() {
  const [activeTab, setActiveTab] = useState<'knn' | 'hotspots'>('knn');
  
  // k-NN State
  const [lat, setLat] = useState<string>('40.7128');
  const [lon, setLon] = useState<string>('-74.0060');
  const [kValue, setKValue] = useState<string>('5');
  const [knnResults, setKnnResults] = useState<any>(null);
  
  // Hotspots State
  const [cellSize, setCellSize] = useState<string>('5.0');
  const [topN, setTopN] = useState<string>('10');
  const [hotspotResults, setHotspotResults] = useState<any>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const executeKnn = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/spatial/knn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lat: parseFloat(lat),
          lon: parseFloat(lon),
          k: parseInt(kValue)
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);
      setKnnResults(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const executeHotspots = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`http://localhost:8000/api/v1/spatial/hotspots?cell_size=${cellSize}&top_n=${topN}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);
      setHotspotResults(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="w-full max-w-6xl mx-auto space-y-6">
      <div className="glass-panel p-6 relative overflow-hidden flex justify-between items-center">
        <div className="absolute inset-0 bg-emerald-500 blur-[100px] opacity-10 pointer-events-none" />
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-3">
            <Terminal className="text-emerald-400" /> Fase 5: API de Consultas Espaciales
          </h2>
          <p className="text-slate-400 mt-1 text-sm">
            Capa de servicios web para extracción ágil de métricas matemáticas (k-NN y Grid Files).
          </p>
        </div>
        <div className="flex bg-slate-900/80 rounded-xl p-1 border border-slate-700">
          <button 
            onClick={() => setActiveTab('knn')}
            className={`px-6 py-2 rounded-lg text-sm font-bold transition-all ${activeTab === 'knn' ? 'bg-emerald-600 text-white shadow-lg' : 'text-slate-400 hover:text-white'}`}
          >
            Vecinos Cercanos (k-NN)
          </button>
          <button 
            onClick={() => setActiveTab('hotspots')}
            className={`px-6 py-2 rounded-lg text-sm font-bold transition-all ${activeTab === 'hotspots' ? 'bg-amber-600 text-white shadow-lg' : 'text-slate-400 hover:text-white'}`}
          >
            Hotspots Geométricos
          </button>
        </div>
      </div>

      <AnimatePresence mode="wait">
        {activeTab === 'knn' ? (
          <motion.div key="knn" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="glass-panel p-6 lg:col-span-1 space-y-6 border-t-4 border-emerald-500">
              <h3 className="text-lg font-bold text-white flex items-center gap-2"><Navigation2 size={18} className="text-emerald-400"/> Parámetros k-NN</h3>
              
              <div className="space-y-4">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Latitud Objetivo</label>
                  <input type="number" value={lat} onChange={e => setLat(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-emerald-500 outline-none" />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Longitud Objetivo</label>
                  <input type="number" value={lon} onChange={e => setLon(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-emerald-500 outline-none" />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Cantidad de Vecinos (K)</label>
                  <input type="number" value={kValue} onChange={e => setKValue(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-emerald-500 outline-none" />
                </div>
                
                <button
                  onClick={executeKnn}
                  disabled={isLoading}
                  className="w-full py-3 mt-4 bg-emerald-600 hover:bg-emerald-500 text-white font-bold rounded-lg shadow-[0_0_15px_rgba(16,185,129,0.3)] flex justify-center items-center gap-2 disabled:opacity-50 transition-all"
                >
                  {isLoading ? 'Calculando Heap...' : <><Zap size={18} /> Ejecutar Búsqueda</>}
                </button>
                {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
              </div>
            </div>

            <div className="glass-panel p-6 lg:col-span-2 min-h-[400px]">
              {knnResults ? (
                <div className="space-y-4 h-full flex flex-col">
                  <div className="flex justify-between items-end border-b border-slate-800 pb-4">
                    <div>
                      <h4 className="text-lg font-bold text-white">Los {kValue} Atacantes Más Próximos</h4>
                      <p className="text-xs text-slate-400">Algoritmo Priority Queue (Max-Heap) ejecutado.</p>
                    </div>
                    <p className="text-sm font-mono text-emerald-400">{knnResults.search_time_seconds}s</p>
                  </div>
                  
                  <div className="flex-1 overflow-y-auto custom-scrollbar">
                    <table className="w-full text-left text-sm text-slate-300">
                      <thead className="text-xs text-slate-400 uppercase bg-slate-900/80 sticky top-0">
                        <tr>
                          <th className="px-4 py-3">Rango</th>
                          <th className="px-4 py-3">Distancia (km)</th>
                          <th className="px-4 py-3">IP Atacante</th>
                          <th className="px-4 py-3">Ubicación</th>
                          <th className="px-4 py-3">Ataque</th>
                        </tr>
                      </thead>
                      <tbody>
                        {knnResults.results.map((r: any, idx: number) => (
                          <tr key={idx} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                            <td className="px-4 py-3 font-bold text-slate-500">#{idx + 1}</td>
                            <td className="px-4 py-3 text-emerald-400 font-mono">{r.distance_km}</td>
                            <td className="px-4 py-3 font-mono">{r['Src IP']}</td>
                            <td className="px-4 py-3">{r.City || 'N/A'}, {r.Country}</td>
                            <td className="px-4 py-3"><span className="text-xs bg-slate-800 px-2 py-1 rounded text-slate-300 border border-slate-700">{r.Label}</span></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center text-slate-600">
                  <Crosshair size={48} className="mb-4 opacity-20" />
                  <p>Inicia una consulta k-NN</p>
                </div>
              )}
            </div>
          </motion.div>
        ) : (
          <motion.div key="hotspots" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="glass-panel p-6 lg:col-span-1 space-y-6 border-t-4 border-amber-500">
              <h3 className="text-lg font-bold text-white flex items-center gap-2"><Map size={18} className="text-amber-400"/> Parámetros de Grid File</h3>
              
              <div className="space-y-4">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Tamaño de Celda (Grados)</label>
                  <input type="number" value={cellSize} step="0.5" onChange={e => setCellSize(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-amber-500 outline-none" />
                  <p className="text-[10px] text-slate-500 mt-1">Recomendado: 5.0 (Aprox. 550km x 550km)</p>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Top Zonas a Mostrar</label>
                  <input type="number" value={topN} onChange={e => setTopN(e.target.value)} className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-amber-500 outline-none" />
                </div>
                
                <button
                  onClick={executeHotspots}
                  disabled={isLoading}
                  className="w-full py-3 mt-4 bg-amber-600 hover:bg-amber-500 text-white font-bold rounded-lg shadow-[0_0_15px_rgba(245,158,11,0.3)] flex justify-center items-center gap-2 disabled:opacity-50 transition-all"
                >
                  {isLoading ? 'Mapeando Grid...' : <><Server size={18} /> Escanear Hotspots</>}
                </button>
                {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
              </div>
            </div>

            <div className="glass-panel p-6 lg:col-span-2 min-h-[400px]">
              {hotspotResults ? (
                <div className="space-y-4 h-full flex flex-col">
                  <div className="flex justify-between items-end border-b border-slate-800 pb-4">
                    <div>
                      <h4 className="text-lg font-bold text-white">Zonas de Máxima Densidad (Hotspots)</h4>
                      <p className="text-xs text-slate-400">Algoritmo de Hash Multidimensional (Grid File).</p>
                    </div>
                    <p className="text-sm font-mono text-amber-400">{hotspotResults.analysis_time_seconds}s</p>
                  </div>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 overflow-y-auto custom-scrollbar pr-2 pb-2">
                    {hotspotResults.hotspots.map((hs: any, idx: number) => (
                      <div key={idx} className="bg-slate-900/50 border border-slate-700/50 rounded-xl p-4 relative overflow-hidden">
                        <div className="absolute top-0 right-0 p-2 opacity-10">
                          <ShieldAlert size={48} className="text-amber-500" />
                        </div>
                        <div className="flex justify-between items-start mb-3">
                          <span className="text-2xl font-black text-amber-500">#{idx + 1}</span>
                          <div className="text-right">
                            <p className="text-xs text-slate-400 uppercase">Ataques</p>
                            <p className="text-xl font-bold text-white">{hs.attack_count}</p>
                          </div>
                        </div>
                        <div className="space-y-2">
                          <p className="text-xs text-slate-400 font-mono">Centro: {hs.grid_center_lat}°, {hs.grid_center_lon}°</p>
                          <p className="text-xs text-slate-300"><span className="text-slate-500">Ataque Top:</span> {hs.predominant_attack}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center text-slate-600">
                  <Map size={48} className="mb-4 opacity-20" />
                  <p>Inicia un escaneo de cuadrículas globales</p>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
