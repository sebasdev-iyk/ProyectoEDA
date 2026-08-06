#!/usr/bin/env python3
"""
kdtree_demo.py — Demostración del KD-Tree con datos reales (SHIELD IoT)
========================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
           Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Demo que:
  1. Carga dataset_geo.csv (solo filas con lat/lon válidas)
  2. Construye el KD-Tree con ~1.6M puntos
  3. Mide tiempos de construcción
  4. Ejecuta consultas:
     - k-NN: 10 vecinos más cercanos a Tokio (35.6762, 139.6503)
     - Rango: todos los puntos en 500 km alrededor de Tokio
  5. Muestra resultados con datos originales (Src IP, país, label, etc.)

Ejecución:
  python3 kdtree_demo.py

Requiere:
  - kdtree.py (KD-Tree implementation)
  - dataset_geo.csv (dataset enriquecido con coordenadas)
"""

import pandas as pd
import numpy as np
import sys
import os
import time

# Asegurar que podemos importar kdtree.py desde el mismo directorio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kdtree import KDTree, haversine


def formatear_tiempo(segundos):
    """Formatea tiempo en humano-legible."""
    if segundos < 1:
        return f"{segundos*1000:.1f} ms"
    elif segundos < 60:
        return f"{segundos:.2f} s"
    else:
        return f"{segundos/60:.1f} min"


def mostrar_separador(titulo):
    """Muestra un separador formateado."""
    print()
    print("=" * 72)
    print(f"  {titulo}")
    print("=" * 72)


def main():
    print(r"""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║          SHIELD IoT — FASE 3: KD-TREE DEMO                         ║
║                                                                    ║
║   Spatial Hybrid Indexing for Enhanced Lateral Detection           ║
║                                                                    ║
║   → Construcción de KD-Tree con datos reales de geolocalización    ║
║   → Consultas k-NN y rango geográfico con distancia Haversine      ║
║   → 1.6M+ puntos de ataques IoT geolocalizados                     ║
║                                                                    ║
╚══════════════════════════════════════════════════════════════════════╝
    """)

    # ==================================================================
    # PASO 1: Cargar dataset
    # ==================================================================
    mostrar_separador("PASO 1: Cargando dataset geolocalizado")
    print(f"  Archivo: dataset_geo.csv")

    t0 = time.time()
    df = pd.read_csv("dataset_geo.csv")
    tiempo_carga = time.time() - t0

    # Filtrar solo filas con coordenadas válidas
    mask = df["Latitud"].notna() & df["Longitud"].notna()
    df_valid = df[mask].copy().reset_index(drop=True)

    total = len(df)
    validos = len(df_valid)
    invalidos = total - validos

    print(f"  Registros totales:       {total:>10,}")
    print(f"  Con coordenadas válidas: {validos:>10,} ({validos/total*100:.1f}%)")
    print(f"  Sin coordenadas:         {invalidos:>10,} ({invalidos/total*100:.1f}%)")
    print(f"  Columnas:                {list(df_valid.columns)}")
    print(f"  Tiempo carga:            {formatear_tiempo(tiempo_carga)}")

    # ==================================================================
    # PASO 2: Estadísticas del dataset
    # ==================================================================
    mostrar_separador("PASO 2: Estadísticas del dataset")

    paises = df_valid["País"].value_counts()
    labels = df_valid["Label"].value_counts()
    coords_unicas = df_valid[["Latitud", "Longitud"]].drop_duplicates().shape[0]

    print(f"  Países representados:    {len(paises)}")
    print(f"  Coordenadas únicas:      {coords_unicas:,}")
    print(f"  Rango latitud:           [{df_valid['Latitud'].min():.4f}, {df_valid['Latitud'].max():.4f}]")
    print(f"  Rango longitud:          [{df_valid['Longitud'].min():.4f}, {df_valid['Longitud'].max():.4f}]")

    print(f"\n  Top 5 países:")
    for pais, count in paises.head(5).items():
        print(f"    {pais:<30s} {count:>8,} ({count/validos*100:5.1f}%)")

    print(f"\n  Distribución por tipo de ataque:")
    for label, count in labels.items():
        print(f"    {label:<15s} {count:>8,} ({count/validos*100:5.1f}%)")

    # ==================================================================
    # PASO 3: Construir KD-Tree
    # ==================================================================
    mostrar_separador("PASO 3: Construyendo KD-Tree")

    # Extraer arreglo de puntos (lat, lon)
    puntos = df_valid[["Latitud", "Longitud"]].values.astype(np.float64)

    print(f"  Puntos a indexar: {len(puntos):,}")
    print(f"  Memoria del arreglo: {puntos.nbytes / 1024**2:.1f} MB")
    print()

    # Construir el árbol
    tree = KDTree(puntos)

    altura = tree.altura()
    altura_ideal = int(np.log2(tree.n)) + 1

    print(f"\n  Estadísticas del árbol:")
    print(f"    Nodos:                {tree.size():>10,}")
    print(f"    Altura real:          {altura:>10}")
    print(f"    Altura ideal (log₂n): {altura_ideal:>10}")
    print(f"    Factor de balance:    {altura/altura_ideal:.2f}x")
    print(f"    Tiempo construcción:  {formatear_tiempo(tree.tiempo_construccion)}")

    # ==================================================================
    # PASO 4: Consulta k-NN (10 vecinos más cercanos a Tokio)
    # ==================================================================
    mostrar_separador("PASO 4: k-NN — 10 vecinos más cercanos a Tokio")

    # Coordenadas de Tokio
    QUERY_TOKIO = [35.6762, 139.6503]
    print(f"  Punto de consulta: Tokio ({QUERY_TOKIO[0]:.4f}, {QUERY_TOKIO[1]:.4f})")
    print()

    t0 = time.time()
    knn_resultados = tree.knn(QUERY_TOKIO, k=10)
    t_knn = time.time() - t0

    print(f"  {'#':>3s} {'Distancia':>10s} {'Src IP':<20s} {'País':<25s} {'Ciudad':<20s} {'Tipo Ataque':<12s}")
    print(f"  {'─'*3} {'─'*10} {'─'*20} {'─'*25} {'─'*20} {'─'*12}")

    for i, (dist, idx) in enumerate(knn_resultados, 1):
        row = df_valid.iloc[idx]
        ciudad = str(row["Ciudad"]) if pd.notna(row["Ciudad"]) else "?"
        print(f"  {i:3d} {dist:>8.2f} km  {row['Src IP']:<20s} {str(row['País']):<25s} {ciudad:<20s} {row['Label']:<12s}")

    print(f"\n  ⏱  Tiempo de consulta: {t_knn*1000:.1f} ms")

    # ==================================================================
    # PASO 5: Consulta por rango (500 km alrededor de Tokio)
    # ==================================================================
    mostrar_separador("PASO 5: Range Query — Puntos en 500 km alrededor de Tokio")

    RADIO_KM = 500
    print(f"  Centro: Tokio ({QUERY_TOKIO[0]:.4f}, {QUERY_TOKIO[1]:.4f})")
    print(f"  Radio:  {RADIO_KM} km")
    print()

    t0 = time.time()
    rango_resultados = tree.rango(QUERY_TOKIO, RADIO_KM)
    t_rango = time.time() - t0

    total_rango = len(rango_resultados)

    print(f"  Total puntos en el radio: {total_rango:,}")

    if total_rango > 0:
        # Agrupar por país para mostrar distribución
        paises_rango = {}
        ips_rango = {}
        labels_rango = {}

        for dist, idx in rango_resultados:
            row = df_valid.iloc[idx]
            pais = str(row["País"]) if pd.notna(row["País"]) else "Desconocido"
            ip = row["Src IP"]
            label = row["Label"]

            paises_rango[pais] = paises_rango.get(pais, 0) + 1
            ips_rango[ip] = ips_rango.get(ip, 0) + 1
            labels_rango[label] = labels_rango.get(label, 0) + 1

        print(f"\n  Distribución por país:")
        for pais, count in sorted(paises_rango.items(), key=lambda x: -x[1])[:8]:
            print(f"    {pais:<30s} {count:>6,} ({count/total_rango*100:5.1f}%)")

        print(f"\n  Distribución por tipo de ataque:")
        for label, count in sorted(labels_rango.items(), key=lambda x: -x[1]):
            print(f"    {label:<15s} {count:>6,} ({count/total_rango*100:5.1f}%)")

        print(f"\n  Primeros 10 resultados:")
        print(f"  {'#':>3s} {'Distancia':>10s} {'Src IP':<20s} {'País':<25s} {'Ciudad':<20s} {'Tipo':<12s}")
        print(f"  {'─'*3} {'─'*10} {'─'*20} {'─'*25} {'─'*20} {'─'*12}")
        for i, (dist, idx) in enumerate(rango_resultados[:10], 1):
            row = df_valid.iloc[idx]
            ciudad = str(row["Ciudad"]) if pd.notna(row["Ciudad"]) else "?"
            print(f"  {i:3d} {dist:>8.2f} km  {row['Src IP']:<20s} {str(row['País']):<25s} {ciudad:<20s} {row['Label']:<12s}")

    print(f"\n  ⏱  Tiempo de consulta: {t_rango*1000:.1f} ms")

    # ==================================================================
    # PASO 6: Verificación con Haversine directa
    # ==================================================================
    mostrar_separador("PASO 6: Verificación de precisión")

    if len(knn_resultados) > 0:
        print(f"  Verificando el vecino más cercano con Haversine directa:")
        dist_devuelta, idx_devuelto = knn_resultados[0]
        row = df_valid.iloc[idx_devuelto]
        lat, lon = row["Latitud"], row["Longitud"]

        # Calcular Haversine directa para confirmar
        dist_verif = haversine(QUERY_TOKIO[0], QUERY_TOKIO[1], lat, lon)
        print(f"    Coordenadas del punto: ({lat:.4f}, {lon:.4f})")
        print(f"    Distancia devuelta:    {dist_devuelta:.4f} km")
        print(f"    Haversine directa:     {dist_verif:.4f} km")
        print(f"    Diferencia:            {abs(dist_devuelta - dist_verif):.8f} km")
        print(f"    ✅ Coinciden" if abs(dist_devuelta - dist_verif) < 0.01 else "    ❌ No coinciden")

    # ==================================================================
    # RESUMEN FINAL
    # ==================================================================
    mostrar_separador("RESUMEN FINAL — FASE 3 COMPLETADA")

    print(f"""
  📊 ESTADÍSTICAS DEL KD-TREE
  ─────────────────────────────────────────────
  Puntos indexados:              {tree.size():>12,}
  Altura del árbol:              {altura:>12}
  Altura ideal (balanceado):     {altura_ideal:>12}
  Tiempo de construcción:        {formatear_tiempo(tree.tiempo_construccion):>12}

  ⚡ RENDIMIENTO DE CONSULTAS
  ─────────────────────────────────────────────
  k-NN (k=10) desde Tokio:       {t_knn*1000:>8.1f} ms
  Range query (500 km) Tokio:    {t_rango*1000:>8.1f} ms

  🎯 RESULTADOS
  ─────────────────────────────────────────────
  k-NN:                          {len(knn_resultados):>12} vecinos
  Range (500 km):                {total_rango:>12,} puntos

  ✅ FASE 3 COMPLETADA — KD-Tree listo para Fase 4 (Análisis Temporal)
    """)


if __name__ == "__main__":
    main()
