#!/usr/bin/env python3
"""
generar_dashboard_data.py — Genera datos para el dashboard SHIELD IoT
================================================================================
Lee el dataset geo.csv, calcula todas las estadísticas y las guarda como JSON
para embeker en el dashboard HTML.

Proyecto: SHIELD IoT — Spatial Hybrid Indexing for Enhanced Lateral Detection
"""

import pandas as pd
import numpy as np
import json
import time
import os
import sys
from collections import Counter

# ── Configuración ──────────────────────────────────────────────────────────
CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dataset_geo.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard_data.json")
CHUNK_SIZE = 200000  # Procesar en chunks para memoria limitada

print("=" * 65)
print("  SHIELD IoT — Generador de datos para Dashboard")
print("=" * 65)

t0_total = time.time()

# ── Cargar dataset completo ──────────────────────────────────────────────────
print(f"\n📂 Cargando dataset: {CSV_PATH}")
print(f"   (procesando en chunks de {CHUNK_SIZE:,} filas)...")

df = pd.read_csv(CSV_PATH)
print(f"   ✓ {len(df):,} registros cargados")

# ── Columnas disponibles ─────────────────────────────────────────────────────
print(f"   ✓ Columnas: {list(df.columns)}")

# ── Filtrar coordenadas válidas ──────────────────────────────────────────────
mask_coords = df['Latitud'].notna() & df['Longitud'].notna()
df_coords = df[mask_coords].reset_index(drop=True).copy()
total_ataques = len(df_coords)
print(f"   ✓ {total_ataques:,} registros con coordenadas válidas")

# ── Estadísticas generales ────────────────────────────────────────────────────
print(f"\n📊 Calculando estadísticas generales...")

ips_unicas = int(df_coords['Src IP'].nunique())
paises_unicos = int(df['País'].nunique())
asns_unicos = int(df['ASN'].nunique())
ciudades_unicas = int(df_coords['Ciudad'].nunique())

ts = pd.to_datetime(df_coords['Timestamp'])
fecha_inicio = ts.min().strftime('%Y-%m-%d %H:%M:%S')
fecha_fin = ts.max().strftime('%Y-%m-%d %H:%M:%S')
dias_cobertura = round((ts.max() - ts.min()).total_seconds() / 86400, 1)

print(f"   ✓ IPs únicas: {ips_unicas:,}")
print(f"   ✓ Países: {paises_unicos}")
print(f"   ✓ ASNs: {asns_unicos}")
print(f"   ✓ Ciudades: {ciudades_unicas}")
print(f"   ✓ Rango: {fecha_inicio} → {fecha_fin} ({dias_cobertura} días)")

# ── TOP 10 PAÍSES ────────────────────────────────────────────────────────────
print(f"\n🌍 Calculando Top 10 Países...")
top_paises_raw = df_coords['País'].value_counts().head(10)
top_paises = []
for pais, count in top_paises_raw.items():
    subset = df_coords[df_coords['País'] == pais]
    ips_pais = int(subset['Src IP'].nunique())
    asns_pais = int(subset['ASN'].nunique())
    lat_media = round(float(subset['Latitud'].mean()), 2)
    lon_media = round(float(subset['Longitud'].mean()), 2)
    top_paises.append({
        'pais': pais,
        'ataques': int(count),
        'porcentaje': round(float(count / total_ataques * 100), 2),
        'ips_unicas': ips_pais,
        'asns_unicos': asns_pais,
        'lat': lat_media,
        'lon': lon_media
    })
print(f"   ✓ Top 10 países calculados")

# ── TOP 10 ASN ───────────────────────────────────────────────────────────────
print(f"\n🔢 Calculando Top 10 ASN...")
df_asn = df[df['ASN'].notna()].copy()
df_asn['ASN'] = df_asn['ASN'].astype(int)
total_asn = len(df_asn)

top_asn_raw = df_asn.groupby('ASN').agg(
    total_ataques=('Label', 'count'),
    nombre_isp=('ISP', lambda x: x.mode().iloc[0] if not x.mode().empty else 'Desconocido'),
    ips_unicas=('Src IP', 'nunique'),
    paises=('País', 'nunique'),
).reset_index().sort_values('total_ataques', ascending=False).head(10)

top_asn = []
for _, row in top_asn_raw.iterrows():
    top_asn.append({
        'asn': int(row['ASN']),
        'ataques': int(row['total_ataques']),
        'porcentaje': round(float(row['total_ataques'] / total_asn * 100), 2),
        'isp': row['nombre_isp'],
        'ips_unicas': int(row['ips_unicas']),
        'paises': int(row['paises']),
    })
print(f"   ✓ Top 10 ASN calculados")

# ── TIMELINE (ataques por hora, ~168 horas = 7 días) ─────────────────────────
print(f"\n📈 Calculando timeline (ataques por hora)...")
df_temp = df_coords.copy()
df_temp['hora'] = ts.dt.floor('h')
timeline_raw = df_temp.groupby('hora').size().reset_index(name='ataques').sort_values('hora')
timeline = []
for _, row in timeline_raw.iterrows():
    timeline.append({
        'periodo': row['hora'].strftime('%Y-%m-%d %H:%M:%S'),
        'ataques': int(row['ataques'])
    })
print(f"   ✓ Timeline: {len(timeline)} periodos horarios")

# ── MAPA PUNTOS (top 100 ubicaciones) ────────────────────────────────────────
print(f"\n🗺️  Calculando top ubicaciones para mapa...")
# Agrupar por latitud/longitud redondeada a 2 decimales
df_temp = df_coords.copy()
df_temp['lat_r'] = df_temp['Latitud'].round(2)
df_temp['lon_r'] = df_temp['Longitud'].round(2)
ubicaciones = df_temp.groupby(['lat_r', 'lon_r']).agg(
    ataques=('Label', 'count'),
    ips=('Src IP', 'nunique'),
    pais=('País', lambda x: x.mode().iloc[0] if not x.mode().empty else 'Desconocido'),
    ciudad=('Ciudad', lambda x: x.mode().iloc[0] if not x.mode().empty else ''),
    asn_top=('ASN', lambda x: int(x.mode().iloc[0]) if not x.mode().empty and pd.notna(x.mode().iloc[0]) else 0),
).reset_index().sort_values('ataques', ascending=False).head(100)

mapa_puntos = []
for _, row in ubicaciones.iterrows():
    mapa_puntos.append({
        'lat': float(row['lat_r']),
        'lon': float(row['lon_r']),
        'ataques': int(row['ataques']),
        'ips': int(row['ips']),
        'pais': row['pais'],
        'ciudad': row['ciudad'],
        'asn_top': int(row['asn_top'])
    })

# También generar datos para heatmap (todos los puntos, sampleados)
heatmap_sample = df_coords.sample(n=min(50000, len(df_coords)), random_state=42)
heatmap_data = []
for _, row in heatmap_sample.iterrows():
    heatmap_data.append([
        float(row['Latitud']),
        float(row['Longitud']),
        1  # intensidad
    ])
print(f"   ✓ Mapa puntos: {len(mapa_puntos)} ubicaciones top")
print(f"   ✓ Heatmap: {len(heatmap_data)} puntos sampleados")

# ── REGIONES CRÍTICAS ────────────────────────────────────────────────────────
print(f"\n🔥 Calculando regiones críticas...")
# Agrupar por país+ciudad para encontrar regiones
regiones_raw = df_coords.groupby(['País', 'Ciudad']).agg(
    total_ataques=('Label', 'count'),
    lat=('Latitud', 'mean'),
    lon=('Longitud', 'mean'),
    ips=('Src IP', 'nunique'),
    asn_top=('ASN', lambda x: int(x.mode().iloc[0]) if not x.mode().empty and pd.notna(x.mode().iloc[0]) else 0),
).reset_index().sort_values('total_ataques', ascending=False).head(20)

regiones_criticas = []
for _, row in regiones_raw.iterrows():
    ataques = int(row['total_ataques'])
    if ataques > 50000:
        criticidad = 'CRÍTICA'
    elif ataques > 20000:
        criticidad = 'ALTA'
    elif ataques > 5000:
        criticidad = 'MEDIA'
    else:
        criticidad = 'BAJA'
    
    regiones_criticas.append({
        'region': f"{row['Ciudad']}, {row['País']}",
        'pais': row['País'],
        'ciudad': row['Ciudad'],
        'lat': round(float(row['lat']), 4),
        'lon': round(float(row['lon']), 4),
        'ataques': ataques,
        'ips': int(row['ips']),
        'asn_top': int(row['asn_top']),
        'criticidad': criticidad
    })
print(f"   ✓ {len(regiones_criticas)} regiones críticas calculadas")

# ── CAMPANAS COORDINADAS ─────────────────────────────────────────────────────
print(f"\n🚨 Detectando campañas coordinadas...")
# Buscar ventanas de 30 min con alta concentración multi-IP multi-país
df_ven = df_coords.copy()
ts_ven = pd.to_datetime(df_ven['Timestamp'])
df_ven['ventana'] = ts_ven.dt.floor('30min')
df_ven['lat_r'] = df_ven['Latitud'].round(0)  # ~55km celdas
df_ven['lon_r'] = df_ven['Longitud'].round(0)

# Agrupar por ventana + celda geográfica
campanas_raw = df_ven.groupby(['ventana', 'lat_r', 'lon_r']).agg(
    total_ataques=('Label', 'count'),
    ips=('Src IP', 'nunique'),
    paises=('País', 'nunique'),
    lista_paises=('País', lambda x: list(x.value_counts().head(5).index)),
    pais_top=('País', lambda x: x.mode().iloc[0] if not x.mode().empty else ''),
).reset_index()

# Filtrar campañas: >= 3 IPs, >= 3 países
campanas_filtradas = campanas_raw[
    (campanas_raw['ips'] >= 3) & 
    (campanas_raw['paises'] >= 3)
].sort_values('total_ataques', ascending=False).head(15)

campanas = []
for _, row in campanas_filtradas.iterrows():
    campanas.append({
        'fecha': row['ventana'].strftime('%Y-%m-%d'),
        'hora': row['ventana'].strftime('%H:%M'),
        'ventana': row['ventana'].strftime('%Y-%m-%d %H:%M:%S'),
        'lat': float(row['lat_r']),
        'lon': float(row['lon_r']),
        'ataques': int(row['total_ataques']),
        'ips': int(row['ips']),
        'paises': int(row['paises']),
        'lista_paises': row['lista_paises'],
        'pais_top': row['pais_top'],
    })
print(f"   ✓ {len(campanas)} campañas coordinadas detectadas")

# ── Distribución por hora del día ────────────────────────────────────────────
print(f"\n⏰ Calculando distribución horaria...")
df_hour = df_coords.copy()
df_hour['hora_dia'] = ts.dt.hour
dist_hora = df_hour.groupby('hora_dia').size()
distribucion_horaria = [int(dist_hora.get(h, 0)) for h in range(24)]

# ── Distribución por día ─────────────────────────────────────────────────────
df_dow = df_coords.copy()
dias_orden = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
nombres_dias_es = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
df_dow['dia'] = ts.dt.day_name()
dist_dia = df_dow.groupby('dia').size()
distribucion_diaria = []
for d in dias_orden:
    count = int(dist_dia.get(d, 0))
    distribucion_diaria.append({
        'dia': nombres_dias_es[dias_orden.index(d)],
        'ataques': count
    })

# ── DATOS DE PROTOCOLOS ─────────────────────────────────────────────────────
protocolos_raw = df_coords['Protocol'].value_counts().head(5)
proto_map = {6: 'TCP', 17: 'UDP', 1: 'ICMP', 2: 'IGMP', 132: 'SCTP'}
distribucion_protocolos = []
for proto, count in protocolos_raw.items():
    distribucion_protocolos.append({
        'protocolo': proto_map.get(int(proto), f'Proto-{proto}'),
        'ataques': int(count)
    })

# ── DISTRIBUCIÓN DE LABELS ──────────────────────────────────────────────────
labels_raw = df_coords['Label'].value_counts()
distribucion_labels = []
for label, count in labels_raw.items():
    distribucion_labels.append({
        'label': label,
        'ataques': int(count)
    })

# ── MUESTRA PARA EXPLORADOR (primeras 1000 filas) ──────────────────────────
print(f"\n📋 Generando muestra para explorador de datos...")
cols_explorador = ['Src IP', 'Dst IP', 'Timestamp', 'Protocol', 'Flow Duration',
                   'Label', 'Latitud', 'Longitud', 'País', 'Ciudad', 'ASN', 'ISP']
muestra = df_coords[cols_explorador].head(1000).copy()
# Convertir valores NaN/None a None para JSON
muestra = muestra.where(pd.notna(muestra), None)
# Convertir ASN a int donde sea posible (se maneja None después)
explorador_muestra = []
for _, row in muestra.iterrows():
    entry = {}
    for col in cols_explorador:
        val = row[col]
        if col == 'ASN' and val is not None:
            try:
                val = int(val)
            except (ValueError, TypeError):
                val = None
        # Coerce numpy types to native Python
        if hasattr(val, 'item'):
            val = val.item()
        entry[col] = val
    explorador_muestra.append(entry)
explorador_total = len(df_coords)
print(f"   ✓ Muestra: {len(explorador_muestra)} registros")
print(f"   ✓ Total dataset: {explorador_total:,} registros")

# ── MONTAR JSON FINAL ────────────────────────────────────────────────────────
print(f"\n📦 Montando estructura JSON...")

datos = {
    "generado": time.strftime('%Y-%m-%d %H:%M:%S'),
    "version": "1.0.0",
    "proyecto": "SHIELD IoT — Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT",
    
    # Estadísticas globales
    "total_ataques": total_ataques,
    "ips_unicas": ips_unicas,
    "paises": paises_unicos,
    "asns": asns_unicos,
    "ciudades": ciudades_unicas,
    "rango_fechas": {
        "inicio": fecha_inicio,
        "fin": fecha_fin
    },
    "dias_cobertura": dias_cobertura,
    
    # Rankings
    "top_paises": top_paises,
    "top_asn": top_asn,
    
    # Timeline
    "timeline": timeline,
    
    # Mapas
    "mapa_puntos": mapa_puntos,
    "heatmap_data": heatmap_data,
    
    # Regiones y campañas
    "regiones_criticas": regiones_criticas,
    "campanas": campanas,
    
    # Distribuciones adicionales
    "distribucion_horaria": distribucion_horaria,
    "distribucion_diaria": distribucion_diaria,
    "distribucion_protocolos": distribucion_protocolos,
    "distribucion_labels": distribucion_labels,

    # Explorador de datos
    "explorador_muestra": explorador_muestra,
    "explorador_total": explorador_total,
}

# ── Guardar JSON ─────────────────────────────────────────────────────────────
with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
    json.dump(datos, f, ensure_ascii=False, indent=2)

t_total = time.time() - t0_total
file_size_mb = os.path.getsize(OUTPUT_PATH) / (1024 * 1024)

print(f"\n✅ Datos generados en {t_total:.2f}s")
print(f"   📄 {OUTPUT_PATH}")
print(f"   📏 Tamaño: {file_size_mb:.2f} MB")
print(f"   📊 Total ataques: {total_ataques:,}")
print(f"   🌍 Países: {paises_unicos}")
print(f"   🔢 ASNs: {asns_unicos}")
print(f"   🗺️  Puntos mapa: {len(mapa_puntos)}")
print(f"   📈 Timeline: {len(timeline)} puntos")
print(f"   🔥 Regiones: {len(regiones_criticas)}")
print(f"   🚨 Campañas: {len(campanas)}")
print("=" * 65)
