import React, { useState, useEffect, useMemo, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ShieldAlert, ShieldCheck, Activity, MapPin, Zap, Settings2, Play, Pause, FastForward, Clock, Crosshair, Terminal as TerminalIcon, SkipBack, SkipForward } from 'lucide-react';
import { MapContainer, TileLayer, CircleMarker, Popup, useMapEvents, Circle, Polyline } from 'react-leaflet';
import { AreaChart, Area, XAxis, YAxis, Tooltip as RechartsTooltip, ResponsiveContainer, ReferenceLine } from 'recharts';
import 'leaflet/dist/leaflet.css';

// Componente para manejar clicks en el mapa
function MapInteraction({ onMapClick }: { onMapClick: (lat: float, lon: float) => void }) {
  useMapEvents({
    click(e) {
      onMapClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export default function FinalDashboard() {
  const [timeline, setTimeline] = useState<any[]>([]);
  const [bounds, setBounds] = useState<{min_time: string, max_time: string} | null>(null);
  
  const [virtualTime, setVirtualTime] = useState<Date | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<number>(1);
  
  // Controles
  const [epsKm, setEpsKm] = useState<number>(100);
  const [minSamples, setMinSamples] = useState<number>(15);
  const [windowMinutes, setWindowMinutes] = useState<number>(15);
  const [protocol, setProtocol] = useState<string>("ALL");
  const [country, setCountry] = useState<string>("ALL");
  
  // Resultados
  const [telemetry, setTelemetry] = useState<any>(null);
  const [loadingTimeline, setLoadingTimeline] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Radar k-NN
  const [radarData, setRadarData] = useState<any>(null);
  const [isScanning, setIsScanning] = useState(false);

  const timerRef = useRef<NodeJS.Timeout | null>(null);
  const feedEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll del feed
  useEffect(() => {
    if (feedEndRef.current) {
      feedEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [telemetry?.raw_feed]);

  useEffect(() => {
    const fetchTimeline = async () => {
      try {
        const res = await fetch('http://localhost:8000/api/v1/dashboard/master/timeline');
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        setTimeline(json.timeline);
        
        if (json.timeline.length > 0) {
          const firstTime = json.timeline[0].time;
          const lastTime = json.timeline[json.timeline.length - 1].time;
          setBounds({ min_time: firstTime, max_time: lastTime });
          
          const maxPeak = [...json.timeline].sort((a, b) => b.attacks - a.attacks)[0];
          setVirtualTime(new Date(maxPeak.time));
        }
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoadingTimeline(false);
      }
    };
    fetchTimeline();
  }, []);

  useEffect(() => {
    if (isPlaying && virtualTime && bounds) {
      timerRef.current = setInterval(() => {
        setVirtualTime(prev => {
          if (!prev) return prev;
          const nextTime = new Date(prev.getTime() + (5 * 60000 * speed));
          if (nextTime > new Date(bounds.max_time)) {
            setIsPlaying(false);
            return new Date(bounds.max_time);
          }
          return nextTime;
        });
      }, 1000);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isPlaying, speed, bounds]);

  useEffect(() => {
    if (!virtualTime) return;
    
    const analyzeWindow = async () => {
      try {
        const startTime = new Date(virtualTime.getTime() - windowMinutes * 60000);
        
        const offset = virtualTime.getTimezoneOffset() * 60000;
        const localVTime = new Date(virtualTime.getTime() - offset).toISOString().slice(0, -1);
        const localStartTime = new Date(startTime.getTime() - offset).toISOString().slice(0, -1);

        const res = await fetch('http://localhost:8000/api/v1/dashboard/master/analyze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            start_time_iso: localStartTime,
            end_time_iso: localVTime,
            eps_km: epsKm,
            min_samples: minSamples,
            protocol,
            country
          })
        });
        const json = await res.json();
        if (res.ok) setTelemetry(json);
      } catch (e) {
        console.error("Analyze error", e);
      }
    };
    
    analyzeWindow();
  }, [virtualTime, epsKm, minSamples, windowMinutes, protocol, country]);

  const handleMapClick = async (lat: number, lon: number) => {
    setIsScanning(true);
    setRadarData(null);
    try {
      const res = await fetch('http://localhost:8000/api/v1/dashboard/master/radar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lat, lon, k: 50 })
      });
      const json = await res.json();
      if (res.ok) {
        setRadarData(json);
        // Desaparecer el radar después de 6 segundos
        setTimeout(() => setRadarData(null), 6000);
      }
    } catch(e) {
      console.error(e);
    } finally {
      setIsScanning(false);
    }
  };

  const mapPoints = useMemo(() => {
    return telemetry?.map_points || [];
  }, [telemetry]);

  if (loadingTimeline) {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center bg-slate-950">
        <div className="w-16 h-16 border-4 border-indigo-500/30 border-t-indigo-500 rounded-full animate-spin" />
        <p className="text-indigo-400 font-mono animate-pulse mt-4">Inicializando Master SOC Geoportal...</p>
      </div>
    );
  }

  const offset = virtualTime ? virtualTime.getTimezoneOffset() * 60000 : 0;
  const localVTimeStr = virtualTime ? new Date(virtualTime.getTime() - offset).toISOString().slice(0, 16) : '';
  const currentDisplayTime = localVTimeStr.split('T')[1];

  return (
    <div className="relative w-full h-screen overflow-hidden bg-slate-950">
      
      {/* MAPA DE FONDO */}
      <div className="absolute inset-0 z-0">
        <MapContainer 
          center={[20, 0]} 
          zoom={2} 
          style={{ height: '100%', width: '100%', backgroundColor: '#0f172a' }}
          zoomControl={false}
          minZoom={2}
        >
          <TileLayer url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
          <MapInteraction onMapClick={handleMapClick} />
          
          {(telemetry?.map_points || []).map((p: any, i: number) => {
            if (p.type === 'cluster') {
              return (
                <CircleMarker 
                  key={`cluster-${i}`}
                  center={[p.lat, p.lon]} 
                  radius={18} 
                  pathOptions={{ color: '#f43f5e', fillColor: '#f43f5e', fillOpacity: 0.5, weight: 2 }}
                >
                  <Popup className="custom-popup">
                    <div className="font-mono text-xs">
                      <strong className="text-rose-600 block mb-1">🔥 Botnet Detectada</strong>
                      <span className="text-slate-800">{p.label}</span><br/>
                      <span className="text-slate-500">Ataques en bloque: {p.weight}</span>
                    </div>
                  </Popup>
                </CircleMarker>
              );
            } else {
              return (
                <CircleMarker 
                  key={`noise-${i}`}
                  center={[p.lat, p.lon]} 
                  radius={3} 
                  pathOptions={{ color: '#3b82f6', fillColor: '#3b82f6', fillOpacity: 0.6, weight: 0 }}
                />
              );
            }
          })}

          {/* DIBUJO DEL RADAR K-NN */}
          {radarData && (
            <>
              <Circle 
                center={radarData.radar_center}
                radius={radarData.radius_km * 1000} // Convertir a metros
                pathOptions={{ color: '#10b981', fillColor: '#10b981', fillOpacity: 0.1, weight: 1, dashArray: '5, 5' }}
              />
              <CircleMarker 
                center={radarData.radar_center}
                radius={6}
                pathOptions={{ color: '#10b981', fillColor: '#10b981', fillOpacity: 1 }}
              >
                <Popup className="custom-popup">
                  <div className="font-mono text-xs text-slate-800">
                    <strong>Búsqueda Espacial (k-NN)</strong><br/>
                    Radio Expansión: {radarData.radius_km} km<br/>
                    Ataques Encontrados: {radarData.points.length}
                  </div>
                </Popup>
              </CircleMarker>
              {radarData.points.map((pt: any, idx: number) => (
                <Polyline 
                  key={`knn-line-${idx}`}
                  positions={[radarData.radar_center, [pt.lat, pt.lon]]}
                  pathOptions={{ color: '#34d399', weight: 1, opacity: 0.5, dashArray: '3, 3' }}
                />
              ))}
            </>
          )}
        </MapContainer>
        
        {isPlaying && <div className="absolute inset-0 bg-emerald-500/5 pointer-events-none animate-pulse z-10" />}
        {isScanning && <div className="absolute inset-0 bg-emerald-500/10 pointer-events-none z-10" style={{ animation: 'ping 1s cubic-bezier(0, 0, 0.2, 1) infinite' }} />}
      </div>

      {/* REPRODUCTOR SUPERIOR */}
      <div className="absolute top-4 left-1/2 transform -translate-x-1/2 z-20 w-11/12 max-w-4xl">
        <div className="glass-panel p-4 flex flex-col gap-4 border-b-4 border-indigo-500 backdrop-blur-md bg-slate-950/70 shadow-2xl">
          <div className="flex flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-4">
              <button 
                onClick={() => {
                  if (virtualTime && bounds) {
                    const nextTime = new Date(virtualTime.getTime() - (15 * 60000));
                    setVirtualTime(nextTime < new Date(bounds.min_time) ? new Date(bounds.min_time) : nextTime);
                  }
                }}
                className="w-10 h-10 rounded-full flex items-center justify-center transition-all bg-slate-800 text-slate-300 hover:text-white hover:bg-slate-700"
              >
                <SkipBack size={16} />
              </button>

              <button 
                onClick={() => setIsPlaying(!isPlaying)}
                className={`w-12 h-12 rounded-full flex items-center justify-center transition-all ${isPlaying ? 'bg-rose-500/20 text-rose-500 border border-rose-500/50' : 'bg-emerald-500 text-white shadow-[0_0_15px_rgba(16,185,129,0.5)] hover:scale-105'}`}
              >
                {isPlaying ? <Pause size={20} fill="currentColor" /> : <Play size={20} fill="currentColor" className="ml-1" />}
              </button>

              <button 
                onClick={() => {
                  if (virtualTime && bounds) {
                    const nextTime = new Date(virtualTime.getTime() + (15 * 60000));
                    setVirtualTime(nextTime > new Date(bounds.max_time) ? new Date(bounds.max_time) : nextTime);
                  }
                }}
                className="w-10 h-10 rounded-full flex items-center justify-center transition-all bg-slate-800 text-slate-300 hover:text-white hover:bg-slate-700"
              >
                <SkipForward size={16} />
              </button>
              
              <div className="ml-2">
                <p className="text-[10px] text-slate-400 font-bold uppercase tracking-widest flex items-center gap-1"><Clock size={10}/> Reloj SOC Activo</p>
                <p className="text-2xl font-mono font-black text-white drop-shadow-md">{localVTimeStr.replace('T', ' ')}</p>
              </div>
            </div>

            <div className="flex bg-slate-900/80 rounded-xl p-1 border border-slate-700">
              {[1, 5, 10, 60].map(s => (
                <button 
                  key={s}
                  onClick={() => setSpeed(s)}
                  className={`px-3 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1 ${speed === s ? 'bg-indigo-600 text-white shadow-[0_0_10px_rgba(79,70,229,0.5)]' : 'text-slate-400 hover:text-white'}`}
                >
                  x{s} <FastForward size={10}/>
                </button>
              ))}
            </div>
          </div>
          
          {/* CONTROL MANUAL (SCRUBBER) */}
          {bounds && (
            <div className="w-full flex items-center gap-4 mt-2">
              <span className="text-[10px] font-mono text-slate-500">{bounds.min_time.split('T')[1].slice(0,5)}</span>
              <input 
                type="range" 
                min={new Date(bounds.min_time).getTime()} 
                max={new Date(bounds.max_time).getTime()} 
                step={5 * 60000} 
                value={virtualTime ? virtualTime.getTime() : 0}
                onChange={(e) => {
                  setIsPlaying(false);
                  setVirtualTime(new Date(Number(e.target.value)));
                }}
                className="flex-1 accent-indigo-500 h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer"
              />
              <span className="text-[10px] font-mono text-slate-500">{bounds.max_time.split('T')[1].slice(0,5)}</span>
            </div>
          )}
        </div>
      </div>

      {/* PANEL IZQUIERDO: CONFIGURACIONES GLOBALES */}
      <div className="absolute top-28 left-4 z-20 w-72 space-y-4 max-h-[calc(100vh-200px)] overflow-y-auto custom-scrollbar pr-2">
        <div className="glass-panel p-5 border-l-4 border-indigo-500 backdrop-blur-md bg-slate-950/80 shadow-2xl">
          <h3 className="text-sm font-bold text-white mb-4 flex items-center gap-2"><Settings2 size={16} className="text-indigo-400"/> Calibración de Motor</h3>
          
          <div className="space-y-5">
            <div>
              <div className="flex justify-between mb-1">
                <label className="text-[10px] font-bold text-slate-300 uppercase">Filtro Protocolo</label>
              </div>
              <select 
                value={protocol} 
                onChange={(e) => setProtocol(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700 text-xs text-white p-2 rounded focus:border-indigo-500 outline-none"
              >
                <option value="ALL">Todos los Protocolos</option>
                <option value="TCP">TCP</option>
                <option value="UDP">UDP</option>
                <option value="ICMP">ICMP</option>
              </select>
            </div>
            
            <div>
              <div className="flex justify-between mb-1">
                <label className="text-[10px] font-bold text-slate-300 uppercase">Radio KD-Tree (Eps)</label>
                <span className="text-[10px] text-indigo-400 font-mono font-bold">{epsKm} km</span>
              </div>
              <input type="range" min="10" max="1000" step="10" value={epsKm} onChange={(e) => setEpsKm(Number(e.target.value))} className="w-full accent-indigo-500" />
            </div>
            
            <div>
              <div className="flex justify-between mb-1">
                <label className="text-[10px] font-bold text-slate-300 uppercase">Densidad (MinPts)</label>
                <span className="text-[10px] text-indigo-400 font-mono font-bold">{minSamples} act</span>
              </div>
              <input type="range" min="2" max="100" step="1" value={minSamples} onChange={(e) => setMinSamples(Number(e.target.value))} className="w-full accent-indigo-500" />
            </div>

            <div>
              <div className="flex justify-between mb-1">
                <label className="text-[10px] font-bold text-slate-300 uppercase">Ventana Temporal</label>
                <span className="text-[10px] text-indigo-400 font-mono font-bold">{windowMinutes} min</span>
              </div>
              <input type="range" min="5" max="120" step="5" value={windowMinutes} onChange={(e) => setWindowMinutes(Number(e.target.value))} className="w-full accent-indigo-500" />
            </div>
          </div>
        </div>

        {/* FEED DE AMENAZAS EN VIVO (TERMINAL) */}
        <div className="glass-panel p-0 border border-slate-700 backdrop-blur-md bg-black/80 shadow-2xl flex flex-col h-64 overflow-hidden relative">
          <div className="bg-slate-900 p-2 border-b border-slate-800 flex items-center justify-between">
            <span className="text-[10px] font-mono text-emerald-500 flex items-center gap-2"><TerminalIcon size={12}/> root@shield-soc:~</span>
            <span className="text-[9px] text-slate-500 animate-pulse">LIVE FEED</span>
          </div>
          <div className="flex-1 overflow-y-auto p-3 font-mono text-[9px] leading-relaxed custom-scrollbar space-y-1">
            {(!telemetry?.raw_feed || telemetry.raw_feed.length === 0) ? (
              <span className="text-slate-600">Waiting for traffic...</span>
            ) : (
              <AnimatePresence>
                {telemetry.raw_feed.map((log: any, idx: number) => (
                  <motion.div 
                    initial={{ opacity: 0, x: -10 }} 
                    animate={{ opacity: 1, x: 0 }} 
                    key={`log-${idx}`}
                    className="border-b border-slate-900/50 pb-1"
                  >
                    <span className="text-slate-500">[{log.timestamp.split(' ')[1]}]</span>{' '}
                    <span className={log.protocol === 'TCP' ? 'text-blue-400' : log.protocol === 'UDP' ? 'text-emerald-400' : 'text-orange-400'}>{log.protocol}</span>{' '}
                    <span className="text-rose-400 font-bold">{log.ip}</span>{' '}
                    <span className="text-slate-400">({log.country})</span>{' '}
                    <span className="text-slate-600">→ BLOCKED</span>
                  </motion.div>
                ))}
              </AnimatePresence>
            )}
            <div ref={feedEndRef} />
          </div>
        </div>
      </div>

      {/* PANEL DERECHO: ALERTAS Y MÉTRICAS */}
      <div className="absolute top-28 right-4 z-20 w-80 space-y-4">
        <div className="flex gap-4">
          <div className="glass-panel p-4 flex-1 border-b-2 border-blue-500 backdrop-blur-md bg-slate-950/80 shadow-2xl">
            <p className="text-[9px] text-blue-400 uppercase font-bold tracking-widest leading-tight">Ataques Procesados</p>
            <p className="text-2xl font-black text-white mt-1">{(telemetry?.active_attacks || 0).toLocaleString()}</p>
          </div>
          <div className="glass-panel p-4 flex-1 border-b-2 border-rose-500 backdrop-blur-md bg-slate-950/80 shadow-2xl relative overflow-hidden">
            {telemetry?.active_clusters > 0 && <div className="absolute inset-0 bg-rose-500/20 animate-pulse pointer-events-none" />}
            <p className="text-[9px] text-rose-400 uppercase font-bold tracking-widest leading-tight">Botnets Activas</p>
            <p className="text-2xl font-black text-rose-400 mt-1">{telemetry?.active_clusters || 0}</p>
          </div>
        </div>

        <div className="glass-panel p-5 flex flex-col h-[320px] backdrop-blur-md bg-slate-950/80 border-r-2 border-indigo-500 shadow-2xl">
          <div className="flex justify-between items-end mb-3 border-b border-slate-800 pb-2">
            <h3 className="text-sm font-bold text-white flex items-center gap-2"><ShieldAlert size={16} className="text-rose-500"/> Notificaciones SOC</h3>
            <p className="text-[9px] font-mono text-slate-500">{(telemetry?.analysis_time_seconds || 0).toFixed(3)}s lat.</p>
          </div>
          
          <div className="flex-1 overflow-y-auto custom-scrollbar space-y-3 pr-2">
            {(!telemetry || telemetry.alerts.length === 0) ? (
              <div className="h-full flex flex-col items-center justify-center text-slate-500">
                <ShieldCheck size={32} className="opacity-20 mb-2" />
                <p className="text-[10px] text-center">No hay anomalías bajo los filtros actuales.</p>
              </div>
            ) : (
              telemetry.alerts.map((alert: any, i: number) => (
                <motion.div 
                  key={`alert-${i}`}
                  initial={{ opacity: 0, x: 20 }}
                  animate={{ opacity: 1, x: 0 }}
                  className="bg-rose-950/40 border border-rose-500/30 p-3 rounded-lg relative overflow-hidden shadow-lg"
                >
                  <div className="flex justify-between items-start mb-1">
                    <h4 className="text-rose-400 font-bold text-[10px]">{alert.message}</h4>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[9px] text-slate-400">
                    <div><span className="text-white font-mono">{alert.attacks}</span> envíos</div>
                    <div className="truncate"><MapPin size={8} className="inline mr-1 text-slate-500"/>{alert.countries.join(', ')}</div>
                  </div>
                </motion.div>
              ))
            )}
          </div>
        </div>
        
        {/* PANEL DE INSTRUCCIÓN (k-NN) */}
        <div className="glass-panel p-3 border border-emerald-500/30 bg-emerald-950/30 backdrop-blur-md text-center shadow-2xl animate-pulse">
          <p className="text-[10px] text-emerald-400 font-mono flex items-center justify-center gap-2">
            <Crosshair size={12}/> Haz clic en el océano o continentes para activar Radar de Búsqueda k-NN
          </p>
        </div>
      </div>

      {/* LÍNEA DE TIEMPO / SEEK BAR */}
      <div className="absolute bottom-4 left-1/2 transform -translate-x-1/2 z-20 w-11/12 max-w-6xl">
        <div className="glass-panel p-3 border-t-2 border-indigo-500 backdrop-blur-md bg-slate-950/80 shadow-2xl">
          <div className="flex justify-between items-center mb-1 px-2">
            <p className="text-[9px] text-slate-400 uppercase font-bold tracking-widest flex items-center gap-1"><Activity size={10}/> Línea de Tiempo Global</p>
            <p className="text-[9px] font-mono text-emerald-400">Clic para saltar en el tiempo</p>
          </div>
          <div className="h-16 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart 
                data={timeline} 
                margin={{ top: 0, right: 0, left: 0, bottom: 0 }}
                onClick={(e) => {
                  if (e && e.activePayload && e.activePayload.length > 0) {
                    const clickedTime = e.activePayload[0].payload.time;
                    setVirtualTime(new Date(clickedTime));
                  }
                }}
                style={{ cursor: 'pointer' }}
              >
                <defs>
                  <linearGradient id="colorAttacksMini" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.8}/>
                    <stop offset="95%" stopColor="#4f46e5" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="display_time" hide />
                <YAxis hide />
                <RechartsTooltip 
                  contentStyle={{ backgroundColor: 'rgba(15, 23, 42, 0.9)', borderColor: '#334155', borderRadius: '4px', fontSize: '10px' }}
                  itemStyle={{ color: '#818cf8' }}
                  labelStyle={{ color: '#94a3b8', marginBottom: '2px' }}
                  cursor={{ stroke: '#6366f1', strokeWidth: 1 }}
                />
                <Area type="monotone" dataKey="attacks" stroke="#4f46e5" strokeWidth={1} fillOpacity={1} fill="url(#colorAttacksMini)" />
                {virtualTime && (
                  <ReferenceLine x={timeline.find(t => t.time === virtualTime.toISOString().slice(0,-5) + "Z" || t.display_time === currentDisplayTime)?.display_time} stroke="#10b981" strokeWidth={2} />
                )}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
      
    </div>
  );
}
