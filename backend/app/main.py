from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.services.data_service import process_raw_dataset
import os
import shutil

app = FastAPI(title="SHIELD IoT API")

# Permitir CORS para desarrollo local del frontend (React Vite)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Permitir todos en dev, ajustar en prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Asegurar que existan las carpetas de datos
os.makedirs("data/raw", exist_ok=True)
os.makedirs("data/processed", exist_ok=True)

@app.get("/")
def read_root():
    return {"message": "SHIELD IoT Backend is running"}

@app.get("/api/v1/dataset/list-processed")
async def list_processed_datasets():
    try:
        processed_dir = "data/processed"
        if not os.path.exists(processed_dir):
            return {"files": []}
        
        files = [f for f in os.listdir(processed_dir) if f.startswith("geolocated_") and f.endswith(".csv")]
        base_files = [f.replace("geolocated_", "") for f in files]
        return {"files": base_files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/dataset/upload")
async def upload_dataset(file: UploadFile = File(...)):
    """
    Recibe un archivo CSV, lo guarda temporalmente y procesa su limpieza.
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="El archivo debe ser un CSV.")
        
    raw_path = f"data/raw/{file.filename}"
    processed_path = f"data/processed/cleaned_{file.filename}"
    
    # Guardar archivo crudo
    try:
        with open(raw_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error guardando archivo: {str(e)}")
        
        # Procesar archivo
    try:
        stats = process_raw_dataset(raw_path, processed_path)
        return {
            "message": "Dataset procesado exitosamente.",
            "stats": stats,
            "processed_file_path": processed_path,
            "filename": file.filename
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando dataset: {str(e)}")

from pydantic import BaseModel

class GeolocateRequest(BaseModel):
    filename: str

@app.post("/api/v1/dataset/geolocate")
async def geolocate_dataset_endpoint(request: GeolocateRequest):
    input_file = request.filename
    if not input_file:
        raise HTTPException(status_code=400, detail="Debe proporcionar el nombre del archivo limpiado")
        
    input_path = f"data/processed/cleaned_{input_file}"
    output_path = f"data/processed/geolocated_{input_file}"
    city_db_path = "data/db/GeoLite2-City.mmdb"
    asn_db_path = "data/db/GeoLite2-ASN.mmdb"
    
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"El archivo limpiado no existe en: {input_path}")
        
    try:
        from app.services.geolocation_service import geolocate_dataset
        # Ejecutar servicio de geolocalización
        stats = geolocate_dataset(input_path, output_path, city_db_path, asn_db_path)
        
        return {
            "message": "Geolocalización completada exitosamente",
            "filename": input_file,
            "geolocated_path": output_path,
            "stats": stats
        }
        
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class SpatialSearchRequest(BaseModel):
    lat: float
    lon: float
    radius_km: float

@app.post("/api/v1/spatial/build-tree")
async def build_spatial_tree(request: GeolocateRequest):
    input_file = request.filename
    if not input_file:
        raise HTTPException(status_code=400, detail="Debe proporcionar el nombre del archivo")
        
    input_path = f"data/processed/geolocated_{input_file}"
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"No se encontró el dataset geolocalizado en: {input_path}")
        
    try:
        from app.services.spatial_service import global_kd_tree
        import pandas as pd
        import time
        
        start_time = time.time()
        df = pd.read_csv(input_path)
        global_kd_tree.build_from_dataframe(df)
        build_time = time.time() - start_time
        
        return {
            "message": "KD-Tree Espacial construido exitosamente",
            "tree_size": global_kd_tree.size,
            "build_time_seconds": round(build_time, 4)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error construyendo el árbol: {str(e)}")

@app.post("/api/v1/spatial/search")
async def search_spatial_tree(request: SpatialSearchRequest):
    try:
        from app.services.spatial_service import global_kd_tree
        import time
        
        if global_kd_tree.root is None:
            raise HTTPException(status_code=400, detail="El KD-Tree no ha sido construido. Construya el árbol primero.")
            
        start_time = time.time()
        results = global_kd_tree.search_radius(request.lat, request.lon, request.radius_km)
        search_time = time.time() - start_time
        
        # Ordenar por distancia (el más cercano primero)
        results.sort(key=lambda x: x['distance_km'])
        
        return {
            "message": "Búsqueda completada",
            "total_found": len(results),
            "search_time_seconds": round(search_time, 5),
            "results": results[:100]  # Limitamos a 100 para no saturar la red (paginación en el futuro)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class TemporalSearchRequest(BaseModel):
    lat: float
    lon: float
    radius_km: float
    window_minutes: int
    threshold: int

@app.post("/api/v1/temporal/analyze")
async def analyze_temporal_endpoint(request: TemporalSearchRequest):
    try:
        from app.services.spatial_service import global_kd_tree
        from app.services.temporal_service import analyze_spatiotemporal
        import time
        
        if global_kd_tree.root is None:
            raise HTTPException(status_code=400, detail="El KD-Tree no ha sido construido. Construya el árbol en la Fase 3 primero.")
            
        start_time = time.time()
        
        # 1. Filtro Espacial (Corte por radio)
        spatial_results = global_kd_tree.search_radius(request.lat, request.lon, request.radius_km)
        
        # 2. Análisis Temporal (Time-Binning)
        temporal_results = analyze_spatiotemporal(
            spatial_results, 
            request.window_minutes, 
            request.threshold
        )
        
        analysis_time = time.time() - start_time
        
        return {
            "message": "Fusión Espacio-Temporal completada",
            "analysis_time_seconds": round(analysis_time, 5),
            "data": temporal_results
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class KnnSearchRequest(BaseModel):
    lat: float
    lon: float
    k: int

@app.post("/api/v1/spatial/knn")
async def search_knn_endpoint(request: KnnSearchRequest):
    try:
        from app.services.spatial_service import global_kd_tree
        import time
        
        if global_kd_tree.root is None:
            raise HTTPException(status_code=400, detail="El KD-Tree no ha sido construido. Construya el árbol en la Fase 3 primero.")
            
        start_time = time.time()
        results = global_kd_tree.search_knn(request.lat, request.lon, request.k)
        search_time = time.time() - start_time
        
        return {
            "message": f"Los {request.k} vecinos más cercanos encontrados",
            "search_time_seconds": round(search_time, 5),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/spatial/hotspots")
async def get_hotspots_endpoint(cell_size: float = 5.0, top_n: int = 10):
    try:
        from app.services.spatial_service import global_kd_tree
        import time
        
        if global_kd_tree.root is None:
            raise HTTPException(status_code=400, detail="El KD-Tree no ha sido construido. Construya el árbol en la Fase 3 primero.")
            
        start_time = time.time()
        hotspots = global_kd_tree.identify_hotspots_grid(cell_size, top_n)
        analysis_time = time.time() - start_time
        
        return {
            "message": "Hotspots globales identificados",
            "analysis_time_seconds": round(analysis_time, 5),
            "cell_size_degrees": cell_size,
            "hotspots": hotspots
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class ClusteringRequest(BaseModel):
    eps_km: float
    min_samples: int

@app.post("/api/v1/clustering/analyze")
async def analyze_clustering_endpoint(request: ClusteringRequest):
    try:
        from app.services.clustering_service import run_dbscan_clustering
        import time
        
        start_time = time.time()
        results = run_dbscan_clustering(request.eps_km, request.min_samples)
        analysis_time = time.time() - start_time
        
        return {
            "message": "Análisis de Clustering DBSCAN completado",
            "analysis_time_seconds": round(analysis_time, 5),
            "data": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/dashboard/telemetry")
async def get_dashboard_telemetry():
    try:
        from app.services.dashboard_service import get_global_telemetry
        import time
        
        start_time = time.time()
        results = get_global_telemetry()
        analysis_time = time.time() - start_time
        
        results["analysis_time_seconds"] = round(analysis_time, 5)
        
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/dashboard/simulate/bounds")
async def get_simulate_bounds_endpoint():
    try:
        from app.services.simulation_service import get_simulation_bounds
        return get_simulation_bounds()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class SimulateRequest(BaseModel):
    virtual_time_iso: str
    window_minutes: int = 15
    eps_km: float = 100.0
    min_samples: int = 10

@app.post("/api/v1/dashboard/simulate")
async def run_simulate_endpoint(request: SimulateRequest):
    try:
        from app.services.simulation_service import run_live_simulation
        import time
        start_time = time.time()
        
        results = run_live_simulation(
            request.virtual_time_iso,
            request.window_minutes,
            request.eps_km,
            request.min_samples
        )
        
        results["analysis_time_seconds"] = round(time.time() - start_time, 5)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/dashboard/master/timeline")
async def get_master_timeline():
    try:
        from app.services.master_dashboard_service import get_global_timeline
        return get_global_timeline()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class MasterAnalyzeRequest(BaseModel):
    start_time_iso: str
    end_time_iso: str
    eps_km: float = 100.0
    min_samples: int = 15
    protocol: str = "ALL"
    country: str = "ALL"

@app.post("/api/v1/dashboard/master/analyze")
async def master_analyze_endpoint(request: MasterAnalyzeRequest):
    try:
        from app.services.master_dashboard_service import analyze_master_window
        import time
        start_time = time.time()
        
        results = analyze_master_window(
            request.start_time_iso,
            request.end_time_iso,
            request.eps_km,
            request.min_samples,
            request.protocol,
            request.country
        )
        
        results["analysis_time_seconds"] = round(time.time() - start_time, 5)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class MasterRadarRequest(BaseModel):
    lat: float
    lon: float
    k: int = 50

@app.post("/api/v1/dashboard/master/radar")
async def master_radar_endpoint(request: MasterRadarRequest):
    try:
        from app.services.master_dashboard_service import analyze_master_radar
        return analyze_master_radar(request.lat, request.lon, request.k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
