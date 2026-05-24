from app.services.spatial_service import global_kd_tree, haversine_distance
from collections import defaultdict

def run_dbscan_clustering(eps_km: float, min_samples: int):
    """
    Fase 6: Ejecuta DBSCAN 100% nativo apoyado en el KD-Tree.
    Para optimizar el rendimiento O(N log N), primero comprimimos espacialmente
    los ataques en "Puntos Únicos" y usamos sus pesos (cantidad de ataques).
    """
    if global_kd_tree.root is None:
        raise Exception("El KD-Tree no está construido. Ejecuta la Fase 3 primero.")
        
    all_records = global_kd_tree.get_all_records()
    
    # 1. Compresión Espacial (Weighted Points)
    # Agrupamos por coordenadas exactas porque miles de ataques provienen de la misma IP/Ciudad
    unique_points = {}
    for r in all_records:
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
            
    # 2. DBSCAN Core
    visited = set()
    clusters = []
    noise_count = 0
    
    # Lista de coordenadas únicas
    coords_list = list(unique_points.keys())
    
    for coord in coords_list:
        if coord in visited:
            continue
            
        visited.add(coord)
        
        # Buscar vecinos usando nuestro KD-Tree
        # (El KDTree devuelve todos los registros, nosotros extraemos las coords únicas cercanas)
        neighbors_records = global_kd_tree.search_radius(coord[0], coord[1], eps_km)
        
        # Extraer coordenadas únicas de los vecinos
        neighbors_coords = set((nr['Latitude'], nr['Longitude']) for nr in neighbors_records)
        
        # Calcular el "peso total" de este vecindario (suma de ataques de todas las coords vecinas)
        neighborhood_weight = sum(unique_points[c]['count'] for c in neighbors_coords if c in unique_points)
        
        if neighborhood_weight < min_samples:
            # Es Ruido (Ataque Aislado)
            noise_count += unique_points[coord]['count']
        else:
            # Encontramos un Cluster (Botnet / Campaña)
            current_cluster = {
                'id': len(clusters) + 1,
                'total_attacks': 0,
                'total_ips': 0,
                'points': [],
                'asns': defaultdict(int),
                'countries': set()
            }
            
            # Expandir Cluster
            seeds = list(neighbors_coords)
            
            while seeds:
                current_seed = seeds.pop(0)
                
                # Si esta semilla ya fue procesada y no forma parte del cluster, saltamos
                # (Nota en DBSCAN estándar, el ruido puede pasar a ser frontera de un cluster)
                
                # Añadir al cluster si no está ya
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
                    
                    seed_neighbors_records = global_kd_tree.search_radius(current_seed[0], current_seed[1], eps_km)
                    seed_neighbors_coords = set((nr['Latitude'], nr['Longitude']) for nr in seed_neighbors_records)
                    
                    seed_weight = sum(unique_points[c]['count'] for c in seed_neighbors_coords if c in unique_points)
                    
                    if seed_weight >= min_samples:
                        # Añadir nuevos vecinos a la semilla para seguir expandiendo
                        for new_c in seed_neighbors_coords:
                            if new_c not in visited:
                                seeds.append(new_c)
                                
            # Convertir sets y dicts a listas para JSON
            current_cluster['countries'] = list(current_cluster['countries'])
            
            # Ordenar ASNs por volumen (Top ASNs culpables)
            sorted_asns = sorted(current_cluster['asns'].items(), key=lambda x: x[1], reverse=True)
            current_cluster['top_asns'] = [{"asn": k, "count": v} for k, v in sorted_asns[:5]]
            del current_cluster['asns'] # Limpiar dict intermedio
            
            # Calcular centroide del cluster
            avg_lat = sum(p['coord'][0] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            avg_lon = sum(p['coord'][1] * p['weight'] for p in current_cluster['points']) / current_cluster['total_attacks']
            current_cluster['centroid'] = (round(avg_lat, 4), round(avg_lon, 4))
            del current_cluster['points'] # No enviar todos los puntos al frontend, es pesado
            
            clusters.append(current_cluster)
            
    # Ordenar clusters por tamaño
    clusters.sort(key=lambda x: x['total_attacks'], reverse=True)
    
    return {
        "summary": {
            "total_analyzed": len(all_records),
            "noise_attacks": noise_count,
            "clusters_found": len(clusters),
            "clustered_attacks": sum(c['total_attacks'] for c in clusters)
        },
        "clusters": clusters
    }
