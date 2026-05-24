import pandas as pd
from datetime import datetime

def analyze_spatiotemporal(spatial_results: list, window_minutes: int, threshold: int):
    """
    Fase 4: Análisis Temporal.
    Recibe los ataques ya filtrados por el KD-Tree (proximidad espacial)
    y los agrupa cronológicamente (sincronía) para detectar campañas coordinadas.
    """
    if not spatial_results:
        return {
            "summary": {"total_events": 0, "campaigns_detected": 0, "isolated_attacks": 0},
            "timeline": []
        }

    # Convertir a DataFrame para aprovechar pandas Time-Binning
    df = pd.DataFrame(spatial_results)
    
    # Asegurar que Timestamp sea datetime
    df['Timestamp'] = pd.to_datetime(df['Timestamp'])
    
    # Ordenar cronológicamente
    df = df.sort_values(by='Timestamp')
    
    # Agrupar por la ventana de tiempo especificada
    # Usamos freq=f'{window_minutes}min' o f'{window_minutes}T'
    # df.set_index('Timestamp') nos permite usar resample
    df_indexed = df.set_index('Timestamp')
    
    # Agrupamos todas las filas en intervalos de N minutos
    freq = f'{window_minutes}min'
    
    grouped = df_indexed.groupby(pd.Grouper(freq=freq))
    
    timeline = []
    campaigns_count = 0
    isolated_count = 0
    
    for time_window, group in grouped:
        if group.empty:
            continue
            
        attack_count = len(group)
        is_campaign = attack_count >= threshold
        
        if is_campaign:
            campaigns_count += 1
        else:
            isolated_count += attack_count
            
        # Extraer IPs involucradas
        unique_ips = group['Src IP'].unique().tolist()
        
        # Preparar el registro para el frontend
        timeline.append({
            "window_start": time_window.strftime('%Y-%m-%d %H:%M:%S'),
            "attack_count": attack_count,
            "is_campaign": is_campaign,
            "unique_ips_count": len(unique_ips),
            "sample_ips": unique_ips[:5], # Mostrar hasta 5 IPs como muestra
            "predominant_label": group['Label'].mode()[0] if not group['Label'].empty else "Unknown"
        })

    return {
        "summary": {
            "total_events": len(df),
            "campaigns_detected": campaigns_count,
            "isolated_attacks": isolated_count
        },
        "timeline": timeline
    }
