#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
demo_clustering.py — Demostración de Clustering y Detección de Patrones (Fase 6)
===================================================================================
Proyecto: SHIELD IoT — Spatial Hybrid Indexing for Enhanced Lateral Detection

Fase 6: Detección de patrones y clustering geográfico para consolidar ataques
individuales en eventos o campañas macro-estructuradas.

Flujo:
  1. Carga dataset_geo.csv (~1.7M registros)
  2. Grid clustering (resolución 1°) → clusters geográficos
  3. DBSCAN-like clustering por densidad
  4. Regiones críticas (hotspots con KD-Tree)
  5. Análisis de infraestructura ASN/ISP
  6. Visualizaciones Plotly
  7. Reporte final consolidado

Requiere:
  - clustering.py (Fase 6)
  - kdtree.py (Fase 3)
  - visualizaciones.py (Fase 6)
  - dataset_geo.csv
  - plotly (pip install plotly)
"""

import pandas as pd
import numpy as np
import sys
import os
import time
import warnings
warnings.filterwarnings('ignore')

# Asegurar que podemos importar desde el mismo directorio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kdtree import KDTree, haversine
from clustering import ClusterGeografico, RegionesCriticas, AnalisisInfraestructura
from visualizaciones import (
    mapa_clusters,
    barras_top_asn,
    heatmap_mundial,
    timeline_ataques,
    mapa_regiones_criticas,
    barras_paises,
    guardar_figura,
)


# ============================================================================
# Helpers
# ============================================================================

def formatear_tiempo(segundos):
    """Formatea tiempo en formato humano-legible."""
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


def print_tabla(rows, headers):
    """Imprime una tabla formateada."""
    # Calcular anchos de columna
    col_widths = []
    for i, h in enumerate(headers):
        max_w = len(str(h))
        for r in rows:
            val = str(r[i]) if i < len(r) else ''
            max_w = max(max_w, len(val))
        col_widths.append(min(max_w + 2, 40))

    # Header
    header_line = '  '.join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
    print(f"  {header_line}")
    print(f"  {'-' * len(header_line)}")

    # Rows
    for r in rows:
        line = '  '.join(
            str(r[i]).ljust(col_widths[i]) if i < len(r) else ' ' * col_widths[i]
            for i in range(len(headers))
        )
        print(f"  {line}")


# ============================================================================
# Main
# ============================================================================

def main():
    tiempo_total = time.time()
    tiempos = {}

    print(r"""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║       SHIELD IoT — FASE 6: CLUSTERING Y PATRONES                  ║
║                                                                    ║
║   Spatial Hybrid Indexing for Enhanced Lateral Detection           ║
║                                                                    ║
║   → Grid clustering geográfico (1° × 1°)                          ║
║   → DBSCAN-like por densidad con Haversine                         ║
║   → Regiones críticas y hotspots                                   ║
║   → Análisis de infraestructura ASN/ISP                            ║
║   → Visualizaciones Plotly                                         ║
║                                                                    ║
╚══════════════════════════════════════════════════════════════════════╝
    """)

    # ==================================================================
    # PASO 1: Cargar dataset
    # ==================================================================
    mostrar_separador("PASO 1: Cargando dataset geolocalizado")

    archivo = "dataset_geo.csv"
    print(f"  Archivo: {archivo}")
    print(f"  Cargando ~1.7M registros...")

    t0 = time.time()
    df = pd.read_csv(archivo)
    tiempos['carga'] = time.time() - t0

    # Filtrar coordenadas válidas
    mask_coords = df['Latitud'].notna() & df['Longitud'].notna()
    df_valid = df[mask_coords].copy().reset_index(drop=True)

    n_total = len(df)
    n_validos = len(df_valid)
    n_invalidos = n_total - n_validos

    print(f"\n  Registros totales:       {n_total:>10,}")
    print(f"  Con coordenadas válidas: {n_validos:>10,} ({n_validos/n_total*100:.1f}%)")
    print(f"  Sin coordenadas:         {n_invalidos:>10,} ({n_invalidos/n_total*100:.1f}%)")
    print(f"  Columnas:                {list(df_valid.columns)}")
    print(f"  ⏱  Carga:                {formatear_tiempo(tiempos['carga'])}")

    # ==================================================================
    # PASO 2: Construir KD-Tree
    # ==================================================================
    mostrar_separador("PASO 2: Construyendo KD-Tree para consultas espaciales")

    puntos = df_valid[['Latitud', 'Longitud']].values.astype(np.float64)
    print(f"  Puntos a indexar: {len(puntos):,}")

    t0 = time.time()
    tree = KDTree(puntos)
    tiempos['kdtree'] = time.time() - t0

    print(f"\n  Estadísticas del KD-Tree:")
    print(f"    Nodos:           {tree.size():>12,}")
    print(f"    Altura:          {tree.altura():>12}")
    print(f"    ⏱  Construcción: {formatear_tiempo(tree.tiempo_construccion)}")

    # ==================================================================
    # PASO 3: Estadísticas preliminares
    # ==================================================================
    mostrar_separador("PASO 3: Estadísticas preliminares")

    paises = df_valid['País'].value_counts()
    labels = df_valid['Label'].value_counts()
    ips_unicas = df_valid['Src IP'].nunique()
    asns_unicos = df_valid['ASN'].nunique()
    ts = pd.to_datetime(df_valid['Timestamp'])

    print(f"  Países representados:        {len(paises):>8}")
    print(f"  IPs origen únicas:           {ips_unicas:>8,}")
    print(f"  ASNs distintos:              {asns_unicos:>8}")
    print(f"  Tipos de ataque (labels):    {len(labels)}")
    print(f"  Rango temporal:              {ts.min()}  →  {ts.max()}")
    print(f"  Cobertura:                   {(ts.max()-ts.min()).days} días")
    print()

    print(f"  Top 10 países por ataques:")
    paises_top10 = paises.head(10)
    print_tabla(
        [(i+1, p, f"{c:,}", f"{c/n_validos*100:.1f}%")
         for i, (p, c) in enumerate(paises_top10.items())],
        ['#', 'País', 'Ataques', '%']
    )

    print(f"\n  Distribución por tipo de ataque:")
    print_tabla(
        [(lbl, f"{c:,}", f"{c/n_validos*100:.1f}%")
         for lbl, c in labels.items()],
        ['Label', 'Ataques', '%']
    )

    # ==================================================================
    # PASO 4: Grid Clustering (1°)
    # ==================================================================
    mostrar_separador("PASO 4: Grid Clustering (resolución 1°)")

    t0 = time.time()
    grid_1grado = ClusterGeografico.grid_clustering(df_valid, resolucion_grados=1.0)
    tiempos['grid_1g'] = time.time() - t0

    n_celdas = len(grid_1grado)
    total_en_celdas = grid_1grado['total_ataques'].sum()
    n_celdas_con_mil = (grid_1grado['total_ataques'] >= 1000).sum()

    print(f"\n  RESUMEN GRID CLUSTERING (1° × 1°):")
    print(f"  Celdas con actividad:        {n_celdas:>8,}")
    print(f"  Celdas con ≥1000 ataques:    {n_celdas_con_mil:>8,}")
    print(f"  Total ataques en celdas:     {total_en_celdas:>8,}")
    print(f"  Cobertura del dataset:       {total_en_celdas/n_validos*100:.1f}%")

    print(f"\n  TOP 10 CLUSTERS (celdas más activas):")
    print_tabla(
        [(i+1,
          f"({r['celda_centro_lat']:.1f}, {r['celda_centro_lon']:.1f})",
          f"{r['total_ataques']:,}",
          r['ips_unicas'],
          r['paises_unicos'])
         for i, (_, r) in enumerate(grid_1grado.head(10).iterrows())],
        ['#', 'Centro (lat, lon)', 'Ataques', 'IPs', 'Países']
    )

    # ==================================================================
    # PASO 5: DBSCAN-like clustering
    # ==================================================================
    mostrar_separador("PASO 5: DBSCAN-like por densidad")

    # Usar los centros de celdas (menos puntos) para DBSCAN
    # Cada centroide representa una celda de 1° del grid clustering
    # Con min_puntos=3 buscamos al menos 3 centroides cerca (≈3 celdas de 1°)
    centros_celdas = grid_1grado[['celda_centro_lat', 'celda_centro_lon']].values
    pesos = grid_1grado['total_ataques'].values

    print(f"  Puntos de entrada: {n_validos:,} registros")
    print(f"  Puntos para DBSCAN: {len(centros_celdas):,} centros de celda (grid 1°)")
    print(f"  Parámetros: eps_km=200, min_puntos=3 (centroides)")
    print()

    t0 = time.time()
    clusters_dbscan = ClusterGeografico.dbscan_simple(
        centros_celdas, eps_km=200, min_puntos=3
    )
    tiempos['dbscan'] = time.time() - t0

    n_clusters = len(clusters_dbscan)
    total_en_clusters = sum(c['size'] for c in clusters_dbscan)

    print(f"\n  RESULTADOS DBSCAN:")
    print(f"  Clusters encontrados:        {n_clusters}")
    print(f"  Puntos totales en clusters:  {total_en_clusters:,}")
    print(f"  Puntos de ruido (est.):      {n_validos - total_en_clusters:,}")

    if n_clusters > 0:
        print(f"\n  TOP 5 CLUSTERS POR DENSIDAD:")
        print_tabla(
            [(i+1,
              c['cluster_id'],
              f"({c['centro'][0]:.1f}, {c['centro'][1]:.1f})",
              f"{c['size']:,}",
              c['celdas_core'])
             for i, c in enumerate(clusters_dbscan[:5])],
            ['#', 'ID', 'Centro', 'Puntos', 'Celdas Core']
        )

    # ==================================================================
    # PASO 6: Regiones Críticas con KD-Tree
    # ==================================================================
    mostrar_separador("PASO 6: Identificando regiones críticas")

    print(f"  Método: barrido sistemático de grilla (2° × 2°)")
    print(f"  Radio de consulta: 200 km")
    print(f"  Umbral: 1000 ataques por región")
    print()

    t0 = time.time()
    regiones = RegionesCriticas.identificar_hotspots(
        df_valid, tree, umbral_ataques=1000
    )
    tiempos['regiones'] = time.time() - t0

    n_regiones = len(regiones)

    print(f"\n  REGIONES CRÍTICAS ENCONTRADAS: {n_regiones}")

    if n_regiones > 0:
        # Conteo por criticidad
        for crit in ['CRÍTICA', 'ALTA', 'MEDIA', 'BAJA']:
            n = (regiones['criticidad'] == crit).sum()
            if n > 0:
                print(f"    {crit}: {n}")

        print(f"\n  TOP 15 REGIONES CRÍTICAS:")
        print_tabla(
            [(i+1,
              f"({r['lat']:.1f}, {r['lon']:.1f})",
              f"{r['total_ataques']:,}",
              r['ips'],
              r['paises'],
              r['criticidad'])
             for i, (_, r) in enumerate(regiones.head(15).iterrows())],
            ['#', 'Centro', 'Ataques', 'IPs', 'Países', 'Criticidad']
        )

    # Regiones críticas por país/ciudad
    print(f"\n  TOP 15 REGIONES POR PAÍS/CIUDAD:")
    t0 = time.time()
    top_regiones = RegionesCriticas.top_regiones_criticas(df_valid, top_n=15)
    tiempos['top_regiones'] = time.time() - t0

    print_tabla(
        [(i+1,
          r['País'],
          r['Ciudad'],
          f"{r['total']:,}",
          f"{r['ips_unicas']:,}",
          f"AS{r.get('asn_dominante', 'N/A')}")
         for i, (_, r) in enumerate(top_regiones.iterrows())],
        ['#', 'País', 'Ciudad', 'Ataques', 'IPs', 'ASN Dom.']
    )

    # ==================================================================
    # PASO 7: Análisis de infraestructura ASN/ISP
    # ==================================================================
    mostrar_separador("PASO 7: Análisis de infraestructura (ASN/ISP)")

    # --- 7a: Top ASN ---
    print(f"\n  ─── 7a. Top 20 ASN por actividad ───")
    t0 = time.time()
    top_asn = AnalisisInfraestructura.analizar_asn(df_valid)
    tiempos['asn'] = time.time() - t0

    print(f"\n  TOP 20 ASN:")
    print_tabla(
        [(i+1,
          f"AS{r['ASN']}",
          r.get('nombre_isp', 'Desconocido')[:30] if pd.notna(r.get('nombre_isp', None)) else 'Desconocido',
          f"{r['total_ataques']:,}",
          f"{r['porcentaje']:.1f}%",
          r['ips_unicas'])
         for i, (_, r) in enumerate(top_asn.iterrows())],
        ['#', 'ASN', 'ISP', 'Ataques', '%', 'IPs']
    )

    # ASNs que concentran >5%
    asn_5pct = top_asn[top_asn.get('concentra_5pct', False)]
    if len(asn_5pct) > 0:
        print(f"\n  ASNs que concentran >5% del tráfico total:")
        for _, r in asn_5pct.iterrows():
            print(f"    AS{r['ASN']} — {r['porcentaje']:.1f}% "
                  f"({r['total_ataques']:,} ataques) — {r.get('nombre_isp', 'N/A')}")

    # --- 7b: Correlación ASN-País ---
    print(f"\n  ─── 7b. Correlación ASN × País ───")
    t0 = time.time()
    correlacion = AnalisisInfraestructura.correlacion_asn_pais(df_valid)
    tiempos['correlacion'] = time.time() - t0

    # Top 10 ASN con mayor diversidad geográfica
    print(f"\n  Top 10 ASN con mayor diversidad geográfica (posibles VPN/proxies):")
    print_tabla(
        [(i+1,
          f"AS{r['ASN']}",
          r.get('isp', 'Desconocido')[:25],
          r['paises_distintos'],
          f"{r['total_ataques']:,}",
          f"{r['factor_diversidad']:,.0f}")
         for i, (_, r) in enumerate(correlacion.head(10).iterrows())],
        ['#', 'ASN', 'ISP', 'Países', 'Ataques', 'Factor Div.']
    )

    # --- 7c: Proveedores sospechosos ---
    print(f"\n  ─── 7c. Proveedores sospechosos (factor de amenaza) ───")
    t0 = time.time()
    sospechosos = AnalisisInfraestructura.proveedores_sospechosos(df_valid)
    tiempos['sospechosos'] = time.time() - t0

    print(f"\n  TOP 10 PROVEEDORES SOSPECHOSOS:")
    print_tabla(
        [(i+1,
          r['ISP'][:35],
          f"{r['total_ataques']:,}",
          r['ips_unicas'],
          r['paises'],
          f"{r['factor_amenaza']:,.0f}")
         for i, (_, r) in enumerate(sospechosos.head(10).iterrows())],
        ['#', 'ISP', 'Ataques', 'IPs', 'Países', 'Factor Amen.']
    )

    # ==================================================================
    # PASO 8: Visualizaciones Plotly
    # ==================================================================
    mostrar_separador("PASO 8: Generando visualizaciones")

    try:
        # 8a: Mapa de clusters
        print("  8a. Mapa de clusters...")
        fig_clusters = mapa_clusters(
            grid_1grado,
            titulo="SHIELD IoT — Clusters Geográficos (Grid 1° × 1°)"
        )
        if fig_clusters:
            guardar_figura(fig_clusters, "clusters_mapa")
        tiempos['vis_clusters'] = time.time()

        # 8b: Barras top ASN
        print("  8b. Barras top ASN...")
        fig_asn = barras_top_asn(top_asn)
        if fig_asn:
            guardar_figura(fig_asn, "top_asn")
        tiempos['vis_asn'] = time.time()

        # 8c: Heatmap mundial
        print("  8c. Heatmap mundial de densidad...")
        fig_heatmap = heatmap_mundial(df_valid)
        if fig_heatmap:
            guardar_figura(fig_heatmap, "heatmap_mundial")
        tiempos['vis_heatmap'] = time.time()

        # 8d: Timeline
        print("  8d. Timeline de ataques por hora...")
        fig_timeline = timeline_ataques(df_valid)
        if fig_timeline:
            guardar_figura(fig_timeline, "timeline_ataques")
        tiempos['vis_timeline'] = time.time()

        # 8e: Mapa de regiones críticas
        if n_regiones > 0:
            print("  8e. Mapa de regiones críticas...")
            fig_regiones = mapa_regiones_criticas(regiones)
            if fig_regiones:
                guardar_figura(fig_regiones, "regiones_criticas")
        else:
            print("  8e. Mapa de regiones críticas: sin datos")

        # 8f: Barras por país
        print("  8f. Barras top países...")
        fig_paises = barras_paises(
            df_valid.groupby('País', observed=False)
            .agg(total=('Label', 'count'),
                 ips_unicas=('Src IP', 'nunique'),
                 asns_unicos=('ASN', 'nunique'))
            .reset_index()
            .sort_values('total', ascending=False)
        )
        if fig_paises:
            guardar_figura(fig_paises, "top_paises")

        tiempos['vis_total'] = time.time()
        print(f"\n  ✅ Visualizaciones generadas exitosamente")
        print(f"     Archivos HTML en el directorio actual")

    except Exception as e:
        print(f"  ⚠️  Error generando visualizaciones: {e}")

    # ==================================================================
    # REPORTE FINAL
    # ==================================================================
    mostrar_separador("REPORTE FINAL — FASE 6 COMPLETADA")

    tiempo_total_proc = time.time() - tiempo_total

    # Recolectar métricas
    n_celdas = len(grid_1grado)
    n_celdas_top = len(grid_1grado[grid_1grado['total_ataques'] >= 1000])
    n_clusters = len(clusters_dbscan)
    n_regiones = len(regiones)

    # Top 10 ASN (nombres)
    top10_asn_list = []
    for _, r in top_asn.head(10).iterrows():
        isp = r.get('nombre_isp', 'N/A')
        if pd.isna(isp):
            isp = 'N/A'
        top10_asn_list.append(f"AS{r['ASN']} ({isp})")

    # Top 5 sospechosos
    top5_sospechosos_list = []
    for _, r in sospechosos.head(5).iterrows():
        top5_sospechosos_list.append(
            f"{r['ISP'][:30]} (factor: {r['factor_amenaza']:,.0f})"
        )

    print(f"""
  ╔══════════════════════════════════════════════════════════════════╗
  ║         REPORTE FINAL — SHIELD IoT FASE 6                      ║
  ║         Detección de Patrones y Clustering                     ║
  ╚══════════════════════════════════════════════════════════════════╝

  📊 CLUSTERS GEOGRÁFICOS (Grid 1° × 1°)
      Total celdas con actividad: {n_celdas:>8,}
      Celdas con ≥1000 ataques:   {n_celdas_top:>8,}
      Total ataques en celdas:    {total_en_celdas:>8,}
      Cobertura del dataset:      {total_en_celdas/n_validos*100:>7.1f}%

  🔴 CLUSTERS POR DENSIDAD (DBSCAN-like)
      Clusters encontrados:       {n_clusters:>8,}
      Puntos en clusters:         {total_en_clusters:>8,}

  🔥 REGIONES CRÍTICAS
      Total regiones críticas:    {n_regiones:>8,}
    """)

    if n_regiones > 0:
        print(f"      Por criticidad:")
        for crit in ['CRÍTICA', 'ALTA', 'MEDIA', 'BAJA']:
            n = (regiones['criticidad'] == crit).sum()
            if n > 0:
                print(f"        {crit:<10s} {n}")

    print(f"""
  🏢 TOP 10 ASN MÁS ACTIVOS""")
    for i, asn_str in enumerate(top10_asn_list, 1):
        print(f"      {i:>2d}. {asn_str}")

    print(f"""
  ⚠️  TOP 5 PROVEEDORES SOSPECHOSOS""")
    for i, prov_str in enumerate(top5_sospechosos_list, 1):
        print(f"      {i:>2d}. {prov_str}")

    # Distribución de ataques por país (top 10 desde clustering)
    paises_agrupados = ClusterGeografico.agrupar_por_pais(df_valid)
    print(f"""
  🌍 DISTRIBUCIÓN POR PAÍS (con clustering)""")
    print_tabla(
        [(i+1,
          r['País'],
          f"{r['total']:,}",
          r['ips_unicas'],
          r['asns_unicos'])
         for i, (_, r) in enumerate(paises_agrupados.head(10).iterrows())],
        ['#', 'País', 'Ataques', 'IPs', 'ASNs']
    )

    # Ejemplos de clusters encontrados
    print(f"""
  📌 EJEMPLOS DE CLUSTERS ENCONTRADOS""")
    for i, (_, r) in enumerate(grid_1grado.head(5).iterrows()):
        lat, lon = r['celda_centro_lat'], r['celda_centro_lon']
        paises_str = str(r.get('labels', {}))[:60]
        print(f"      {i+1}. Centro: ({lat:.1f}, {lon:.1f}) | "
              f"{r['total_ataques']:,} ataques | "
              f"{r['paises_unicos']} países | "
              f"IPs: {r['ips_unicas']}")

    print(f"""
  ⏱  TIEMPOS DE PROCESAMIENTO""")
    for nombre, key in [
        ('Carga de datos', 'carga'),
        ('Construcción KD-Tree', 'kdtree'),
        ('Grid clustering (1°)', 'grid_1g'),
        ('DBSCAN-like', 'dbscan'),
        ('Regiones críticas', 'regiones'),
        ('Análisis ASN', 'asn'),
        ('Correlación ASN-País', 'correlacion'),
        ('Proveedores sospechosos', 'sospechosos'),
    ]:
        t = tiempos.get(key, 0)
        print(f"      {nombre:<30s} {formatear_tiempo(t):>10s}")
    print(f"      {'─' * 42}")
    print(f"      {'TOTAL':<30s} {formatear_tiempo(tiempo_total_proc):>10s}")

    print(f"""
  ✅ FASE 6 COMPLETADA — Detección de Patrones y Clustering

  Archivos generados:
    - clustering.py           → Módulo de clustering implementado
    - demo_clustering.py      → Esta demo
    - visualizaciones.py      → Funciones de visualización Plotly
    - clusters_mapa.html      → Mapa interactivo de clusters
    - top_asn.html            → Barras top ASN
    - heatmap_mundial.html    → Heatmap de densidad global
    - timeline_ataques.html   → Línea de tiempo de ataques
    - regiones_criticas.html  → Mapa de regiones críticas
    - top_paises.html         → Distribución por país
    """)

    # Agregar archivos generados al resumen
    return {
        'n_celdas_grid': n_celdas,
        'n_celdas_top': n_celdas_top,
        'n_clusters_dbscan': n_clusters,
        'n_regiones_criticas': n_regiones,
        'top_asn': top10_asn_list,
        'top_sospechosos': top5_sospechosos_list,
        'total_paises': len(paises_agrupados),
        'tiempo_total': tiempo_total_proc,
    }


if __name__ == "__main__":
    main()
