import React, { useState } from 'react';
import DataUploader from './components/DataUploader';
import GeolocationPanel from './components/GeolocationPanel';
import SpatialAnalysisPanel from './components/SpatialAnalysisPanel';
import TemporalAnalysisPanel from './components/TemporalAnalysisPanel';
import QueriesDashboardPanel from './components/QueriesDashboardPanel';
import ClusteringPanel from './components/ClusteringPanel';
import FinalDashboard from './components/FinalDashboard';
import { ShieldAlert, DatabaseZap, CheckCircle2, ShieldX, CopyX, CalendarX, ServerCrash, Map, Globe2, MapPin, Network } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

function App() {
  const [step, setStep] = useState<'upload' | 'phase1_stats' | 'geolocate' | 'phase2_stats' | 'phase3' | 'phase4' | 'phase5' | 'phase6' | 'phase7'>('upload');
  const [filename, setFilename] = useState<string>('');
  const [stats, setStats] = useState<any>(null);
  const [geoStats, setGeoStats] = useState<any>(null);

  const handleUploadComplete = (data: any) => {
    setFilename(data.filename);
    setStats(data.stats);
    setStep('phase1_stats');
  };

  const handleGeolocateComplete = (data: any) => {
    setGeoStats(data);
    setStep('phase2_stats');
  };

  const handleSkipToPhase3 = (selectedFilename: string) => {
    setFilename(selectedFilename);
    setStep('phase3');
  };

  return (
    <div className={`relative min-h-screen overflow-hidden bg-slate-950 ${step === 'phase7' ? 'p-0' : 'p-8'}`}>
      {/* Background Particles/Glows */}
      <div className="absolute top-20 left-10 w-72 h-72 bg-blue-600/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute bottom-20 right-10 w-96 h-96 bg-indigo-600/10 rounded-full blur-[150px] pointer-events-none" />

      <motion.header 
        initial={{ y: -50, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.8, ease: "easeOut" }}
        className={`${step === 'phase7' ? 'hidden' : 'mb-16 text-center relative z-10'}`}
      >
        <div className="flex items-center justify-center gap-4 mb-4">
          <div className="relative">
            <div className="absolute inset-0 bg-blue-500 blur-xl opacity-50 animate-pulse" />
            <ShieldAlert size={56} className="text-blue-400 relative z-10" />
          </div>
          <h1 className="text-6xl font-extrabold tracking-tight bg-clip-text text-transparent bg-gradient-to-r from-blue-400 via-indigo-300 to-purple-400 drop-shadow-sm">
            SHIELD IoT
          </h1>
        </div>
        <p className="text-slate-400 text-xl font-light max-w-2xl mx-auto tracking-wide">
          Sistema Avanzado de Detección Espacio-Temporal.
          <br/>
          <span className="text-blue-300 font-medium">
            {step === 'upload' || step === 'phase1_stats' 
              ? 'Fase 1: Preparación y Auditoría del Dataset'
              : 'Fase 2: Geolocalización de Direcciones IP'}
          </span>
        </p>
      </motion.header>

      <main className={step === 'phase7' ? 'w-full h-screen p-0 m-0 relative z-10' : 'max-w-5xl mx-auto relative z-10'}>
        <AnimatePresence mode="wait">
          {step === 'upload' && (
            <motion.div key="uploader" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, y: -20 }} transition={{ duration: 0.5 }}>
              <DataUploader onUploadComplete={handleUploadComplete} onSkipToPhase3={handleSkipToPhase3} />
            </motion.div>
          )}

          {step === 'phase1_stats' && (
            <motion.div 
              key="stats"
              initial={{ opacity: 0, y: 40 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.9 }}
              transition={{ duration: 0.6, type: "spring", bounce: 0.3 }}
              className="glass-panel p-10 relative overflow-hidden"
            >
              <div className="absolute inset-0 bg-gradient-to-b from-transparent via-blue-400/5 to-transparent h-32 animate-scanline pointer-events-none" />

              <div className="text-center mb-12">
                <div className="inline-flex items-center justify-center p-3 bg-green-500/10 rounded-full mb-4 border border-green-500/20">
                  <CheckCircle2 size={32} className="text-green-400" />
                </div>
                <h2 className="text-3xl font-bold text-white mb-2">Auditoría Completada Exitosamente</h2>
                <p className="text-slate-400">El dataset ha sido optimizado y está listo para la Fase 2 (Geolocalización).</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                <StatCard icon={<DatabaseZap />} title="Registros Iniciales" value={stats.initial_total} color="blue" />
                <StatCard icon={<CheckCircle2 />} title="Registros Válidos" value={stats.final_total} color="emerald" isHighlight />
                <StatCard icon={<ShieldX />} title="Nulos Eliminados" value={stats.nulls_removed} color="red" />
                <StatCard icon={<CopyX />} title="Duplicados Eliminados" value={stats.duplicates_removed} color="orange" />
                <StatCard icon={<ServerCrash />} title="IPs Locales Filtradas" value={stats.local_ips_removed} color="amber" />
                <StatCard icon={<CalendarX />} title="Fechas Inválidas" value={stats.invalid_dates_removed} color="purple" />
              </div>

              <div className="mt-12 flex justify-center gap-6">
                <button 
                  onClick={() => setStep('upload')}
                  className="px-8 py-3 bg-slate-800/50 hover:bg-slate-800 text-white font-medium rounded-xl border border-white/10 transition-all duration-300"
                >
                  Reiniciar
                </button>
                <button 
                  onClick={() => setStep('geolocate')}
                  className="px-8 py-3 bg-blue-600 hover:bg-blue-500 text-white font-medium rounded-xl border border-transparent shadow-[0_0_20px_rgba(37,99,235,0.4)] transition-all duration-300 flex items-center gap-2"
                >
                  Continuar a Fase 2 <Map size={20} />
                </button>
              </div>
            </motion.div>
          )}

          {step === 'geolocate' && (
            <motion.div key="geolocate" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <GeolocationPanel filename={filename} onComplete={handleGeolocateComplete} />
            </motion.div>
          )}

          {step === 'phase2_stats' && (
            <motion.div 
              key="geo_stats"
              initial={{ opacity: 0, y: 40 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.9 }}
              transition={{ duration: 0.6, type: "spring", bounce: 0.3 }}
              className="glass-panel p-10 relative overflow-hidden"
            >
              <div className="absolute inset-0 bg-gradient-to-b from-transparent via-blue-400/5 to-transparent h-32 animate-scanline pointer-events-none" />

              <div className="text-center mb-12">
                <div className="inline-flex items-center justify-center p-3 bg-blue-500/10 rounded-full mb-4 border border-blue-500/20 shadow-[0_0_30px_rgba(59,130,246,0.3)]">
                  <Globe2 size={40} className="text-blue-400" />
                </div>
                <h2 className="text-3xl font-bold text-white mb-2">Matriz Espacial Consolidada</h2>
                <p className="text-slate-400">Las IPs han sido mapeadas a coordenadas físicas (Lat/Lon).</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <StatCard icon={<DatabaseZap />} title="IPs Procesadas" value={geoStats.processed_records} color="blue" />
                <StatCard icon={<MapPin />} title="Coordenadas Exitosas" value={geoStats.successful_geolocations} color="emerald" isHighlight />
                <StatCard icon={<ShieldX />} title="IPs Huérfanas" value={geoStats.orphan_records} color="red" />
                <StatCard icon={<Network />} title="Países Únicos" value={geoStats.unique_countries} color="purple" />
              </div>

              <div className="mt-12 text-center">
                <button 
                  onClick={() => setStep('phase3')}
                  className="px-8 py-3 bg-indigo-600 hover:bg-indigo-500 text-white font-bold rounded-xl shadow-[0_0_30px_rgba(79,70,229,0.5)] transition-all duration-300"
                >
                  Siguiente: Fase 3 (Indexación Espacial)
                </button>
              </div>
            </motion.div>
          )}

          {step === 'phase3' && (
            <motion.div key="phase3" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <SpatialAnalysisPanel filename={filename} />
              <div className="mt-12 text-center">
                <button 
                  onClick={() => setStep('phase4')}
                  className="px-8 py-3 bg-rose-600 hover:bg-rose-500 text-white font-bold rounded-xl shadow-[0_0_30px_rgba(225,29,72,0.5)] transition-all duration-300"
                >
                  Siguiente: Fase 4 (Análisis Temporal)
                </button>
              </div>
            </motion.div>
          )}

          {step === 'phase4' && (
            <motion.div key="phase4" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <TemporalAnalysisPanel />
              <div className="mt-12 text-center">
                <button 
                  onClick={() => setStep('phase5')}
                  className="px-8 py-3 bg-emerald-600 hover:bg-emerald-500 text-white font-bold rounded-xl shadow-[0_0_30px_rgba(16,185,129,0.5)] transition-all duration-300"
                >
                  Siguiente: Fase 5 (API de Consultas)
                </button>
              </div>
            </motion.div>
          )}

          {step === 'phase5' && (
            <motion.div key="phase5" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <QueriesDashboardPanel />
              <div className="mt-12 text-center">
                <button 
                  onClick={() => setStep('phase6')}
                  className="px-8 py-3 bg-fuchsia-600 hover:bg-fuchsia-500 text-white font-bold rounded-xl shadow-[0_0_30px_rgba(192,38,211,0.5)] transition-all duration-300"
                >
                  Siguiente: Fase 6 (Clustering DBSCAN)
                </button>
              </div>
            </motion.div>
          )}

          {step === 'phase6' && (
            <motion.div key="phase6" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <ClusteringPanel />
              <div className="mt-12 text-center">
                <button 
                  onClick={() => setStep('phase7')}
                  className="px-8 py-3 bg-indigo-600 hover:bg-indigo-500 text-white font-bold rounded-xl shadow-[0_0_30px_rgba(79,70,229,0.5)] transition-all duration-300"
                >
                  Siguiente: Dashboard Final (SOC)
                </button>
              </div>
            </motion.div>
          )}

          {step === 'phase7' && (
            <motion.div key="phase7" initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: 0.5 }}>
              <FinalDashboard />
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}

function StatCard({ icon, title, value, color, isHighlight = false }: { icon: React.ReactNode, title: string, value: number, color: string, isHighlight?: boolean }) {
  const colorMap: Record<string, { bg: string, text: string, border: string, glow: string }> = {
    blue: { bg: 'bg-blue-500/10', text: 'text-blue-400', border: 'border-blue-500/20', glow: 'shadow-[0_0_20px_rgba(59,130,246,0.15)]' },
    emerald: { bg: 'bg-emerald-500/10', text: 'text-emerald-400', border: 'border-emerald-500/30', glow: 'shadow-[0_0_30px_rgba(16,185,129,0.2)]' },
    red: { bg: 'bg-red-500/5', text: 'text-red-400', border: 'border-red-500/10', glow: '' },
    orange: { bg: 'bg-orange-500/5', text: 'text-orange-400', border: 'border-orange-500/10', glow: '' },
    amber: { bg: 'bg-amber-500/5', text: 'text-amber-400', border: 'border-amber-500/10', glow: '' },
    purple: { bg: 'bg-purple-500/5', text: 'text-purple-400', border: 'border-purple-500/10', glow: '' },
  };

  const style = colorMap[color];

  return (
    <motion.div 
      whileHover={{ y: -4, scale: 1.02 }}
      transition={{ type: "spring", stiffness: 300 }}
      className={`relative p-6 rounded-2xl border flex flex-col justify-center items-center text-center transition-all duration-300
        ${isHighlight ? 'bg-slate-800/80 backdrop-blur-md' : 'bg-slate-900/40'} 
        ${style.border} ${style.glow} hover:shadow-lg`}
    >
      <div className={`p-3 rounded-xl mb-4 ${style.bg} ${style.text}`}>
        {React.cloneElement(icon as React.ReactElement, { size: 28 })}
      </div>
      <p className="text-slate-400 text-xs font-semibold uppercase tracking-widest mb-2">{title}</p>
      <p className={`text-4xl font-extrabold tracking-tight ${style.text}`}>
        {value.toLocaleString()}
      </p>
    </motion.div>
  );
}

export default App;
