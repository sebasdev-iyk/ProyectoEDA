#!/usr/bin/env python3
"""
api.py — API REST FastAPI para SHIELD IoT (Fase 5)
====================================================
Expone toda la funcionalidad espacial (KD-Tree) y temporal como servicios web.

Endpoints:
  GET  /health              → Health check
  POST /knn                 → K vecinos más cercanos
  POST /range               → Búsqueda por radio geográfico
  GET  /estadisticas        → Estadísticas generales del dataset
  POST /campanas            → Detección de campañas coordinadas
  GET  /hotspots            → Hotspots geográficos
  POST /analisis_temporal   → Análisis espacio-temporal
  POST /geoip               → Geolocalización de IP

Proyecto: SHIELD IoT — Spatial Hybrid Indexing for Enhanced Lateral Detection
"""

import os
import sys
import time
import gzip
from datetime import datetime
from typing import Optional

import pandas as pd
import numpy as np
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field

# ── Importar módulos locales del proyecto ────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kdtree import KDTree
from analisis_temporal import (
    VentanaTemporal,
    FusionEspacioTemporal,
    DetectorCampanas,
    generar_reporte_temporal,
)


# =============================================================================
# Modelos Pydantic — validación de entrada
# =============================================================================

class KNNInput(BaseModel):
    """Entrada para búsqueda KNN."""
    lat: float = Field(..., ge=-90, le=90, description="Latitud del centro")
    lon: float = Field(..., ge=-180, le=180, description="Longitud del centro")
    k: int = Field(default=10, ge=1, le=1_000_000, description="Número de vecinos")


class RangeInput(BaseModel):
    """Entrada para búsqueda por radio geográfico."""
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radio_km: float = Field(..., gt=0, le=20_000, description="Radio en kilómetros")


class CampanasInput(BaseModel):
    """Entrada opcional para detección de campañas."""
    radio_km: float = Field(default=500, gt=0, le=20_000)
    ventana_minutos: int = Field(default=30, ge=5, le=1440)
    top_n: int = Field(default=10, ge=1, le=100)


class AnalisisTemporalInput(BaseModel):
    """Entrada para análisis espacio-temporal."""
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radio_km: float = Field(default=200, gt=0, le=20_000)
    ventana_minutos: int = Field(default=60, ge=5, le=1440)


class GeoIPInput(BaseModel):
    """Entrada para geolocalizar una IP."""
    ip: str = Field(..., min_length=7, max_length=45, description="Dirección IPv4 o IPv6")


# =============================================================================
# Estado global — cargado UNA VEZ en startup
# =============================================================================

df: Optional[pd.DataFrame] = None           # Dataset completo (1.7M filas)
df_coords: Optional[pd.DataFrame] = None     # Filas con coordenadas válidas
kdtree: Optional[KDTree] = None              # KD-Tree espacial (índice geográfico)
geoip_map: dict = {}                         # IP -> {lat, lon, pais, ciudad, asn, isp}
estadisticas_cache: dict = {}                # Métricas cacheadas
startup_tiempo: float = 0.0                  # Tiempo total de carga (segundos)
NODOS_INDEXADOS: int = 0                     # Puntos en el KD-Tree


# =============================================================================
# Aplicación FastAPI
# =============================================================================

app = FastAPI(
    title="SHIELD IoT — API Espacio-Temporal",
    description=(
        "API REST para consultas espaciales (KD-Tree con distancia Haversine) "
        "y temporales del proyecto SHIELD IoT. Permite búsquedas KNN, por radio, "
        "detección de campañas coordinadas y análisis temporales.\n\n"
        "Dataset: ~1.7M registros de tráfico IoT geolocalizados.\n"
        "KD-Tree: ~1.6M puntos indexados, consultas en 1–100 ms."
    ),
    version="1.0.0",
)

# ── CORS: permitir peticiones desde cualquier frontend ──────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Startup — carga de datos y construcción del KD-Tree (UNA SOLA VEZ)
# =============================================================================

@app.on_event("startup")
def startup():
    """
    Inicializa la API:
      1. Carga dataset_geo.csv (~450 MB, 1.7M filas)
      2. Filtra filas con coordenadas válidas (~1.6M)
      3. Construye KD-Tree en memoria (~4–15 segundos)
      4. Construye mapa IP -> geolocalización (~213K IPs únicas)
      5. Cachea estadísticas globales
    """
    global df, df_coords, kdtree, geoip_map, estadisticas_cache, startup_tiempo, NODOS_INDEXADOS

    t0 = time.time()
    base = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(base, "dataset_geo.csv")

    print("=" * 65)
    print("  SHIELD IoT — Inicializando API")
    print("=" * 65)

    # ── 1. Cargar CSV ─────────────────────────────────────────────────────
    print(f"\n📂 Cargando dataset: {csv_path}")
    df = pd.read_csv(csv_path)
    print(f"   ✓ {len(df):,} registros cargados")
    print(f"   ✓ Columnas: {list(df.columns)}")

    # ── 2. Filtrar coordenadas válidas ────────────────────────────────────
    mask_coords = df['Latitud'].notna() & df['Longitud'].notna()
    df_coords = df[mask_coords].reset_index(drop=True).copy()
    NODOS_INDEXADOS = len(df_coords)
    print(f"   ✓ {NODOS_INDEXADOS:,} filas con coordenadas válidas")

    # ── 3. Construir KD-Tree ──────────────────────────────────────────────
    puntos = df_coords[['Latitud', 'Longitud']].values.astype(np.float64)
    kdtree = KDTree(puntos)
    print(f"   ✓ Altura del arbol: {kdtree.altura()} niveles")

    # ── 4. Construir mapa IP -> geolocalización ───────────────────────────
    print(f"\n🗺️  Construyendo mapa de geolocalización (IP -> coordenadas)...")
    geo_temp = df[mask_coords].groupby('Src IP').agg({
        'Latitud': 'first',
        'Longitud': 'first',
        'País': 'first',
        'Ciudad': 'first',
        'ASN': 'first',
        'ISP': 'first',
    })
    for ip, row in geo_temp.iterrows():
        geoip_map[ip] = {
            'lat': float(row['Latitud']),
            'lon': float(row['Longitud']),
            'pais': row['País'] if pd.notna(row['País']) else None,
            'ciudad': row['Ciudad'] if pd.notna(row['Ciudad']) else None,
            'asn': int(row['ASN']) if pd.notna(row['ASN']) else None,
            'isp': row['ISP'] if pd.notna(row['ISP']) else None,
        }
    print(f"   ✓ {len(geoip_map):,} IPs únicas mapeadas")

    # ── 5. Cachear estadísticas ───────────────────────────────────────────
    print(f"\n📊 Calculando estadísticas globales...")
    estadisticas_cache = _calcular_estadisticas()
    print(f"   ✓ Países: {estadisticas_cache['paises_representados']}")
    print(f"   ✓ Labels: {len(estadisticas_cache['distribucion_labels'])} tipos")
    print(f"   ✓ Rango: {estadisticas_cache['fecha_inicio']} -> {estadisticas_cache['fecha_fin']}")

    startup_tiempo = time.time() - t0
    print(f"\n✅ API iniciada en {startup_tiempo:.2f}s")
    print(f"   Nodos indexados: {NODOS_INDEXADOS:,}")
    print(f"   IPs únicas: {estadisticas_cache['ips_unicas']:,}")
    print("=" * 65)


# =============================================================================
# Función de estadísticas (cacheadas en startup)
# =============================================================================

def _calcular_estadisticas() -> dict:
    """
    Calcula métricas globales del dataset.
    Se ejecuta UNA SOLA VEZ al arrancar la API.
    """
    stats = {}

    # Total de registros
    stats['total_registros'] = len(df)

    # IPs únicas (Src IP)
    stats['ips_unicas'] = int(df['Src IP'].nunique())

    # Países representados
    stats['paises_representados'] = int(df['País'].nunique())

    # Top 10 países por ataques
    top_paises = df['País'].value_counts().head(10)
    stats['top_10_paises'] = [
        {
            'pais': p,
            'ataques': int(c),
            'porcentaje': round(float(c / len(df) * 100), 2),
        }
        for p, c in top_paises.items()
    ]

    # Top 10 ASN
    top_asn = df['ASN'].value_counts().dropna().head(10)
    stats['top_10_asn'] = [
        {
            'asn': int(a) if pd.notna(a) else None,
            'ataques': int(c),
        }
        for a, c in top_asn.items()
    ]

    # Distribución de labels
    label_dist = df['Label'].value_counts()
    stats['distribucion_labels'] = {
        str(k): int(v) for k, v in label_dist.items()
    }

    # Rango temporal
    ts = pd.to_datetime(df['Timestamp'])
    stats['fecha_inicio'] = ts.min().strftime('%Y-%m-%d %H:%M:%S')
    stats['fecha_fin'] = ts.max().strftime('%Y-%m-%d %H:%M:%S')

    return stats


# =============================================================================
# Helpers
# =============================================================================

def _enriquecer_resultado(idx: int) -> dict:
    """
    Convierte un índice de df_coords a un diccionario con los datos
    completos del registro (IP, país, ciudad, coordenadas, label, etc.).

    El KD-Tree retorna índices que corresponden directamente a filas
    de df_coords (gracias al reset_index en startup).
    """
    row = df_coords.iloc[idx]
    return {
        'ip': row['Src IP'],
        'pais': row['País'] if pd.notna(row['País']) else None,
        'ciudad': row['Ciudad'] if pd.notna(row['Ciudad']) else None,
        'lat': round(float(row['Latitud']), 4),
        'lon': round(float(row['Longitud']), 4),
        'label': row['Label'],
        'timestamp': str(row['Timestamp']),
        'asn': int(row['ASN']) if pd.notna(row['ASN']) else None,
    }


def _df_to_list(df_in: pd.DataFrame) -> list:
    """Convierte un DataFrame a lista de dicts, manejando NaN."""
    return df_in.fillna('N/A').to_dict(orient='records')


def _validar_coords(lat: float, lon: float):
    """Valida que las coordenadas estén en rangos geográficos."""
    if not (-90 <= lat <= 90):
        raise HTTPException(400, f"Latitud fuera de rango [-90, 90]: {lat}")
    if not (-180 <= lon <= 180):
        raise HTTPException(400, f"Longitud fuera de rango [-180, 180]: {lon}")


def _kdtree_size() -> int:
    """Retorna el tamaño del KD-Tree (0 si no está cargado)."""
    return kdtree.size() if kdtree is not None else 0


# =============================================================================
# ENDPOINTS
# =============================================================================

# ---------------------------------------------------------------------------
# a) GET / - Dashboard HTML (raíz)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def root():
    """
    Sirve el dashboard HTML en la raíz de la API.
    Usa FileResponse para servir el archivo sin cargarlo en memoria.
    """
    return FileResponse("dashboard.html")


# ---------------------------------------------------------------------------
# b) GET /health - Health check
# ---------------------------------------------------------------------------

@app.get('/health', summary='Health check')
def health():
    """
    Verifica que la API esté operativa.
    Retorna el estado, número de nodos indexados y timestamp.
    """
    return {
        'status': 'ok',
        'nodos_indexados': _kdtree_size(),
        'ips_mapeadas': len(geoip_map),
        'registros_totales': len(df) if df is not None else 0,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }


# ---------------------------------------------------------------------------
# b) POST /knn - K vecinos más cercanos
# ---------------------------------------------------------------------------

@app.post('/knn', summary='K vecinos más cercanos')
def knn_endpoint(input: KNNInput):
    """
    Encuentra los **k** vecinos más cercanos al punto (lat, lon) dado.

    Usa el KD-Tree con distancia **Haversine** (círculo máximo sobre la esfera
    terrestre). Si k supera la cantidad de nodos indexados, retorna todos.

    **Ejemplo:**
    ```json
    {"lat": 35.68, "lon": 139.65, "k": 5}
    ```
    """
    _validar_coords(input.lat, input.lon)

    total_nodos = _kdtree_size()
    k = min(input.k, total_nodos) if total_nodos > 0 else 0

    if k == 0:
        return {
            'centro': {'lat': input.lat, 'lon': input.lon},
            'k': 0,
            'resultados': [],
            'tiempo_ms': 0.0,
        }

    t0 = time.time()
    raw_results = kdtree.knn([input.lat, input.lon], k=k)
    elapsed_ms = (time.time() - t0) * 1000

    resultados = []
    for dist, idx in raw_results:
        item = _enriquecer_resultado(idx)
        item['distancia_km'] = round(dist, 4)
        resultados.append(item)

    return {
        'centro': {'lat': input.lat, 'lon': input.lon},
        'k': k,
        'resultados': resultados,
        'tiempo_ms': round(elapsed_ms, 2),
    }


# ---------------------------------------------------------------------------
# c) POST /range - Búsqueda por radio geográfico
# ---------------------------------------------------------------------------

@app.post('/range', summary='Búsqueda por radio geográfico')
def range_endpoint(input: RangeInput):
    """
    Encuentra todos los puntos dentro de un **radio geográfico** (en km)
    desde el centro (lat, lon) dado.

    Usa el KD-Tree con poda por plano de partición para descartar
    subárboles enteros cuando están fuera del radio.

    **Ejemplo:**
    ```json
    {"lat": 35.68, "lon": 139.65, "radio_km": 500}
    ```
    """
    _validar_coords(input.lat, input.lon)

    t0 = time.time()
    raw_results = kdtree.rango([input.lat, input.lon], input.radio_km)
    elapsed_ms = (time.time() - t0) * 1000

    resultados = []
    for dist, idx in raw_results:
        item = _enriquecer_resultado(idx)
        item['distancia_km'] = round(dist, 4)
        resultados.append(item)

    return {
        'centro': {'lat': input.lat, 'lon': input.lon},
        'radio_km': input.radio_km,
        'total_resultados': len(resultados),
        'resultados': resultados,
        'tiempo_ms': round(elapsed_ms, 2),
    }


# ---------------------------------------------------------------------------
# d) GET /estadisticas - Estadísticas generales del dataset
# ---------------------------------------------------------------------------

@app.get('/estadisticas', summary='Estadísticas generales del dataset')
def estadisticas():
    """
    Estadísticas generales del dataset cacheadas al iniciar la API:

    - Total de registros
    - IPs únicas
    - Países representados
    - Top 10 países por ataques (con porcentaje)
    - Top 10 ASN por ataques
    - Distribución de labels
    - Rango temporal (fecha inicio -> fecha fin)
    """
    return estadisticas_cache


# ---------------------------------------------------------------------------
# e) POST /campanas - Detectar campañas coordinadas
# ---------------------------------------------------------------------------

@app.post('/campanas', summary='Detectar campañas coordinadas')
def campanas_endpoint(input: Optional[CampanasInput] = None):
    """
    Detecta **campañas coordinadas** de ataques usando simultaneidad
    temporal + proximidad geográfica.

    Criterio de campaña coordinada:
    - Mínimo 3 IPs únicas origen
    - Mínimo 3 países distintos
    - Misma ventana temporal
    - Mismo radio geográfico

    El input es **opcional** (todos los campos tienen valores por defecto).

    **Ejemplo:**
    ```json
    {"radio_km": 500, "ventana_minutos": 30, "top_n": 10}
    ```
    """
    if input is None:
        input = CampanasInput()

    print(f"\n🔍 Detectando campañas: radio={input.radio_km}km, "
          f"ventana={input.ventana_minutos}min, top={input.top_n}")

    df_result = DetectorCampanas.detectar_coordinacion(
        df_coords, kdtree,
        radio_km=input.radio_km,
        ventana_minutos=input.ventana_minutos,
        top_clusters=input.top_n,
    )

    if df_result.empty or len(df_result) == 0:
        return {'campanas': [], 'total': 0}

    return {
        'campanas': _df_to_list(df_result),
        'total': len(df_result),
    }


# ---------------------------------------------------------------------------
# f) GET /hotspots - Zonas geográficas con mayor actividad
# ---------------------------------------------------------------------------

@app.get('/hotspots', summary='Hotspots geográficos')
def hotspots(top_n: int = Query(10, ge=1, le=100, description='Número de hotspots a retornar')):
    """
    Retorna los **hotspots** geográficos: las celdas de ~0.5° × 0.5°
    (~55 km × 55 km) con mayor concentración de ataques en ventanas
    de 5 minutos.

    Útil para identificar zonas de ataque intensivo en tiempo real.
    """
    print(f"\n🔥 Calculando hotspots (top {top_n})...")

    df_hot = DetectorCampanas.top_hotspots(df_coords, kdtree, top_n=top_n)

    if df_hot.empty or len(df_hot) == 0:
        return {'hotspots': [], 'total': 0}

    return {
        'hotspots': _df_to_list(df_hot),
        'total': len(df_hot),
    }


# ---------------------------------------------------------------------------
# g) POST /analisis_temporal - Análisis espacio-temporal
# ---------------------------------------------------------------------------

@app.post('/analisis_temporal', summary='Análisis espacio-temporal')
def analisis_temporal(input: AnalisisTemporalInput):
    """
    Agrupa ataques por **ventana temporal** dentro de un **radio geográfico**.

    Para cada ventana de tiempo (ej: 60 min), muestra:
    - Cantidad de ataques
    - IPs únicas
    - Países distintos
    - Top labels
    - Top países

    **Ejemplo:**
    ```json
    {"lat": 35.68, "lon": 139.65, "radio_km": 200, "ventana_minutos": 60}
    ```
    """
    _validar_coords(input.lat, input.lon)

    fusion = FusionEspacioTemporal(kdtree, df_coords)
    df_result = fusion.ataques_coordinados(
        [input.lat, input.lon],
        input.radio_km,
        input.ventana_minutos,
    )

    if df_result.empty or len(df_result) == 0:
        return {
            'centro': {'lat': input.lat, 'lon': input.lon},
            'radio_km': input.radio_km,
            'ventana_minutos': input.ventana_minutos,
            'ventanas': [],
            'total_ventanas': 0,
        }

    return {
        'centro': {'lat': input.lat, 'lon': input.lon},
        'radio_km': input.radio_km,
        'ventana_minutos': input.ventana_minutos,
        'ventanas': _df_to_list(df_result),
        'total_ventanas': len(df_result),
    }


# ---------------------------------------------------------------------------
# h) POST /geoip - Geolocalizar una IP
# ---------------------------------------------------------------------------

@app.post('/geoip', summary='Geolocalizar una dirección IP')
def geoip_endpoint(input: GeoIPInput):
    """
    Geolocaliza una dirección IP consultando el mapa de geolocalización
    construido a partir del dataset (~213K IPs únicas mapeadas).

    **Ejemplo:**
    ```json
    {"ip": "211.18.50.113"}
    ```
    """
    ip = input.ip
    data = geoip_map.get(ip)

    if data is None:
        raise HTTPException(
            404,
            f"IP '{ip}' no encontrada en el dataset. "
            f"Hay {len(geoip_map):,} IPs únicas indexadas.",
        )

    return {
        'ip': ip,
        'pais': data.get('pais'),
        'ciudad': data.get('ciudad'),
        'lat': data.get('lat'),
        'lon': data.get('lon'),
        'asn': data.get('asn'),
        'isp': data.get('isp'),
    }


# ---------------------------------------------------------------------------
# i) GET /datos - Datos paginados con filtros (Explorador de Datos)
# ---------------------------------------------------------------------------

@app.get('/datos', summary='Datos paginados con filtros')
def get_datos(
    page: int = Query(1, ge=1, description='Número de página'),
    per_page: int = Query(50, ge=1, le=200, description='Registros por página'),
    buscar: str = Query('', description='Búsqueda por texto (IP, país, ciudad, ISP)'),
    label: str = Query('', description='Filtrar por tipo de ataque'),
    pais: str = Query('', description='Filtrar por país'),
    ordenar_por: str = Query('Timestamp', description='Columna para ordenar'),
    orden: str = Query('desc', regex='^(asc|desc)$', description='Dirección de orden'),
):
    """
    Retorna datos paginados del dataset con filtros.

    - **page**: número de página (default: 1)
    - **per_page**: registros por página (default: 50, max: 200)
    - **buscar**: búsqueda por texto en IP, país, ciudad, ISP
    - **label**: filtrar por tipo de ataque
    - **pais**: filtrar por país
    - **ordenar_por**: columna para ordenar
    - **orden**: "asc" o "desc" (default: "desc")
    """
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    datos = df.copy()

    # ── Aplicar filtros ────────────────────────────────────────────────
    filtros_aplicados = {'buscar': buscar, 'label': label, 'pais': pais}

    if buscar:
        q = buscar.lower()
        mask = (
            datos['Src IP'].str.lower().str.contains(q, na=False) |
            datos['País'].str.lower().str.contains(q, na=False) |
            datos['Ciudad'].str.lower().str.contains(q, na=False) |
            datos['ISP'].str.lower().str.contains(q, na=False)
        )
        datos = datos[mask]

    if label and label.lower() != 'todos':
        datos = datos[datos['Label'] == label]

    if pais and pais.lower() != 'todos':
        datos = datos[datos['País'] == pais]

    # ── Ordenar ────────────────────────────────────────────────────────
    columna_orden = ordenar_por if ordenar_por in datos.columns else 'Timestamp'
    ascendente = orden.lower() == 'asc'
    datos = datos.sort_values(by=columna_orden, ascending=ascendente)

    # ── Paginación ─────────────────────────────────────────────────────
    total = len(datos)
    total_pages = max(1, (total + per_page - 1) // per_page)

    if page > total_pages:
        page = 1

    inicio = (page - 1) * per_page
    fin = min(inicio + per_page, total)
    page_data = datos.iloc[inicio:fin]

    # ── Convertir a lista de dicts ─────────────────────────────────────
    # Columnas del explorador (sin Latitud/Longitud)
    cols_explorador = ['Src IP', 'Dst IP', 'Timestamp', 'Protocol',
                       'Flow Duration', 'Label', 'País', 'Ciudad', 'ASN', 'ISP']
    resultados = []
    for _, row in page_data.iterrows():
        item = {}
        for col in cols_explorador:
            v = row[col]
            if pd.isna(v):
                item[col] = None
            elif col in ('ASN',):
                item[col] = int(v) if v is not None else None
            elif col in ('Protocol',):
                item[col] = int(v) if v is not None else None
            else:
                item[col] = v
        resultados.append(item)

    return {
        'datos': resultados,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': total_pages,
        'filtros_aplicados': filtros_aplicados,
    }


# ---------------------------------------------------------------------------
# j) GET /datos/filtros - Valores disponibles para filtros
# ---------------------------------------------------------------------------

@app.get('/datos/filtros', summary='Valores disponibles para filtros')
def get_filtros():
    """
    Retorna los valores únicos disponibles para los filtros
    del explorador de datos (labels y países).
    """
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    labels = sorted(df['Label'].dropna().unique().tolist())
    paises = sorted(df['País'].dropna().unique().tolist())

    return {
        'labels': labels,
        'paises': paises,
    }


# ---------------------------------------------------------------------------
# k) GET /datos/mapa - Puntos georreferenciados para el mapa Leaflet
# ---------------------------------------------------------------------------

@app.get("/datos/mapa", summary='Puntos georreferenciados para el mapa')
def get_datos_mapa(
    label: str = Query('', description='Filtrar por tipo de ataque'),
    pais: str = Query('', description='Filtrar por país'),
    max_puntos: int = Query(3000, ge=100, le=10000, description='Máximo de puntos a retornar'),
):
    """
    Retorna puntos georreferenciados para el mapa Leaflet,
    filtrados por label y/o país. Optimizado para renderizar en frontend.

    - Si hay más de `max_puntos` resultados, se samplean aleatoriamente.
    - Cada punto incluye: lat, lon, pais, label, ip, asn.
    """
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    datos = df.copy()

    # ── Aplicar filtros ────────────────────────────────────────────────
    if label and label.lower() != 'todos':
        datos = datos[datos['Label'] == label]
    if pais and pais.lower() != 'todos':
        datos = datos[datos['País'] == pais]

    # ── Filtrar solo coordenadas válidas ───────────────────────────────
    mask_coords = datos['Latitud'].notna() & datos['Longitud'].notna()
    datos = datos[mask_coords]

    total = len(datos)

    # ── Sample si hay demasiados puntos ────────────────────────────────
    if total > max_puntos:
        datos = datos.sample(n=max_puntos, random_state=42)

    # ── Construir respuesta ────────────────────────────────────────────
    puntos = []
    for _, row in datos.iterrows():
        item = {
            "lat": float(row['Latitud']),
            "lon": float(row['Longitud']),
            "pais": str(row.get('País', '')),
            "label": str(row.get('Label', '')),
            "ip": str(row.get('Src IP', '')),
        }
        if pd.notna(row.get('ASN')):
            item["asn"] = str(row['ASN'])
        puntos.append(item)

    return {
        "puntos": puntos,
        "total": total,
        "mostrando": len(puntos),
    }


# ---------------------------------------------------------------------------
# l) GET /datos/mapa/densidad - Cuadrícula de densidad con TODOS los puntos
# ---------------------------------------------------------------------------

@app.get("/datos/mapa/densidad", summary='Cuadrícula de densidad del mapa')
async def get_mapa_densidad():
    """
    Retorna cuadrícula de densidad con TODOS los puntos del dataset.
    Reduce ~1.7M puntos a ~100K-200K celdas de 0.05° × 0.05° (~5.5 km).
    """
    global df
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    t0 = time.time()

    # Filtrar solo coordenadas válidas
    datos = df.dropna(subset=['Latitud', 'Longitud']).copy()

    # Crear cuadrícula de 0.05° × 0.05°
    resolucion = 0.05
    datos['celda_lat'] = (datos['Latitud'] / resolucion).round() * resolucion
    datos['celda_lon'] = (datos['Longitud'] / resolucion).round() * resolucion

    # Agrupar por celda
    grid = datos.groupby(['celda_lat', 'celda_lon'], observed=True).agg(
        total=('Src IP', 'count'),
        ips_unicas=('Src IP', 'nunique'),
        pais=('País', lambda x: x.mode().iloc[0] if not x.mode().empty else ''),
        label=('Label', lambda x: x.mode().iloc[0] if not x.mode().empty else ''),
    ).reset_index()

    # Convertir a lista de diccionarios
    celdas = []
    for _, row in grid.iterrows():
        celdas.append({
            "lat": round(float(row['celda_lat']), 4),
            "lon": round(float(row['celda_lon']), 4),
            "total": int(row['total']),
            "ips": int(row['ips_unicas']),
            "pais": str(row['pais']),
            "label": str(row['label']),
        })

    elapsed_ms = (time.time() - t0) * 1000

    return {
        "celdas": celdas,
        "total_puntos": len(datos),
        "total_celdas": len(celdas),
        "resolucion": resolucion,
        "tiempo_ms": round(elapsed_ms, 2),
    }


# ---------------------------------------------------------------------------
# m) GET /datos/mapa/densidad-filtrada - Cuadrícula con filtros
# ---------------------------------------------------------------------------

@app.get("/datos/mapa/densidad-filtrada", summary='Cuadrícula de densidad filtrada')
async def get_mapa_densidad_filtrada(label: str = "", pais: str = ""):
    """
    Retorna cuadrícula de densidad filtrada por label y/o país.
    Útil para actualizar el canvas del mapa cuando se aplican filtros.
    """
    global df
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    datos = df.dropna(subset=['Latitud', 'Longitud']).copy()

    # Aplicar filtros
    if label and label.lower() != "todos":
        datos = datos[datos['Label'] == label]
    if pais and pais.lower() != "todos":
        datos = datos[datos['País'] == pais]

    # Misma lógica de cuadrícula
    resolucion = 0.05
    datos['celda_lat'] = (datos['Latitud'] / resolucion).round() * resolucion
    datos['celda_lon'] = (datos['Longitud'] / resolucion).round() * resolucion

    grid = datos.groupby(['celda_lat', 'celda_lon'], observed=True).agg(
        total=('Src IP', 'count'),
        ips_unicas=('Src IP', 'nunique'),
        pais=('País', lambda x: x.mode().iloc[0] if not x.mode().empty else ''),
    ).reset_index()

    celdas = []
    for _, row in grid.iterrows():
        celdas.append({
            "lat": round(float(row['celda_lat']), 4),
            "lon": round(float(row['celda_lon']), 4),
            "total": int(row['total']),
            "ips": int(row['ips_unicas']),
            "pais": str(row['pais']),
        })

    return {
        "celdas": celdas,
        "total_puntos": len(datos),
        "total_celdas": len(celdas),
        "resolucion": resolucion,
    }


# ---------------------------------------------------------------------------
# n) GET /datos/mapa/puntos-todos - TODOS los puntos como Float32Array binario
# ---------------------------------------------------------------------------

@app.get("/datos/mapa/puntos-todos")
async def get_puntos_todos():
    """
    Retorna TODOS los puntos del dataset como Float32Array binario comprimido
    (gzip). Aprox 3-4 MB comprimido para ~1.6M puntos.
    Formato: [lat1, lon1, lat2, lon2, ...] en float32 little-endian.
    Headers: X-Total-Points, X-Raw-Bytes
    """
    global df
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    datos = df.dropna(subset=['Latitud', 'Longitud'])
    n_total = len(datos)

    # Extraer coordenadas como numpy array float32
    coords = datos[['Latitud', 'Longitud']].values.astype(np.float32)
    raw_bytes = coords.tobytes()

    # Comprimir con gzip
    compressed = gzip.compress(raw_bytes, compresslevel=6)

    return Response(
        content=compressed,
        media_type="application/octet-stream",
        headers={
            "X-Total-Points": str(n_total),
            "X-Raw-Bytes": str(len(raw_bytes)),
            "Access-Control-Expose-Headers": "X-Total-Points, X-Raw-Bytes",
        }
    )


# ---------------------------------------------------------------------------
# o) GET /datos/mapa/puntos-filtrados - Puntos filtrados como binario
# ---------------------------------------------------------------------------

@app.get("/datos/mapa/puntos-filtrados")
async def get_puntos_filtrados(label: str = "", pais: str = ""):
    """
    Retorna puntos filtrados como Float32Array binario comprimido.
    Filtra por label y/o país. Mismo formato que /puntos-todos.
    Headers: X-Total-Points
    """
    global df
    if df is None:
        raise HTTPException(503, 'Dataset no cargado')

    datos = df.dropna(subset=['Latitud', 'Longitud']).copy()

    if label and label.lower() != "todos":
        datos = datos[datos['Label'] == label]
    if pais and pais.lower() != "todos":
        datos = datos[datos['País'] == pais]

    n_total = len(datos)
    coords = datos[['Latitud', 'Longitud']].values.astype(np.float32)
    compressed = gzip.compress(coords.tobytes(), compresslevel=6)

    return Response(
        content=compressed,
        media_type="application/octet-stream",
        headers={
            "X-Total-Points": str(n_total),
            "Access-Control-Expose-Headers": "X-Total-Points",
        }
    )


# =============================================================================
# Punto de entrada - ejecutar con: uvicorn api:app --reload
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    print("🚀 SHIELD IoT API — http://0.0.0.0:8000")
    print("   Documentación: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)
