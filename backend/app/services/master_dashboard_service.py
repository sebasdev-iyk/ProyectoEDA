import pandas as pd
from datetime import datetime, timedelta
from collections import defaultdict
from app.services.spatial_service import global_kd_tree, haversine_distance

def get_global_timeline():
    """Obtiene el volumen total de ataques por cada 15 minutos de todo el dataset"""
    records = global_kd_tree.get_all_records()
    if not records:
        raise Exception("No hay datos cargados en el árbol KD.")
        
    df = pd.DataFrame(records)
    df['Timestamp'] = pd.to_datetime(df['Timestamp'])
    df_sorted = df.sort_values(by='Timestamp').set_index('Timestamp')
    
    # Agrupar por 15 minutos
    timeline_grouped = df_sorted.groupby(pd.Grouper(freq='15min')).size()
    
    timeline_data = []
    for ts, count in timeline_grouped.items():
        if count > 0:
            timeline_data.append({
                "time": ts.isoformat(),
                "display_time": ts.strftime('%H:%M'),
                "attacks": int(count)
            })
            
    return {"timeline": timeline_data}

import bisect

_cached_records = None
_cached_timestamps = None

def _get_cached_records():
    global _cached_records, _cached_timestamps
    # Invalidar caché si el árbol creció o se reconstruyó
    if _cached_records is None or len(_cached_records) != global_kd_tree.size:
        records = global_kd_tree.get_all_records()
        if not records:
            return [], []
            
        for r in records:
            if '_dt' not in r:
                r['_dt'] = datetime.fromisoformat(r['Timestamp'])
        records.sort(key=lambda x: x['_dt'])
        _cached_records = records
        _cached_timestamps = [r['_dt'] for r in records]
    return _cached_records, _cached_timestamps

_cached_window_tree = None
_cached_window_time = None

def analyze_master_window(start_time_iso: str, end_time_iso: str, eps_km: float, min_samples: int, protocol: str = None, country: str = None):
    global _cached_window_tree, _cached_window_time
    """Ejecuta DBSCAN sobre una ventana temporal estricta y filtros seleccionados por el usuario."""
    start_time = datetime.fromisoformat(start_time_iso)
    end_time = datetime.fromisoformat(end_time_iso)
    
    records, timestamps = _get_cached_records()
    
    # 1. Búsqueda Binaria O(log N) para filtrar por tiempo
    start_idx = bisect.bisect_left(timestamps, start_time)
    end_idx = bisect.bisect_right(timestamps, end_time)
    
    window_records = records[start_idx:end_idx]
    
    live_records = []
    for r in window_records:
        if protocol and protocol != "ALL" and str(r.get('Protocol')).upper() != protocol.upper():
            continue
        if country and country != "ALL" and str(r.get('Country')).upper() != country.upper():
            continue
        live_records.append(r)
            
    # Agrupar coordenadas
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

    # Construir un KD-Tree Dinámico solo para esta ventana temporal
    from app.services.spatial_service import SpatialKDTree
    window_tree = SpatialKDTree()
    if live_records:
        window_tree.build_from_dataframe(pd.DataFrame(live_records))
        
    global _cached_window_tree, _cached_window_time
    _cached_window_tree = window_tree
    _cached_window_time = (start_time_iso, end_time_iso)

    # DBSCAN al vuelo optimizado con el KD-Tree dinámico y Memoización
    coords_list = list(unique_points.keys())
    visited = set()
    clusters = []
    noise_points = []
    
    neighborhood_memo = {}
    def get_neighbors(coord):
        if coord in neighborhood_memo:
            return neighborhood_memo[coord]
        if window_tree:
            nr = window_tree.search_radius(coord[0], coord[1], eps_km)
            nc = set((res['Latitude'], res['Longitude']) for res in nr)
        else:
            nc = set()
        neighborhood_memo[coord] = nc
        return nc
    
    for coord in coords_list:
        if coord in visited:
            continue
        visited.add(coord)
        
        neighbors_coords = get_neighbors(coord)
        neighborhood_weight = sum(unique_points[c]['count'] for c in neighbors_coords if c in unique_points)
        
        if neighborhood_weight < min_samples:
            noise_points.append({'coord': coord, 'weight': unique_points[coord]['count']})
        else:
            current_cluster = {
                'id': len(clusters) + 1,
                'total_attacks': 0,
                'total_ips': 0,
                'points': [],
                'asns': defaultdict(int),
                'countries': set()
            }
            
            seeds = list(neighbors_coords)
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
                    
                    seed_neighbors_coords = get_neighbors(current_seed)
                    seed_weight = sum(unique_points[c]['count'] for c in seed_neighbors_coords if c in unique_points)
                    if seed_weight >= min_samples:
                        for nc in seed_neighbors_coords:
                            if nc not in visited:
                                seeds.append(nc)
                                
            current_cluster['countries'] = list(current_cluster['countries'])
            sorted_asns = sorted(current_cluster['asns'].items(), key=lambda x: x[1], reverse=True)
            current_cluster['top_asns'] = [{"asn": k, "count": v} for k, v in sorted_asns[:3]]
            
            avg_lat = sum(p['coord'][0] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            avg_lon = sum(p['coord'][1] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            current_cluster['centroid'] = (round(avg_lat, 4), round(avg_lon, 4))
            
            del current_cluster['points']
            del current_cluster['asns']
            clusters.append(current_cluster)
            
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
            "message": f"DDoS Botnet Detectada. Origen predominante: ASN {primary_asn}",
            "attacks": c['total_attacks'],
            "countries": c['countries']
        })

    # Extraer raw feed (máximo 20 logs aleatorios o recientes) para la terminal en vivo
    import random
    raw_feed = []
    sample_size = min(20, len(live_records))
    if sample_size > 0:
        sampled_records = random.sample(live_records, sample_size)
        for r in sampled_records:
            raw_feed.append({
                "ip": r.get('Src IP', 'Unknown'),
                "protocol": r.get('Protocol', 'TCP'),
                "country": r.get('Country', 'Unknown'),
                "timestamp": r.get('Timestamp', '')
            })

    return {
        "start_time": start_time_iso,
        "end_time": end_time_iso,
        "active_attacks": len(live_records),
        "active_clusters": len(clusters),
        "map_points": map_points,
        "alerts": alerts,
        "raw_feed": raw_feed
    }

def analyze_master_radar(lat: float, lon: float, k: int = 50):
    """Ejecuta una búsqueda k-NN desde un punto clickeado por el usuario en el mapa."""
    global _cached_window_tree
    
    tree_to_search = _cached_window_tree if _cached_window_tree and _cached_window_tree.root else global_kd_tree
    
    nearest = tree_to_search.search_knn(lat, lon, k)
    if not nearest:
        return {"radar_center": [lat, lon], "radius_km": 0, "points": []}
        
    points = []
    max_dist = 0
    for res in nearest:
        dist = res['distance_km']
        if dist > max_dist: max_dist = dist
        points.append({
            "lat": res['Latitude'],
            "lon": res['Longitude'],
            "ip": res['Src IP'],
            "distance": round(dist, 2)
        })
        
    return {
        "radar_center": [lat, lon],
        "radius_km": round(max_dist, 2),
        "points": points
    }
