import pandas as pd
import random
from app.services.spatial_service import global_kd_tree
from app.services.clustering_service import run_dbscan_clustering

def get_global_telemetry():
    """
    Fase 7: Consolida toda la telemetría del sistema en un solo super-objeto JSON
    para el Dashboard Ejecutivo (SOC).
    """
    if global_kd_tree.root is None:
        raise Exception("El motor no está inicializado. Ejecute las Fases previas primero.")
        
    all_records = global_kd_tree.get_all_records()
    
    if not all_records:
        raise Exception("No hay datos cargados en el motor.")

    # 1. TIMELINE GLOBAL (Agrupación por hora de todos los ataques)
    df = pd.DataFrame(all_records)
    df['Timestamp'] = pd.to_datetime(df['Timestamp'])
    df_sorted = df.sort_values(by='Timestamp').set_index('Timestamp')
    
    # Agrupar por hora ('1H' o 'h')
    timeline_grouped = df_sorted.groupby(pd.Grouper(freq='1h')).size()
    
    timeline_data = []
    for ts, count in timeline_grouped.items():
        if count > 0:
            timeline_data.append({
                "time": ts.strftime('%Y-%m-%d %H:%M'),
                "attacks": int(count)
            })

    # 2. MACRO-CLUSTERS GLOBALES (DBSCAN con valores agresivos para aislar lo peor)
    # Buscamos súper botnets: Mínimo 50 ataques en radios de 500km
    clustering_results = run_dbscan_clustering(eps_km=500.0, min_samples=50)
    
    # 3. MAPA GLOBAL (Puntos de dispersión)
    # Extraemos todos los centroides de los clusters (rojo)
    map_points = []
    for c in clustering_results['clusters']:
        map_points.append({
            "lat": c['centroid'][0],
            "lon": c['centroid'][1],
            "type": "cluster",
            "weight": c['total_attacks'],
            "label": f"Botnet ASN {c['top_asns'][0]['asn'] if c['top_asns'] else 'N/A'}"
        })
        
    # Extraemos una muestra de 500 puntos aleatorios para dar contexto global (azul)
    # Muestreo para no saturar el DOM del navegador
    sample_size = min(500, len(all_records))
    sampled_records = random.sample(all_records, sample_size)
    for r in sampled_records:
        map_points.append({
            "lat": r['Latitude'],
            "lon": r['Longitude'],
            "type": "isolated",
            "weight": 1,
            "label": "Isolated Attack"
        })

    # 4. ALARMAS CRÍTICAS (Top ASNs de los clusters)
    alerts = []
    for c in clustering_results['clusters'][:10]: # Solo el top 10 de amenazas
        primary_asn = c['top_asns'][0]['asn'] if c['top_asns'] else 'Unknown'
        alerts.append({
            "severity": "CRITICAL",
            "message": f"DDoS Botnet Detectada. Origen predominante: ASN {primary_asn}",
            "attacks": c['total_attacks'],
            "countries": c['countries'],
            "ips_involved": c['total_ips']
        })

    return {
        "global_stats": {
            "total_threats": len(all_records),
            "active_botnets": len(clustering_results['clusters']),
            "isolated_noise": clustering_results['summary']['noise_attacks']
        },
        "timeline": timeline_data,
        "map_points": map_points,
        "alerts": alerts
    }
