#!/usr/bin/env python3
"""
demo_temporal.py — Demostración del Análisis Temporal para SHIELD IoT (Fase 4)
================================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
          Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Demo que integra el KD-Tree espacial con análisis temporal para detectar
campañas coordinadas de ataques.

Flujo:
  1. Carga dataset_geo.csv (~1.7M registros con coordenadas)
  2. Construye el KD-Tree con puntos geográficos válidos
  3. Crea ventanas temporales (5 min, 30 min, 1 hora)
  4. Ejecuta detección de campañas coordinadas
  5. Encuentra hotspots de actividad
  6. Genera reporte temporal completo

Ejecución:
  python3 demo_temporal.py

Requiere:
  - analisis_temporal.py
  - kdtree.py
  - dataset_geo.csv
"""

import pandas as pd
import numpy as np
import sys
import os
import time

# Asegurar que podemos importar desde el mismo directorio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kdtree import KDTree, haversine
from analisis_temporal import (
    VentanaTemporal,
    FusionEspacioTemporal,
    DetectorCampanas,
    generar_reporte_temporal,
    formatear_reporte,
)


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


def main():
    tiempo_total = time.time()

    print(r"""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║       SHIELD IoT — FASE 4: ANÁLISIS TEMPORAL                      ║
║                                                                    ║
║   Spatial Hybrid Indexing for Enhanced Lateral Detection           ║
║                                                                    ║
║   → Integración KD-Tree espacial + ventanas temporales             ║
║   → Detección de campañas coordinadas de ataques                   ║
║   → Análisis de simultaneidad temporal + proximidad geográfica     ║
║                                                                    ║
╚══════════════════════════════════════════════════════════════════════╝
    """)

    # ==================================================================
    # PASO 1: Cargar dataset
    # ==================================================================
    mostrar_separador("PASO 1: Cargando dataset geolocalizado")

    archivo = "dataset_geo.csv"
    print(f"  Archivo: {archivo}")
    print(f"  Esto puede tomar unos segundos...")

    t0 = time.time()
    df = pd.read_csv(archivo)
    tiempo_carga = time.time() - t0

    # Filtrar solo coordenadas válidas
    mask = df["Latitud"].notna() & df["Longitud"].notna()
    df_valid = df[mask].copy().reset_index(drop=True)

    total = len(df)
    validos = len(df_valid)
    invalidos = total - validos

    print(f"\n  Registros totales:       {total:>10,}")
    print(f"  Con coordenadas válidas: {validos:>10,} ({validos/total*100:.1f}%)")
    print(f"  Sin coordenadas:         {invalidos:>10,} ({invalidos/total*100:.1f}%)")
    print(f"  Columnas:                {list(df_valid.columns)}")
    print(f"  ⏱  Tiempo de carga:      {formatear_tiempo(tiempo_carga)}")

    # ==================================================================
    # PASO 2: Estadísticas rápidas del dataset
    # ==================================================================
    mostrar_separador("PASO 2: Estadísticas del dataset")

    paises = df_valid["País"].value_counts()
    labels = df_valid["Label"].value_counts()
    ips_unicas = df_valid["Src IP"].nunique()

    # Parsear timestamps para estadísticas
    ts = pd.to_datetime(df_valid["Timestamp"])

    print(f"  Países representados:    {len(paises)}")
    print(f"  IPs origen únicas:       {ips_unicas:,}")
    print(f"  Rango de fechas:         {ts.min()}  →  {ts.max()}")
    print(f"  Días de cobertura:       {(ts.max()-ts.min()).days} días")
    print()

    print(f"  Top 5 países por ataques:")
    for pais, count in paises.head(5).items():
        print(f"    {pais:<30s} {count:>8,} ({count/validos*100:5.1f}%)")

    print(f"\n  Distribución por tipo de ataque:")
    for label, count in labels.items():
        print(f"    {label:<12s} {count:>8,} ({count/validos*100:5.1f}%)")

    # ==================================================================
    # PASO 3: Ventanas temporales
    # ==================================================================
    mostrar_separador("PASO 3: Ventanas temporales")

    print(f"  Configuraciones de ventana:")
    print(f"  {'Tamaño':>10s}  {'Ventanas':>10s}")
    print(f"  {'-'*10:>10s}  {'-'*10:>10s}")

    tiempos_ventana = {}
    for nombre, mins in [
        ("5 min", 5),
        ("30 min", 30),
        ("1 hora", 60),
    ]:
        t0 = time.time()
        n = VentanaTemporal.contar_ventanas(df_valid, mins)
        tiempos_ventana[mins] = time.time() - t0
        print(f"  {nombre:>10s}  {n:>10,}")

    print()
    print(f"  Ejemplo de ventana de 30 min:")
    df_ejemplo = VentanaTemporal.segmentar(df_valid.head(), 30)
    for _, row in df_ejemplo[["Timestamp", "Ventana"]].head(3).iterrows():
        print(f"    {row['Timestamp']:>22s}  →  {row['Ventana']}")

    # ==================================================================
    # PASO 4: Construir KD-Tree
    # ==================================================================
    mostrar_separador("PASO 4: Construyendo KD-Tree")

    puntos = df_valid[["Latitud", "Longitud"]].values.astype(np.float64)
    print(f"  Puntos a indexar: {len(puntos):,}")
    print(f"  Memoria del arreglo: {puntos.nbytes / 1024**2:.1f} MB")
    print()

    t0 = time.time()
    tree = KDTree(puntos)
    tiempo_kdtree = time.time() - t0

    altura = tree.altura()
    altura_ideal = int(np.log2(tree.n)) + 1

    print(f"\n  Estadísticas del KD-Tree:")
    print(f"    Nodos:                {tree.size():>12,}")
    print(f"    Altura real:          {altura:>12}")
    print(f"    Altura ideal (log₂n): {altura_ideal:>12}")
    print(f"    Factor de balance:    {altura/altura_ideal:.2f}x")
    print(f"    ⏱  Construcción:       {formatear_tiempo(tree.tiempo_construccion)}")

    # ==================================================================
    # PASO 5: FusionEspacioTemporal — Consulta combinada
    # ==================================================================
    mostrar_separador("PASO 5: Fusión Espacio-Temporal (ejemplo)")

    # Punto de consulta: Tokio (zona de alta actividad)
    QUERY_TOKIO = [35.6762, 139.6503]
    RADIO_KM = 500

    print(f"  Consultando ataques cerca de Tokio")
    print(f"  Centro: ({QUERY_TOKIO[0]:.4f}, {QUERY_TOKIO[1]:.4f})")
    print(f"  Radio:  {RADIO_KM} km")
    print(f"  Ventana: 30 min")
    print()

    fusion = FusionEspacioTemporal(tree, df_valid)
    t0 = time.time()
    df_fusion = fusion.ataques_coordinados(QUERY_TOKIO, RADIO_KM, 30)
    tiempo_fusion = time.time() - t0

    if len(df_fusion) > 0:
        print(f"  Se encontraron {len(df_fusion)} ventanas con ataques en la zona:")
        print(f"  {'Ventana':<30s}  {'Ataques':>8s}  {'IPs únicas':>10s}  {'Países':>7s}")
        print(f"  {'-'*30:>30s}  {'-'*8:>8s}  {'-'*10:>10s}  {'-'*7:>7s}")
        for _, row in df_fusion.head(5).iterrows():
            print(f"  {row['Ventana']:<30s}  {row['Total_Ataques']:>8,}  "
                  f"{row['IPs_Unicas']:>10,}  {row['Paises_Distintos']:>7}")
        if len(df_fusion) > 5:
            print(f"  ... y {len(df_fusion)-5} ventanas más")
    else:
        print("  No se encontraron ataques en la zona.")

    print(f"\n  ⏱  Tiempo de consulta: {formatear_tiempo(tiempo_fusion)}")

    # ==================================================================
    # PASO 6: Detectar campañas coordinadas
    # ==================================================================
    mostrar_separador("PASO 6: Detectando campañas coordinadas")

    print(f"  Criterio: ≥3 IPs de ≥3 países diferentes")
    print()

    # ---- Pasada única: 30 min, 200 km ----
    # Se usa radio de 200km para cubrir clusters multinacionales cercanos
    # (p.ej., países europeos como Alemania-Países Bajos-Francia)
    print(f"  ─── Parámetros: Ventana=30min, Radio=200km ───")
    t0 = time.time()
    campanas = DetectorCampanas.detectar_coordinacion(
        df_valid, tree, radio_km=200, ventana_minutos=30,
    )
    tiempo_campanas = time.time() - t0

    # ---- Mostrar resultados ----
    solo_campanas = campanas[campanas['Es_Campana'] == True] if len(campanas) > 0 else pd.DataFrame()
    n_campanas = len(solo_campanas)
    no_campanas = len(campanas) - n_campanas if len(campanas) > 0 else 0

    print(f"\n  {'='*60}")
    print(f"  RESULTADOS DE DETECCIÓN")
    print(f"  {'='*60}")
    if len(campanas) > 0:
        print(f"  Total clusters encontrados:     {len(campanas)}")
        print(f"  Campañas coordinadas (✓):       {n_campanas}")
        print(f"  No campañas (✗):               {no_campanas}")
    else:
        print(f"  Total clusters encontrados:     0")
        print(f"  Campañas coordinadas (✓):       0")

    print(f"  {'='*60}")

    if n_campanas > 0:
        print(f"\n  TOP CAMPAÑAS COORDINADAS:")
        print(f"  {'#':>3s}  {'Ventana':<28s}  {'Centro':<16s}  "
              f"{'IPs':>5s}  {'Países':>7s}  {'Ataques':>8s}")
        print(f"  {'-'*3:>3s}  {'-'*28:>28s}  {'-'*16:>16s}  "
              f"{'-'*5:>5s}  {'-'*7:>7s}  {'-'*8:>8s}")
        for i, (_, row) in enumerate(solo_campanas.head(10).iterrows(), 1):
            print(f"  {i:>3d}  {row['Ventana']:<28s}  {row['Centro (lat,lon)']:<16s}  "
                  f"{row['IPs_Unicas']:>5d}  {row['Paises']:>7d}  "
                  f"{row['Total_Ataques']:>8d}")

        print(f"\n  DETALLE — Top 3 campañas:")
        for i, (_, row) in enumerate(solo_campanas.head(3).iterrows(), 1):
            print(f"\n    Campaña #{i}:")
            print(f"      Ventana:      {row['Ventana']}")
            print(f"      Centro:       {row['Centro (lat,lon)']}")
            print(f"      Radio:        {row['Radio (km)']} km")
            print(f"      IPs únicas:   {row['IPs_Unicas']:,}")
            print(f"      Países:       {row['Paises']} → {row['Lista_Paises']}")
            print(f"      Total ataques: {row['Total_Ataques']:,}")
    else:
        print(f"\n  No se detectaron campañas coordinadas (≥3 IPs de ≥3 países")
        print(f"  en el mismo radio de 200 km en ventanas de 30 min).")
        print()
        print(f"  ANÁLISIS: Los atacantes en este dataset están distribuidos")
        print(f"  globalmente y, dentro de una misma ventana temporal, las IPs")
        print(f"  de la misma región geográfica tienden a pertenecer al mismo país.")
        print(f"  Esto es consistente con botnets geográficamente concentrados.")
        print(f"  Para encontrar campañas multi-país se requeriría un radio mayor")
        print(f"  (p.ej. 1000+ km para cubrir países europeos vecinos).")

    print(f"\n  ⏱  Tiempo de detección: {formatear_tiempo(tiempo_campanas)}")

    # ==================================================================
    # PASO 7: Hotspots (5 min)
    # ==================================================================
    mostrar_separador("PASO 7: Top 10 Hotspots de actividad")

    print(f"  Buscando zonas con mayor densidad de ataques en ventanas de 5 min...")
    print()

    t0 = time.time()
    hotspots = DetectorCampanas.top_hotspots(df_valid, tree, top_n=10)
    tiempo_hotspots = time.time() - t0

    if len(hotspots) > 0:
        print(f"  TOP {len(hotspots)} HOTSPOTS:")
        print(f"  {'#':>3s}  {'Latitud':>8s}  {'Longitud':>9s}  "
              f"{'Ataques':>8s}  {'IPs':>6s}  {'Países':>7s}  Ventana")
        print(f"  {'-'*3:>3s}  {'-'*8:>8s}  {'-'*9:>9s}  "
              f"{'-'*8:>8s}  {'-'*6:>6s}  {'-'*7:>7s}  {'-'*30}")
        for i, (_, row) in enumerate(hotspots.iterrows(), 1):
            ventana_corta = row['ventana'][:30] if len(str(row['ventana'])) > 30 else row['ventana']
            print(f"  {i:>3d}  {row['lat']:>8.1f}  {row['lon']:>9.1f}  "
                  f"{row['total_ataques']:>8,}  {row['ips_unicas']:>6.0f}  "
                  f"{row['paises']:>7.0f}  {ventana_corta}")
    else:
        print("  No se encontraron hotspots.")

    print(f"\n  ⏱  Tiempo de cálculo: {formatear_tiempo(tiempo_hotspots)}")

    # ==================================================================
    # PASO 8: Reporte temporal completo
    # ==================================================================
    mostrar_separador("PASO 8: Reporte temporal completo")

    print(f"  Generando reporte...")
    t0 = time.time()
    reporte = generar_reporte_temporal(df_valid)
    tiempo_reporte = time.time() - t0

    print(formatear_reporte(reporte))
    print(f"\n  ⏱  Reporte generado en {formatear_tiempo(tiempo_reporte)}")

    # ==================================================================
    # RESUMEN FINAL
    # ==================================================================
    mostrar_separador("RESUMEN FINAL — FASE 4 COMPLETADA")

    # Recolectar estadísticas clave para el resumen
    n_ventanas_5min = VentanaTemporal.contar_ventanas(df_valid, 5)
    n_ventanas_30min = VentanaTemporal.contar_ventanas(df_valid, 30)
    n_campanas_unicas = len(solo_campanas)
    top3_campanas = solo_campanas.head(3) if n_campanas_unicas > 0 else pd.DataFrame()
    hora_pico, count_pico = reporte['hora_mas_activa']
    dia_pico, count_dia = reporte['dia_mas_activo']

    nombres_dia = {
        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado',
        'Sunday': 'Domingo'
    }
    dia_pico_es = nombres_dia.get(dia_pico, dia_pico)

    promedios_5min = reporte['top10_ventanas_5min'].mean() if len(reporte['top10_ventanas_5min']) > 0 else 0

    tiempo_total_proc = time.time() - tiempo_total

    print(f"""
  📊 RESUMEN — ANÁLISIS TEMPORAL SHIELD IoT
  ────────────────────────────────────────────────────────────

  ⏱  TIEMPOS DE PROCESAMIENTO
      Carga de datos:              {formatear_tiempo(tiempo_carga):>10s}
      Construcción KD-Tree:        {formatear_tiempo(tree.tiempo_construccion):>10s}
      Detección de campañas:       {formatear_tiempo(tiempo_campanas):>10s}
      Hotspots:                    {formatear_tiempo(tiempo_hotspots):>10s}
      Reporte temporal:            {formatear_tiempo(tiempo_reporte):>10s}
      ─────────────────────────────────────
      TOTAL:                       {formatear_tiempo(tiempo_total_proc):>10s}

  📈 VENTANAS TEMPORALES GENERADAS
      Ventanas de 5 min:           {n_ventanas_5min:>10,}
      Ventanas de 30 min:          {n_ventanas_30min:>10,}
      Ventanas de 1 hora:           {VentanaTemporal.contar_ventanas(df_valid, 60):>10,}

  🚨 CAMPAÑAS COORDINADAS DETECTADAS
      Total campañas (30 min, 200 km):  {n_campanas_unicas:>10,}
    """)

    if n_campanas_unicas > 0 and len(top3_campanas) > 0:
        print("  TOP 3 CAMPAÑAS:")
        for i, (_, row) in enumerate(top3_campanas.iterrows(), 1):
            print(f"    #{i}: {row['Ventana']:<30s} | "
                  f"Centro: {row['Centro (lat,lon)']:<16s} | "
                  f"{row['IPs_Unicas']:>5} IPs | "
                  f"{row['Paises']:>2} países")
        print()

    print(f"""  🔥 TOP 5 HOTSPOTS
      {'#':>3s}  {'Ubicación':<18s}  {'Ataques':>8s}  {'IPs':>6s}  {'Países':>7s}""")
    if len(hotspots) > 0:
        for i, (_, row) in enumerate(hotspots.head(5).iterrows(), 1):
            loc = f"({row['lat']:.1f}, {row['lon']:.1f})"
            print(f"      {i:>3d}  {loc:<18s}  {row['total_ataques']:>8,.0f}  "
                  f"{row['ips_unicas']:>6,.0f}  {row['paises']:>7,.0f}")

    print(f"""
  ⏰ PICO DE ACTIVIDAD
      Hora del día con más ataques:  {hora_pico:>2d}:00  ({count_pico:,} ataques)
      Día con más ataques:           {dia_pico_es}  ({count_dia:,} ataques)

  ✅ FASE 4 COMPLETADA — Análisis Temporal integrado con KD-Tree
    """)

    print(f"\n  ⏱  Tiempo total de procesamiento: {formatear_tiempo(tiempo_total_proc)}")


if __name__ == "__main__":
    main()
