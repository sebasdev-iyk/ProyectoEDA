# SHIELD IoT — API REST (Fase 5)

API REST para consultas espaciales (KD-Tree) y temporales del proyecto SHIELD IoT.
Expone 8 endpoints que permiten buscar ataques por proximidad geográfica, detectar
campañas coordinadas y analizar la actividad espacio-temporal.

## Requisitos

```bash
pip install -r requirements_api.txt
```

Dependencias: `fastapi`, `uvicorn`, `pandas`, `numpy`.

## Inicio rápido

```bash
# Desde el directorio del proyecto
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

La API tarda ~15–30 segundos en cargar el dataset y construir el KD-Tree.
Una vez lista, verás:

```
✅ API iniciada en 24.53s
   Nodos indexados: 1,616,645
```

### Documentación interactiva (Swagger UI)

Abre en tu navegador: http://localhost:8000/docs

## Endpoints

| Método | Ruta               | Descripción                              |
|--------|--------------------|------------------------------------------|
| GET    | `/health`          | Health check                             |
| POST   | `/knn`             | K vecinos más cercanos                   |
| POST   | `/range`           | Búsqueda por radio geográfico            |
| GET    | `/estadisticas`    | Estadísticas generales del dataset       |
| POST   | `/campanas`        | Detecta campañas coordinadas             |
| GET    | `/hotspots`        | Hotspots geográficos de actividad        |
| POST   | `/analisis_temporal` | Análisis espacio-temporal              |
| POST   | `/geoip`           | Geolocaliza una dirección IP             |

### 1. Health Check

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "nodos_indexados": 1616645,
  "ips_mapeadas": 157716,
  "registros_totales": 1737880,
  "timestamp": "2026-05-23 12:00:00"
}
```

### 2. KNN — K Vecinos Más Cercanos

```bash
curl -X POST http://localhost:8000/knn \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.68, "lon": 139.65, "k": 5}'
```

```json
{
  "centro": {"lat": 35.68, "lon": 139.65},
  "k": 5,
  "resultados": [
    {
      "ip": "124.86.76.122",
      "pais": "Japan",
      "ciudad": "Hanamigawa",
      "lat": 35.69,
      "lon": 140.0964,
      "label": "ddospot",
      "timestamp": "2023-02-05 23:19:03",
      "asn": 4713,
      "distancia_km": 37.67
    }
  ],
  "tiempo_ms": 3.45
}
```

### 3. Range — Búsqueda por Radio

```bash
curl -X POST http://localhost:8000/range \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.68, "lon": 139.65, "radio_km": 500}'
```

```json
{
  "centro": {"lat": 35.68, "lon": 139.65},
  "radio_km": 500,
  "total_resultados": 3742,
  "resultados": [...],
  "tiempo_ms": 12.87
}
```

### 4. Estadísticas

```bash
curl http://localhost:8000/estadisticas
```

### 5. Campañas Coordinadas

```bash
curl -X POST http://localhost:8000/campanas \
  -H "Content-Type: application/json" \
  -d '{"radio_km": 500, "ventana_minutos": 30, "top_n": 10}'
```

### 6. Hotspots

```bash
curl "http://localhost:8000/hotspots?top_n=10"
```

### 7. Análisis Temporal

```bash
curl -X POST http://localhost:8000/analisis_temporal \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.68, "lon": 139.65, "radio_km": 200, "ventana_minutos": 60}'
```

### 8. Geolocalizar IP

```bash
curl -X POST http://localhost:8000/geoip \
  -H "Content-Type: application/json" \
  -d '{"ip": "211.18.50.113"}'
```

```json
{
  "ip": "211.18.50.113",
  "pais": "Japan",
  "ciudad": "Matsubara",
  "lat": 34.56,
  "lon": 135.55,
  "asn": 4713,
  "isp": "NTT DOCOMO BUSINESS,Inc."
}
```

## Arquitectura

```
                    ┌─────────────┐
                    │   Cliente   │
                    │ (curl, API) │
                    └──────┬──────┘
                           │ HTTP
                    ┌──────▼──────┐
                    │  FastAPI    │
                    │  (api.py)   │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
       ┌──────▼──────┐ ┌──▼───┐ ┌─────▼──────┐
       │   KD-Tree   │ │Mapa  │ │Estadísticas│
       │  (kdtree.py) │ │GeoIP │ │ (cache)    │
       └──────┬──────┘ └──────┘ └────────────┘
              │
       ┌──────▼──────┐
       │dataset_geo  │
       │.csv (1.7M)  │
       └─────────────┘
```

## Rendimiento

| Consulta           | Tiempo típico |
|--------------------|---------------|
| Health             | <1 ms         |
| KNN (k=10)         | 1–10 ms       |
| Range (500 km)     | 5–100 ms      |
| Estadísticas       | <1 ms (cache) |
| Campañas           | 5–30 s        |
| Hotspots           | 10–30 s       |
| Análisis temporal  | 10–200 ms     |
| GeoIP              | <1 ms         |

## Notas

- El dataset se carga **una sola vez** al iniciar la API.
- El KD-Tree se construye en memoria (~4–15 segundos para 1.6M puntos).
- Las estadísticas globales se calculan al startup y se cachean.
- CORS está habilitado para todos los orígenes (desarrollo frontend).
- La documentación Swagger está disponible en `/docs`.
