import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Map, Globe2, MapPin, Network, AlertTriangle } from 'lucide-react';

interface GeolocationStats {
  processed_records: number;
  successful_geolocations: number;
  orphan_records: number;
  unique_countries: number;
  final_enriched_count: number;
}

interface GeolocationPanelProps {
  filename: string;
  onComplete: (stats: GeolocationStats) => void;
}

export default function GeolocationPanel({ filename, onComplete }: GeolocationPanelProps) {
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleGeolocate = async () => {
    setIsProcessing(true);
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/dataset/geolocate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ filename }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Error en la geolocalización. Asegúrate de tener los archivos MaxMind en backend/data/db/');
      }

      onComplete(data.stats);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto glass-panel p-10 text-center">
      <div className="mb-8 relative inline-block">
        <div className="absolute inset-0 bg-blue-500 blur-2xl opacity-20" />
        <div className="p-4 bg-blue-500/10 rounded-2xl border border-blue-500/20 relative z-10">
          <Globe2 size={48} className="text-blue-400" />
        </div>
      </div>
      
      <h2 className="text-3xl font-bold text-white mb-4">Fase 2: Enriquecimiento Espacial</h2>
      <p className="text-slate-400 mb-8 text-lg">
        El dataset limpio está listo. Iniciaremos el motor MaxMind GeoLite2 para convertir las direcciones IP en coordenadas tridimensionales globales.
      </p>

      {error && (
        <div className="mb-8 p-4 bg-red-500/10 border border-red-500/20 rounded-xl flex items-center gap-3 text-red-400 text-left">
          <AlertTriangle className="flex-shrink-0" />
          <p className="text-sm">{error}</p>
        </div>
      )}

      <button
        onClick={handleGeolocate}
        disabled={isProcessing}
        className={`group relative px-8 py-4 w-full rounded-xl font-semibold text-lg overflow-hidden transition-all duration-300
          ${isProcessing 
            ? 'bg-blue-600/50 cursor-not-allowed border-blue-500/30' 
            : 'bg-blue-600 hover:bg-blue-500 shadow-[0_0_40px_rgba(37,99,235,0.3)] hover:shadow-[0_0_60px_rgba(37,99,235,0.5)] border-transparent'
          } border`}
      >
        <span className="relative z-10 flex items-center justify-center gap-3 text-white">
          {isProcessing ? (
            <>
              <Map className="animate-spin" size={24} />
              Geolocalizando IPs a nivel global...
            </>
          ) : (
            <>
              <MapPin size={24} />
              Iniciar Mapeo Espacial
            </>
          )}
        </span>
        {!isProcessing && (
          <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-700" />
        )}
      </button>
    </div>
  );
}
