import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Database, Search, Target, Map, Zap, Clock, ShieldAlert } from 'lucide-react';

interface SpatialAnalysisPanelProps {
  filename: string;
}

export default function SpatialAnalysisPanel({ filename }: SpatialAnalysisPanelProps) {
  const [isBuilding, setIsBuilding] = useState(false);
  const [treeStats, setTreeStats] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  // Search state
  const [lat, setLat] = useState<string>('40.7128'); // Default NY
  const [lon, setLon] = useState<string>('-74.0060');
  const [radius, setRadius] = useState<string>('500');
  
  const [isSearching, setIsSearching] = useState(false);
  const [searchResults, setSearchResults] = useState<any>(null);

  const buildTree = async () => {
    setIsBuilding(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/spatial/build-tree', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);
      setTreeStats(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsBuilding(false);
    }
  };

  const handleSearch = async () => {
    setIsSearching(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/spatial/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lat: parseFloat(lat),
          lon: parseFloat(lon),
          radius_km: parseFloat(radius)
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);
      setSearchResults(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <div className="w-full max-w-5xl mx-auto space-y-8">
      {/* HEADER SECTION */}
      <div className="glass-panel p-8 text-center relative overflow-hidden">
        <div className="absolute inset-0 bg-indigo-500 blur-[100px] opacity-10 pointer-events-none" />
        <h2 className="text-3xl font-bold text-white mb-2 flex items-center justify-center gap-3">
          <Database className="text-indigo-400" /> Fase 3: Motor KD-Tree en Memoria
        </h2>
        <p className="text-slate-400">
          Implementación matemática pura de particionamiento espacial para consultas O(log N).
        </p>

        {error && (
          <div className="mt-4 p-4 bg-red-500/10 border border-red-500/20 rounded-xl text-red-400">
            {error}
          </div>
        )}

        {!treeStats ? (
          <div className="mt-8">
            <button
              onClick={buildTree}
              disabled={isBuilding}
              className="px-8 py-4 bg-indigo-600 hover:bg-indigo-500 text-white font-bold rounded-xl transition-all shadow-[0_0_30px_rgba(79,70,229,0.4)] disabled:opacity-50"
            >
              {isBuilding ? 'Construyendo Árbol Espacial...' : 'Inicializar KD-Tree'}
            </button>
          </div>
        ) : (
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="mt-6 flex justify-center gap-6">
            <div className="px-6 py-3 bg-slate-900/50 rounded-xl border border-indigo-500/20">
              <p className="text-sm text-slate-400 uppercase tracking-wider mb-1">Nodos Indexados</p>
              <p className="text-2xl font-bold text-indigo-400">{treeStats.tree_size.toLocaleString()}</p>
            </div>
            <div className="px-6 py-3 bg-slate-900/50 rounded-xl border border-emerald-500/20">
              <p className="text-sm text-slate-400 uppercase tracking-wider mb-1">Tiempo de Construcción</p>
              <p className="text-2xl font-bold text-emerald-400">{treeStats.build_time_seconds}s</p>
            </div>
          </motion.div>
        )}
      </div>

      {/* SEARCH SECTION */}
      {treeStats && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          
          {/* CONTROL PANEL */}
          <div className="glass-panel p-6 lg:col-span-1 space-y-6">
            <h3 className="text-xl font-semibold text-white flex items-center gap-2 mb-6">
              <Target size={20} className="text-blue-400" /> Parámetros de Búsqueda
            </h3>
            
            <div>
              <label className="block text-sm text-slate-400 mb-2">Latitud (Y)</label>
              <input 
                type="number" value={lat} onChange={e => setLat(e.target.value)}
                className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm text-slate-400 mb-2">Longitud (X)</label>
              <input 
                type="number" value={lon} onChange={e => setLon(e.target.value)}
                className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm text-slate-400 mb-2">Radio de Búsqueda (km)</label>
              <input 
                type="number" value={radius} onChange={e => setRadius(e.target.value)}
                className="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-blue-500"
              />
            </div>

            <button
              onClick={handleSearch}
              disabled={isSearching}
              className="w-full py-3 bg-blue-600 hover:bg-blue-500 text-white font-medium rounded-lg transition-all shadow-[0_0_15px_rgba(37,99,235,0.3)] flex justify-center items-center gap-2"
            >
              {isSearching ? <span className="animate-pulse">Buscando...</span> : <><Search size={18} /> Escanear Área</>}
            </button>
          </div>

          {/* RESULTS PANEL */}
          <div className="glass-panel p-6 lg:col-span-2 relative">
            {searchResults ? (
              <div className="space-y-6">
                <div className="flex justify-between items-center border-b border-slate-800 pb-4">
                  <div>
                    <h3 className="text-xl font-semibold text-white">Resultados de Proximidad</h3>
                    <p className="text-sm text-slate-400">Ataques dentro de {radius}km de distancia.</p>
                  </div>
                  <div className="text-right">
                    <div className="flex items-center gap-2 text-emerald-400 font-mono">
                      <Clock size={16} /> {searchResults.search_time_seconds}s
                    </div>
                    <div className="flex items-center gap-2 text-blue-400 font-mono">
                      <Zap size={16} /> {searchResults.total_found} detectados
                    </div>
                  </div>
                </div>

                <div className="overflow-x-auto max-h-[400px] overflow-y-auto custom-scrollbar">
                  {searchResults.results.length > 0 ? (
                    <table className="w-full text-left text-sm text-slate-300">
                      <thead className="text-xs text-slate-400 uppercase bg-slate-900/80 sticky top-0">
                        <tr>
                          <th className="px-4 py-3">Distancia</th>
                          <th className="px-4 py-3">IP Origen</th>
                          <th className="px-4 py-3">Ciudad / País</th>
                          <th className="px-4 py-3">Ataque</th>
                        </tr>
                      </thead>
                      <tbody>
                        {searchResults.results.map((r: any, idx: number) => (
                          <tr key={idx} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                            <td className="px-4 py-3 text-emerald-400 font-mono">{r.distance_km} km</td>
                            <td className="px-4 py-3 font-mono">{r['Src IP']}</td>
                            <td className="px-4 py-3">{r.City || 'N/A'}, {r.Country || 'N/A'}</td>
                            <td className="px-4 py-3">
                              <span className="px-2 py-1 rounded bg-red-500/10 text-red-400 text-xs border border-red-500/20">
                                {r.Label}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  ) : (
                     <div className="h-40 flex flex-col items-center justify-center text-slate-500">
                       <ShieldAlert size={40} className="mb-2 opacity-50" />
                       <p>No se encontraron ataques en este radio.</p>
                     </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="h-full min-h-[300px] flex flex-col items-center justify-center text-slate-600">
                <Map size={64} className="mb-4 opacity-20" />
                <p className="text-lg">Ingresa coordenadas y escanea el área</p>
                <p className="text-sm">El KD-Tree buscará los vectores de ataque más cercanos.</p>
              </div>
            )}
          </div>
        </motion.div>
      )}
    </div>
  );
}
