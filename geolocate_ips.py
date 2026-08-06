#!/usr/bin/env python3
"""
geolocate_ips.py — Geolocalización de direcciones IP (Fase 2 - SHIELD IoT)
============================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
           Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Descripción:
  Transforma las direcciones IP origen (Src IP) del dataset de tráfico de red
  en coordenadas geográficas (latitud, longitud), país, ciudad y ASN, utilizando
  las bases de datos locales MaxMind GeoLite2.

Estrategia:
  1. Carga el dataset limpio (~1.7M registros)
  2. Extrae solo las IPs origen ÚNICAS (~213K)
  3. Geolocaliza cada IP única con GeoLite2-City + GeoLite2-ASN (local, rápido)
  4. Crea un DataFrame de mapeo Src IP → coordenadas
  5. Mergea el mapeo de vuelta al dataset original
  6. Guarda dataset enriquecido y reporta estadísticas

Rendimiento:
  - Las bases de datos .mmdb locales resuelven cada IP en ~0.05ms
  - Procesamiento estimado: 15-30 segundos para las 213K IPs únicas
  - Merge con pandas: ~5 segundos

Dependencias:
  pip install pandas numpy geoip2

Bases de datos:
  - GeoLite2-City.mmdb (país, ciudad, latitud, longitud)
  - GeoLite2-ASN.mmdb   (ASN, ISP)

Autor: Sistema SHIELD IoT
Fecha: Mayo 2026
============================================================================
"""

import pandas as pd
import numpy as np
import geoip2.database
import maxminddb
from geoip2.errors import AddressNotFoundError
import time
import os
import sys

# ============================================================================
# CONFIGURACIÓN
# ============================================================================

# Archivos de entrada/salida
INPUT_FILE = "dataset_limpio.csv"
OUTPUT_FILE = "dataset_geo.csv"

# Bases de datos GeoLite2
CITY_DB = "GeoLite2-City.mmdb"
ASN_DB = "GeoLite2-ASN.mmdb"

# Directorio base (donde está este script)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# Columnas del dataset final (las 11 solicitadas + ISP como extra)
FINAL_COLUMNS = [
    "Src IP", "Dst IP", "Timestamp", "Protocol", "Flow Duration",
    "Label", "Latitud", "Longitud", "País", "Ciudad", "ASN", "ISP"
]


# ============================================================================
# FUNCIONES PRINCIPALES
# ============================================================================

def verificar_bases_datos():
    """
    Verifica que los archivos .mmdb existan y sean legibles.
    Devuelve True si todo está bien.
    """
    databases = [CITY_DB, ASN_DB]
    for db in databases:
        ruta = os.path.join(BASE_DIR, db)
        if not os.path.exists(ruta):
            print(f"❌ ERROR: No se encuentra {db} en {ruta}")
            print(f"   Descárgalo con:")
            print(f"   curl -LO https://github.com/P3TERX/GeoLite.mmdb/raw/download/{db}")
            return False
        if os.path.getsize(ruta) < 1000:
            print(f"⚠️  ADVERTENCIA: {db} parece muy pequeño ({os.path.getsize(ruta)} bytes)")
    return True


def cargar_dataset(ruta):
    """
    Carga el dataset limpio desde CSV.
    Usa chunking implícito (pandas optimiza internamente).
    
    Returns:
        pd.DataFrame con los datos cargados
    """
    print(f"\n{'='*60}")
    print(f"  Cargando dataset: {ruta}")
    print(f"{'='*60}")
    
    if not os.path.exists(ruta):
        print(f"❌ ERROR: No se encuentra {ruta}")
        sys.exit(1)
    
    df = pd.read_csv(ruta)
    
    print(f"  ✓ Registros cargados: {len(df):,}")
    print(f"  ✓ Columnas: {list(df.columns)}")
    print(f"  ✓ Tamaño en memoria: {df.memory_usage(deep=True).sum() / 1024**2:.1f} MB")
    
    return df


def extraer_ips_unicas(df):
    """
    Extrae las direcciones IP origen únicas del dataset.
    
    Returns:
        np.array con IPs únicas
    """
    print(f"\n{'='*60}")
    print(f"  Extrayendo IPs únicas (Src IP)")
    print(f"{'='*60}")
    
    unique_ips = df["Src IP"].unique()
    
    print(f"  ✓ IPs únicas encontradas: {len(unique_ips):,}")
    
    return unique_ips


def geolocalizar_ips(unique_ips):
    """
    Geolocaliza todas las IPs únicas usando las bases de datos GeoLite2.
    
    Para cada IP, obtiene:
      - Latitud, Longitud (del City DB)
      - País, Ciudad (del City DB)
      - ASN, ISP (del ASN DB)
    
    Args:
        unique_ips: array de IPs a geolocalizar
    
    Returns:
        dict: {ip: {Latitud, Longitud, País, Ciudad, ASN, ISP}}
    """
    print(f"\n{'='*60}")
    print(f"  Geolocalizando {len(unique_ips):,} IPs...")
    print(f"{'='*60}")
    
    # Abrir readers (modo MEMORY_MAP para máxima velocidad)
    city_reader = geoip2.database.Reader(
        os.path.join(BASE_DIR, CITY_DB),
        mode=maxminddb.MODE_MEMORY
    )
    asn_reader = geoip2.database.Reader(
        os.path.join(BASE_DIR, ASN_DB),
        mode=maxminddb.MODE_MEMORY
    )
    
    resultados = {}
    errores = 0
    total = len(unique_ips)
    inicio = time.time()
    
    for idx, ip in enumerate(unique_ips):
        # --- Mostrar progreso cada 25,000 IPs ---
        if idx > 0 and idx % 25000 == 0:
            elapsed = time.time() - inicio
            ips_sec = idx / elapsed if elapsed > 0 else 0
            pct = (idx / total) * 100
            print(f"    Progreso: {idx:>7,}/{total:,} ({pct:5.1f}%) "
                  f"| {ips_sec:,.0f} IPs/s | Errores: {errores}")
        
        try:
            # Consultar ambas bases de datos
            city = city_reader.city(ip)
            asn_info = asn_reader.asn(ip)
            
            # Extraer campos (manejar None correctamente)
            latitud = city.location.latitude
            longitud = city.location.longitude
            pais = city.country.name
            ciudad = city.city.name if city.city.name else None
            
            # El ASN y ISP pueden ser None para IPs no ruteables
            asn_num = asn_info.autonomous_system_number
            isp = asn_info.autonomous_system_organization
            
            resultados[ip] = {
                "Latitud": latitud if latitud is not None else None,
                "Longitud": longitud if longitud is not None else None,
                "País": pais,
                "Ciudad": ciudad,
                "ASN": asn_num,
                "ISP": isp
            }
            
        except AddressNotFoundError:
            # IP no encontrada en la base de datos (p.ej., IP privada, reservada)
            errores += 1
            resultados[ip] = {
                "Latitud": None, "Longitud": None,
                "País": None, "Ciudad": None,
                "ASN": None, "ISP": None
            }
        except Exception as e:
            # Cualquier otro error (IP malformada, etc.)
            errores += 1
            resultados[ip] = {
                "Latitud": None, "Longitud": None,
                "País": None, "Ciudad": None,
                "ASN": None, "ISP": None
            }
    
    # Cerrar readers
    city_reader.close()
    asn_reader.close()
    
    tiempo_total = time.time() - inicio
    exitosas = total - errores
    
    print(f"\n  ✓ Geolocalización completada en {tiempo_total:.1f}s")
    print(f"  ✓ Exitosas: {exitosas:,} ({exitosas/total*100:.1f}%)")
    print(f"  ⚠  No encontradas: {errores:,} ({errores/total*100:.1f}%)")
    print(f"  ⚡ Velocidad promedio: {total/tiempo_total:,.0f} IPs/s")
    
    return resultados


def crear_mapping_y_merge(df_original, resultados):
    """
    Crea un DataFrame de mapeo IP→coordenadas y lo mergea con el dataset original.
    
    Args:
        df_original: DataFrame original con columna 'Src IP'
        resultados: dict con resultados de geolocalización
    
    Returns:
        pd.DataFrame enriquecido con coordenadas
    """
    print(f"\n{'='*60}")
    print(f"  Creando mapeo y fusionando datos")
    print(f"{'='*60}")
    
    # Crear DataFrame de mapeo desde el dict de resultados
    df_mapping = pd.DataFrame.from_dict(resultados, orient="index")
    df_mapping.index.name = "Src IP"
    df_mapping = df_mapping.reset_index()
    
    print(f"  ✓ Mapping creado: {len(df_mapping):,} IPs con coordenadas")
    print(f"  ✓ Columnas del mapping: {list(df_mapping.columns)}")
    
    # Verificar cuántas IPs del mapping tienen coordenadas válidas
    with_coords = df_mapping["Latitud"].notna().sum()
    print(f"  ✓ IPs con coordenadas: {with_coords:,} de {len(df_mapping):,}")
    
    # Merge con el dataset original (left join para conservar todos los registros)
    print(f"\n  Fusionando con dataset original ({len(df_original):,} registros)...")
    df_enriquecido = df_original.merge(df_mapping, on="Src IP", how="left")
    
    # Reordenar columnas según el formato esperado
    df_enriquecido = df_enriquecido[FINAL_COLUMNS]
    
    # Verificar merge
    nulos = df_enriquecido["Latitud"].isna().sum()
    print(f"  ✓ Registros enriquecidos: {len(df_enriquecido):,}")
    print(f"  ✓ Registros sin coordenadas: {nulos:,} ({(nulos/len(df_enriquecido))*100:.2f}%)")
    
    return df_enriquecido


def guardar_dataset(df, ruta):
    """
    Guarda el dataset enriquecido a CSV.
    
    Args:
        df: DataFrame enriquecido
        ruta: ruta de salida
    """
    print(f"\n{'='*60}")
    print(f"  Guardando dataset enriquecido")
    print(f"{'='*60}")
    
    df.to_csv(ruta, index=False, encoding="utf-8")
    
    tamano_mb = os.path.getsize(ruta) / (1024 * 1024)
    print(f"  ✓ Guardado: {ruta}")
    print(f"  ✓ Tamaño: {tamano_mb:.1f} MB")
    print(f"  ✓ Filas: {len(df):,}")
    print(f"  ✓ Columnas: {list(df.columns)}")


def generar_reporte(df, resultados, start_time):
    """
    Genera un reporte detallado con estadísticas de geolocalización.
    
    Args:
        df: DataFrame enriquecido
        resultados: dict con resultados de geolocalización
        start_time: tiempo de inicio del script
    """
    print(f"\n{'='*60}")
    print(f"  REPORTE DE GEOLOCALIZACIÓN — SHIELD IoT Fase 2")
    print(f"{'='*60}")
    
    tiempo_total = time.time() - start_time
    
    # --- Estadísticas generales ---
    total_ips = len(resultados)
    exitosas = sum(1 for v in resultados.values() if v["Latitud"] is not None)
    fallidas = total_ips - exitosas
    
    print(f"\n  📊 ESTADÍSTICAS GENERALES")
    print(f"  ─────────────────────────────")
    print(f"  Total IPs únicas procesadas:    {total_ips:>10,}")
    print(f"  IPs geolocalizadas exitosamente:{exitosas:>10,} ({exitosas/total_ips*100:5.1f}%)")
    print(f"  IPs NO geolocalizadas:          {fallidas:>10,} ({fallidas/total_ips*100:5.1f}%)")
    print(f"  Tiempo total de procesamiento:  {tiempo_total:.1f} segundos")
    
    # --- Top 10 países por cantidad de ataques ---
    print(f"\n  🌍 TOP 10 PAÍSES POR ATAQUES")
    print(f"  ─────────────────────────────")
    top_paises = df["País"].value_counts().head(10)
    for i, (pais, count) in enumerate(top_paises.items(), 1):
        pct = count / len(df) * 100
        pais_str = pais if pais else "(Desconocido)"
        print(f"  {i:2d}. {pais_str:<25s} {count:>10,} ({pct:5.2f}%)")
    
    # --- Top 5 ASNs ---
    print(f"\n  🏢 TOP 5 ASNs (Proveedores)")
    print(f"  ─────────────────────────────")
    top_asns = df["ASN"].value_counts().dropna().head(5)
    for i, (asn_val, count) in enumerate(top_asns.items(), 1):
        # Limpiar ASN (puede venir como float por NaN)
        asn_int = int(asn_val) if pd.notna(asn_val) else 0
        # Obtener nombre del ISP para este ASN
        mask = df["ASN"] == asn_val
        isp = df.loc[mask, "ISP"].dropna().iloc[0] if df.loc[mask, "ISP"].notna().any() else "Desconocido"
        print(f"  {i:2d}. AS{asn_int:<12d} {count:>10,} — {isp}")
    
    # --- Top 5 ISP ---
    print(f"\n  🏢 TOP 5 ISP")
    print(f"  ─────────────────────────────")
    top_isps = df["ISP"].value_counts().dropna().head(5)
    for i, (isp, count) in enumerate(top_isps.items(), 1):
        print(f"  {i:2d}. {str(isp):<40s} {count:>10,}")
    
    # --- Muestra de datos ---
    print(f"\n  📋 MUESTRA (primeras 3 filas)")
    print(f"  ─────────────────────────────")
    muestra = df.head(3)
    for _, row in muestra.iterrows():
        lat = f"{row['Latitud']:.4f}" if pd.notna(row["Latitud"]) else "N/A"
        lon = f"{row['Longitud']:.4f}" if pd.notna(row["Longitud"]) else "N/A"
        pais = str(row["País"]) if pd.notna(row["País"]) else "?"
        ciudad = str(row["Ciudad"]) if pd.notna(row["Ciudad"]) else "?"
        asn = f"AS{int(row['ASN'])}" if pd.notna(row["ASN"]) else "?"
        print(f"  {row['Src IP']:20s} → ({lat:>9s}, {lon:>10s}) | {pais:20s} | {ciudad:20s} | {asn}")
    
    # --- Archivos generados ---
    print(f"\n  📁 ARCHIVOS GENERADOS")
    print(f"  ─────────────────────────────")
    geo_size = os.path.getsize(OUTPUT_FILE) / (1024 * 1024)
    city_size = os.path.getsize(CITY_DB) / (1024 * 1024)
    asn_size = os.path.getsize(ASN_DB) / (1024 * 1024)
    print(f"  dataset_geo.csv:         {geo_size:>8.1f} MB")
    print(f"  GeoLite2-City.mmdb:      {city_size:>8.1f} MB")
    print(f"  GeoLite2-ASN.mmdb:       {asn_size:>8.1f} MB")
    
    print(f"\n{'='*60}")
    print(f"  ✅ FASE 2 COMPLETADA — Dataset listo para KD-Tree (Fase 3)")
    print(f"{'='*60}")


# ============================================================================
# MAIN
# ============================================================================

def main():
    """
    Flujo principal:
      1. Verificar bases de datos
      2. Cargar dataset
      3. Extraer IPs únicas
      4. Geolocalizar
      5. Fusionar
      6. Guardar
      7. Reportar
    """
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║       SHIELD IoT — FASE 2: GEOLOCALIZACIÓN DE IPs          ║
║   Spatial Hybrid Indexing for Enhanced Lateral Detection   ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    start_time = time.time()
    
    # Paso 1: Verificar que las bases de datos existan
    print("PASO 1: Verificando bases de datos GeoLite2...")
    if not verificar_bases_datos():
        sys.exit(1)
    
    # Paso 2: Cargar dataset
    df = cargar_dataset(INPUT_FILE)
    
    # Paso 3: Extraer IPs únicas
    unique_ips = extraer_ips_unicas(df)
    
    # Paso 4: Geolocalizar IPs
    resultados = geolocalizar_ips(unique_ips)
    
    # Paso 5: Crear mapping y merge
    df_enriquecido = crear_mapping_y_merge(df, resultados)
    
    # Libérer memoria del DataFrame original
    del df
    
    # Paso 6: Guardar dataset enriquecido
    guardar_dataset(df_enriquecido, OUTPUT_FILE)
    
    # Paso 7: Generar reporte
    generar_reporte(df_enriquecido, resultados, start_time)


if __name__ == "__main__":
    main()
