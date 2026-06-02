import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import { UploadCloud, FileText, Loader2, AlertCircle, CheckCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

interface DataUploaderProps {
  onUploadComplete: (data: any) => void;
  onSkipToPhase3: (filename: string) => void;
}

export default function DataUploader({ onUploadComplete, onSkipToPhase3 }: DataUploaderProps) {
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [processedFiles, setProcessedFiles] = useState<string[]>([]);
  
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    // Cargar lista de archivos ya procesados al montar el componente
    const fetchProcessed = async () => {
      try {
        const res = await axios.get('http://127.0.0.1:8000/api/v1/dataset/list-processed');
        setProcessedFiles(res.data.files);
      } catch (e) {
        console.error("No se pudo cargar la lista de archivos procesados", e);
      }
    };
    fetchProcessed();
  }, []);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const droppedFile = e.dataTransfer.files[0];
      if (droppedFile.name.toLowerCase().endsWith('.csv')) {
        setFile(droppedFile);
        setError(null);
      } else {
        setError('Formato inválido. Por favor, selecciona un archivo CSV.');
      }
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFile(e.target.files[0]);
      setError(null);
    }
  };

  const uploadFile = async () => {
    if (!file) return;
    
    setIsUploading(true);
    setError(null);
    
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post('http://127.0.0.1:8000/api/v1/dataset/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      onUploadComplete(response.data);
    } catch (err: any) {
      console.error(err);
      if (err.message === 'Network Error') {
         setError('Error de conexión. ¿Está encendido el servidor Backend en el puerto 8000? (Ejecuta: uvicorn app.main:app --reload)');
      } else {
         setError(err.response?.data?.detail || 'Ocurrió un error inesperado al procesar el archivo.');
      }
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass-panel p-8 max-w-2xl mx-auto relative overflow-hidden"
    >
      {/* Decorative gradient blur */}
      <div className="absolute -top-32 -right-32 w-64 h-64 bg-primary/20 blur-[100px] rounded-full pointer-events-none" />
      <div className="absolute -bottom-32 -left-32 w-64 h-64 bg-accent/20 blur-[100px] rounded-full pointer-events-none" />

      <h2 className="text-3xl font-bold mb-2 text-center text-white relative z-10">Auditoría de Dataset</h2>
      <p className="text-textSecondary text-center mb-8 relative z-10">Carga tu flujo de datos crudos para iniciar el análisis espacial.</p>
      
      <div 
        className={`relative z-10 border-2 border-dashed rounded-2xl p-10 text-center transition-all duration-300 cursor-pointer flex flex-col items-center justify-center min-h-[280px]
          ${isDragging ? 'border-primary bg-primary/10 scale-[1.02]' : 'border-white/10 hover:border-primary/50 hover:bg-white/5'}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input 
          type="file" 
          accept=".csv" 
          className="hidden" 
          ref={fileInputRef} 
          onChange={handleFileSelect} 
        />
        
        <AnimatePresence mode="wait">
          {!file ? (
            <motion.div 
              key="empty"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="flex flex-col items-center"
            >
              <div className="w-24 h-24 bg-surface/50 rounded-full flex items-center justify-center mb-6 shadow-2xl backdrop-blur-sm border border-white/5 group-hover:scale-110 transition-transform">
                <UploadCloud size={48} className="text-primary/80" />
              </div>
              <h3 className="text-xl font-medium mb-2 text-white">Arrastra tu archivo CSV aquí</h3>
              <p className="text-textSecondary text-sm">o haz clic para explorar en tu equipo</p>
            </motion.div>
          ) : (
            <motion.div 
              key="filled"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="flex flex-col items-center"
            >
              <div className="w-24 h-24 bg-primary/10 rounded-full flex items-center justify-center mb-6 shadow-xl border border-primary/30 relative">
                <FileText size={48} className="text-primary" />
                <div className="absolute -bottom-2 -right-2 bg-green-500 rounded-full p-1 shadow-lg">
                  <CheckCircle size={16} className="text-white" />
                </div>
              </div>
              <h3 className="text-xl font-medium mb-1 text-primary break-all px-4">{file.name}</h3>
              <p className="text-textSecondary font-mono text-sm">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {error && (
          <motion.div 
            initial={{ opacity: 0, height: 0, marginTop: 0 }}
            animate={{ opacity: 1, height: 'auto', marginTop: 24 }}
            exit={{ opacity: 0, height: 0, marginTop: 0 }}
            className="overflow-hidden relative z-10"
          >
            <div className="p-4 bg-red-500/10 border border-red-500/30 rounded-xl flex items-start gap-3 text-red-200">
              <AlertCircle size={20} className="text-red-400 shrink-0 mt-0.5" />
              <p className="text-sm leading-relaxed">{error}</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="mt-8 flex justify-center relative z-10">
        <button 
          onClick={uploadFile}
          disabled={!file || isUploading}
          className={`group relative overflow-hidden px-8 py-3.5 rounded-xl font-medium flex items-center gap-3 transition-all duration-300
            ${!file || isUploading 
              ? 'bg-surface text-textSecondary cursor-not-allowed border border-white/5' 
              : 'bg-gradient-to-r from-primary to-blue-600 hover:to-blue-500 text-white shadow-[0_0_40px_rgba(59,130,246,0.3)] hover:shadow-[0_0_60px_rgba(59,130,246,0.5)] hover:-translate-y-0.5 border border-white/10'}`}
        >
          {isUploading ? (
            <>
              <Loader2 size={22} className="animate-spin" />
              <span>Analizando y Limpiando Dataset...</span>
            </>
          ) : (
            <>
              <span className="relative z-10">Iniciar Fase 1: Limpieza</span>
              {file && <div className="absolute inset-0 bg-white/20 translate-y-[100%] group-hover:translate-y-[0%] transition-transform duration-300 ease-out" />}
            </>
          )}
        </button>
      </div>

      {processedFiles.length > 0 && (
        <div className="mt-8 pt-6 border-t border-white/10 relative z-10">
          <p className="text-sm text-textSecondary text-center mb-4 uppercase tracking-widest font-semibold">O continuar con archivo ya procesado</p>
          <div className="flex flex-wrap justify-center gap-3">
            {processedFiles.map(pf => (
              <button 
                key={pf}
                onClick={async () => {
                  setIsUploading(true);
                  try {
                    await axios.post('http://127.0.0.1:8000/api/v1/spatial/build-tree', { filename: pf });
                    onSkipToPhase3(pf);
                  } catch (err) {
                    console.error("Error construyendo el árbol automáticamente", err);
                    onSkipToPhase3(pf); // Ir de todas formas, pero mostrará error si no se construyó
                  } finally {
                    setIsUploading(false);
                  }
                }}
                disabled={isUploading}
                className="px-4 py-2 bg-slate-800/50 hover:bg-indigo-600 border border-slate-700 hover:border-indigo-400 text-slate-300 hover:text-white rounded-lg transition-all text-sm flex items-center gap-2 shadow-lg disabled:opacity-50"
              >
                <CheckCircle size={14} className="text-emerald-400" />
                {pf} (Cargar rápido)
              </button>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}
