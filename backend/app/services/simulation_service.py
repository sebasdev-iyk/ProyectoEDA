from datetime import datetime, timedelta
import math
from collections import defaultdict
from app.services.spatial_service import global_kd_tree, haversine_distance

_cached_timeline = None
_min_time = None
_max_time = None

def get_simulation_bounds():
    """Devuelve los límites temporales del dataset para que el frontend inicialice su reloj."""
    global _min_time, _max_time
    
    if _min_time is not None:
        return {"min_time": _min_time.isoformat(), "max_time": _max_time.isoformat()}
        
    records = global_kd_tree.get_all_records()
    if not records:
        raise Exception("No hay datos cargados en el árbol KD.")
        
    times = [datetime.fromisoformat(r['Timestamp']) for r in records if r.get('Timestamp')]
    _min_time = min(times)
    _max_time = max(times)
    
    return {"min_time": _min_time.isoformat(), "max_time": _max_time.isoformat()}

def run_live_simulation(virtual_time_iso: str, window_minutes: int, eps_km: float, min_samples: int):
    """
    Filtra los ataques vivos en la ventana [virtual_time - window_minutes, virtual_time]
    y ejecuta un DBSCAN al vuelo (O(N^2) sobre subset) para detectar botnets activas.
    """
    v_time = datetime.fromisoformat(virtual_time_iso)
    start_time = v_time - timedelta(minutes=window_minutes)
    
    records = global_kd_tree.get_all_records()
    
    # 1. Filtrar ataques "Vivos" (Activos en esta ventana de tiempo)
    live_records = []
    for r in records:
        r_time = datetime.fromisoformat(r['Timestamp'])
        if start_time <= r_time <= v_time:
            live_records.append(r)
            
    # 2. Agrupar por coordenadas exactas (Weighted Points)
    unique_points = {}
    for r in live_records:
        coord = (r['Latitude'], r['Longitude'])
        if coord not in unique_points:
            unique_points[coord] = {
                'count': 0,
                'asns': defaultdict(int),
                'ips': set(),
                'country': r.get('Country', 'Unknown')
            }
        unique_points[coord]['count'] += 1
        unique_points[coord]['ips'].add(r['Src IP'])
        asn = r.get('ASN')
        if asn is not None and str(asn).lower() not in ['nan', 'none']:
            try:
                unique_points[coord]['asns'][int(float(asn))] += 1
            except:
                pass
            
    # 3. DBSCAN "Al vuelo" (Solo sobre puntos activos, no usamos KD-Tree para evitar cruce temporal)
    coords_list = list(unique_points.keys())
    visited = set()
    clusters = []
    noise_points = []
    
    for i, coord in enumerate(coords_list):
        if coord in visited:
            continue
        visited.add(coord)
        
        # Buscar vecinos en tiempo real (Haversine directo, rápido porque len(coords_list) es pequeño)
        neighbors = []
        for c in coords_list:
            if haversine_distance(coord[0], coord[1], c[0], c[1]) <= eps_km:
                neighbors.append(c)
                
        neighborhood_weight = sum(unique_points[c]['count'] for c in neighbors)
        
        if neighborhood_weight < min_samples:
            noise_points.append({'coord': coord, 'weight': unique_points[coord]['count']})
        else:
            # Nuevo Cluster (Botnet activa)
            current_cluster = {
                'id': len(clusters) + 1,
                'total_attacks': 0,
                'total_ips': 0,
                'points': [],
                'asns': defaultdict(int),
                'countries': set()
            }
            
            seeds = list(neighbors)
            while seeds:
                current_seed = seeds.pop(0)
                
                if current_seed not in [p['coord'] for p in current_cluster['points']]:
                    seed_data = unique_points[current_seed]
                    current_cluster['total_attacks'] += seed_data['count']
                    current_cluster['total_ips'] += len(seed_data['ips'])
                    current_cluster['countries'].add(seed_data['country'])
                    current_cluster['points'].append({'coord': current_seed, 'weight': seed_data['count']})
                    for asn, count in seed_data['asns'].items():
                        current_cluster['asns'][asn] += count
                        
                if current_seed not in visited:
                    visited.add(current_seed)
                    # Encontrar vecinos de la semilla
                    seed_neighbors = [c for c in coords_list if haversine_distance(current_seed[0], current_seed[1], c[0], c[1]) <= eps_km]
                    seed_weight = sum(unique_points[c]['count'] for c in seed_neighbors)
                    if seed_weight >= min_samples:
                        for nc in seed_neighbors:
                            if nc not in visited:
                                seeds.append(nc)
                                
            # Formatear cluster
            current_cluster['countries'] = list(current_cluster['countries'])
            sorted_asns = sorted(current_cluster['asns'].items(), key=lambda x: x[1], reverse=True)
            current_cluster['top_asns'] = [{"asn": k, "count": v} for k, v in sorted_asns[:3]]
            
            avg_lat = sum(p['coord'][0] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            avg_lon = sum(p['coord'][1] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            current_cluster['centroid'] = (round(avg_lat, 4), round(avg_lon, 4))
            
            del current_cluster['points']
            del current_cluster['asns']
            clusters.append(current_cluster)
            
    # Formatear Puntos para el Mapa
    map_points = []
    for c in clusters:
        map_points.append({
            "lat": c['centroid'][0],
            "lon": c['centroid'][1],
            "type": "cluster",
            "weight": c['total_attacks'],
            "label": f"Botnet ASN {c['top_asns'][0]['asn'] if c['top_asns'] else 'Unknown'}"
        })
    for n in noise_points:
        map_points.append({
            "lat": n['coord'][0],
            "lon": n['coord'][1],
            "type": "isolated",
            "weight": n['weight']
        })
        
    alerts = []
    for c in clusters:
        primary_asn = c['top_asns'][0]['asn'] if c['top_asns'] else 'Unknown'
        alerts.append({
            "severity": "CRITICAL",
            "message": f"ALERTA: DDoS Botnet Detectada. Origen: ASN {primary_asn}",
            "attacks": c['total_attacks'],
            "countries": c['countries']
        })

    return {
        "virtual_time": virtual_time_iso,
        "active_attacks": len(live_records),
        "active_clusters": len(clusters),
        "map_points": map_points,
        "alerts": alerts
    }
