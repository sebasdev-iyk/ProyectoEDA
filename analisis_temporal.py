#!/usr/bin/env python3
"""
analisis_temporal.py — Análisis Temporal para SHIELD IoT (Fase 4)
==================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
          Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Integra análisis temporal con el KD-Tree espacial para detectar campañas
coordinadas de ataques basadas en simultaneidad temporal + proximidad geográfica.

Clases:
  - VentanaTemporal        → Segmentación del dataset en ventanas de tiempo
  - FusionEspacioTemporal  → Consultas que combinan espacio (KD-Tree) y tiempo
  - DetectorCampanas       → Detección automática de campañas coordinadas

Funciones:
  - generar_reporte_temporal() → Reporte completo de métricas temporales
  - formatear_reporte()        → Formatea el reporte para consola

Dependencias: pandas, numpy, kdtree.py
"""

import pandas as pd
import numpy as np
import time
from collections import Counter


# ============================================================================
# Clase: VentanaTemporal
# ============================================================================

class VentanaTemporal:
    """
    Configuración y segmentación del dataset en ventanas de tiempo.

    Las ventanas permiten agrupar registros que ocurren dentro del mismo
    intervalo temporal, facilitando el análisis de simultaneidad.

    Configuraciones predefinidas:
        - 5 minutos  → para detección de ráfagas (hotspots)
        - 30 minutos → para campañas coordinadas de corta duración
        - 1 hora     → para campañas extendidas
    """

    VENTANAS_DISPONIBLES = {
        '5 minutos': 5,
        '30 minutos': 30,
        '1 hora': 60,
    }

    @staticmethod
    def segmentar(df, ventana_minutos):
        """
        Segmenta el dataset en intervalos de tiempo.

        Agrupa los registros en ventanas discretas y añade una columna
        'Ventana' con formato 'YYYY-MM-DD HH:MM:SS - HH:MM:SS'.

        El algoritmo usa timestamp flooring: cada registro se asigna a la
        ventana que contiene su timestamp (redondeando hacia abajo al
        múltiplo de ventana_minutos más cercano).

        Args:
            df: DataFrame con columna 'Timestamp' en formato YYYY-MM-DD HH:MM:SS
            ventana_minutos: tamaño de la ventana en minutos (5, 30, 60, etc.)

        Returns:
            DataFrame con columna 'Ventana' añadida (copia, no modifica original).
            El índice original se preserva para alineación con KD-Tree.
        """
        df = df.copy()

        # Parsear timestamps a datetime
        ts = pd.to_datetime(df['Timestamp'])

        # Redondear hacia abajo al inicio de la ventana
        freq = f'{ventana_minutos}min'
        inicio = ts.dt.floor(freq)

        # Calcular el final de la ventana
        fin = inicio + pd.Timedelta(minutes=ventana_minutos)

        # Crear etiqueta: YYYY-MM-DD HH:MM:SS - HH:MM:SS
        df['Ventana'] = (
            inicio.dt.strftime('%Y-%m-%d %H:%M:%S') +
            ' - ' +
            fin.dt.strftime('%H:%M:%S')
        )

        return df

    @staticmethod
    def contar_ventanas(df, ventana_minutos):
        """
        Cuenta cuántas ventanas se generarían con el tamaño dado.

        Args:
            df: DataFrame con columna 'Timestamp'
            ventana_minutos: tamaño de ventana en minutos

        Returns:
            int: número de ventanas únicas
        """
        ts = pd.to_datetime(df['Timestamp'])
        freq = f'{ventana_minutos}min'
        ventanas = ts.dt.floor(freq).unique()
        return len(ventanas)


# ============================================================================
# Clase: FusionEspacioTemporal
# ============================================================================

class FusionEspacioTemporal:
    """
    Fusiona la información espacial (KD-Tree) con ventanas temporales
    para consultar ataques que cumplen simultáneamente condiciones
    geográficas y temporales.

    El dataframe debe tener el mismo índice que los puntos del KD-Tree
    (reset_index(drop=True) con solo filas de coordenadas válidas).
    """

    def __init__(self, kdtree, df):
        """
        Args:
            kdtree: KDTree construido con los mismos puntos que df
            df: DataFrame con columnas 'Latitud', 'Longitud', 'Timestamp',
                'Src IP', 'País', 'Label'
        """
        self.kdtree = kdtree
        self.df = df

    def ataques_coordinados(self, punto, radio_km, ventana_minutos):
        """
        Encuentra ataques cercanos a un punto geográfico que ocurrieron
        dentro de la misma ventana temporal.

        Algoritmo:
          1. Segmenta el dataset en ventanas del tamaño dado
          2. Ejecuta búsqueda por rango (KD-Tree) desde el punto dado
          3. Filtra los resultados para quedarse solo con los del rango
          4. Agrupa por ventana temporal y calcula estadísticas

        Args:
            punto: [lat, lon] coordenadas del centro de búsqueda
            radio_km: radio de búsqueda geográfica en kilómetros
            ventana_minutos: tamaño de ventana temporal para agrupar

        Returns:
            DataFrame con columnas:
                Ventana, Total_Ataques, IPs_Unicas, Paises_Distintos,
                Labels (top 3), Top_Paises, Tiempo_Consulta_KDTree_ms
            Vacío si no hay resultados.
        """
        # Segmentar temporalmente
        df_seg = VentanaTemporal.segmentar(self.df, ventana_minutos)

        # Búsqueda espacial con KD-Tree
        t0 = time.time()
        rango_res = self.kdtree.rango(punto, radio_km)
        t_range = time.time() - t0

        if not rango_res:
            return pd.DataFrame()

        # Obtener las filas del dataframe que caen dentro del rango
        indices = [idx for _, idx in rango_res]
        df_rango = df_seg.iloc[indices]

        # Agrupar por ventana temporal
        resultados = []
        for ventana, grupo in df_rango.groupby('Ventana', sort=True):
            total = len(grupo)
            ips = grupo['Src IP'].nunique()
            paises = grupo['País'].nunique()

            # Top labels en esta ventana
            labels_top = grupo['Label'].value_counts().head(3).to_dict()

            # Top países
            paises_top = grupo['País'].value_counts().head(5).to_dict()

            resultados.append({
                'Ventana': ventana,
                'Total_Ataques': total,
                'IPs_Unicas': ips,
                'Paises_Distintos': paises,
                'Labels': labels_top,
                'Top_Paises': paises_top,
            })

        df_result = pd.DataFrame(resultados)
        if len(df_result) > 0:
            df_result = df_result.sort_values('Total_Ataques', ascending=False)
            df_result['Tiempo_Consulta_KDTree_ms'] = round(t_range * 1000, 2)

        return df_result


# ============================================================================
# Clase: DetectorCampanas
# ============================================================================

class DetectorCampanas:
    """
    Detecta campañas coordinadas de ataques: múltiples IPs desde diferentes
    países atacando dentro del mismo radio geográfico Y en la misma ventana
    temporal.

    Criterio de campaña coordinada:
        - Mínimo 3 IPs únicas origen
        - Mínimo 3 países distintos
        - Misma ventana temporal
        - Mismo radio geográfico (definido por el usuario)

    Usa grid clustering (~0.5° ≈ 55 km) sobre las coordenadas redondeadas
    para identificar candidatos a clúster antes de consultar el KD-Tree,
    minimizando el número de range queries costosas.
    """

    @staticmethod
    def detectar_coordinacion(df, kdtree, radio_km=100, ventana_minutos=30, top_clusters=15):
        """
        Detecta campañas coordinadas en todo el dataset.

        Algoritmo:
          1. Segmenta el dataset en ventanas temporales del tamaño dado
          2. Para cada ventana con suficientes datos (>10 registros, ≥3 IPs, ≥3 países):
             a. Encuentra las zonas de mayor densidad mediante grid clustering (~0.5°)
             b. Para las top N zonas densas, ejecuta range query con KD-Tree
             c. Cruza los índices del rango con los de la ventana actual
             d. Si hay ≥3 IPs de ≥3 países dentro del radio → campaña coordinada
          3. Retorna todas las campañas encontradas

        Optimizaciones:
            - El pre-filtro por celda de grilla solo identifica DÓNDE consultar
            - El range query captura TODOS los puntos cercanos (incluso de otras celdas)
            - Cache de range queries para evitar consultas duplicadas
            - Solo procesa las top N celdas por ventana

        Args:
            df: DataFrame con columnas de coordenadas y temporales
            kdtree: KDTree indexando las coordenadas
            radio_km: radio geográfico para considerar proximidad (default: 100 km)
            ventana_minutos: tamaño de ventana temporal (default: 30 min)
            top_clusters: máx. clusters a evaluar por ventana (default: 15)

        Returns:
            DataFrame con columnas:
                Ventana, Centro (lat,lon), Radio (km), IPs_Unicas, Paises,
                Total_Ataques, Lista_Paises, Es_Campana
        """
        t0 = time.time()

        # --- 1. Segmentar en ventanas ---
        df_seg = VentanaTemporal.segmentar(df, ventana_minutos)
        ventanas_byname = sorted(df_seg['Ventana'].unique())

        # Pre-calcular stats de cada ventana y quedarse con las top N
        # (las ventanas más activas tienen más probabilidad de contener campañas)
        ventana_stats = []
        for v in ventanas_byname:
            mask_v = df_seg['Ventana'] == v
            n_total = mask_v.sum()
            n_ips = df_seg.loc[mask_v, 'Src IP'].nunique()
            n_paises = df_seg.loc[mask_v, 'País'].nunique()
            if n_total >= 10 and n_ips >= 3 and n_paises >= 3:
                ventana_stats.append((v, n_total, n_ips, n_paises))

        # Ordenar por total descendente y tomar las más activas
        max_windows = 30
        ventana_stats.sort(key=lambda x: -x[1])
        ventana_stats = ventana_stats[:max_windows]

        total_ventanas = len(ventana_stats)
        print(f"  Ventanas totales: {len(ventanas_byname)}, procesando top {total_ventanas} más activas")
        print(f"  Radio geográfico: {radio_km} km")
        print(f"  Ventana temporal: {ventana_minutos} min")

        resultados = []
        cache_rango = {}  # cache: (lat, lon, radio) -> indices para evitar range queries duplicadas

        for i, (ventana, n_total, n_ips, n_paises) in enumerate(ventana_stats):
            # Progreso cada 25%
            if total_ventanas >= 4 and (i + 1) % max(1, total_ventanas // 4) == 0:
                pct = (i + 1) / total_ventanas * 100
                print(f"  Progreso: {i+1}/{total_ventanas} ({pct:.0f}%)  "
                      f"[encontradas: {len(resultados)} campañas]")

            mask = df_seg['Ventana'] == ventana
            df_ven = df_seg[mask]

            # --- 2. Grid clustering para encontrar DÓNDE consultar ---
            df_ven = df_ven.copy()
            # Redondear al 0.5° más cercano (~55 km) para celdas de agrupación
            df_ven['lat_r'] = (df_ven['Latitud'] * 2).round() / 2
            df_ven['lon_r'] = (df_ven['Longitud'] * 2).round() / 2

            clusters = df_ven.groupby(['lat_r', 'lon_r']).agg(
                ips=('Src IP', 'nunique'),
                total=('Src IP', 'count'),
            ).reset_index()

            # Ordenar por total descendente y tomar top N
            clusters = clusters.sort_values('total', ascending=False).head(top_clusters)

            # --- 4. Evaluar cada clúster ---
            # NOTA: el grid clustering SOLO identifica dónde hacer range queries.
            # Cada range query capturará TODOS los puntos cercanos (otras celdas),
            # incluyendo países mezclados dentro del radio.
            indices_ventana = set(df_ven.index)
            cache_rango = {}  # cache: (lat, lon, radio) -> indices

            for _, crow in clusters.iterrows():
                if crow['ips'] < 3:
                    continue

                centro = [crow['lat_r'], crow['lon_r']]

                # Cache de range queries (mismo centro, mismo radio)
                cache_key = (centro[0], centro[1], radio_km)
                if cache_key in cache_rango:
                    indices_rango = cache_rango[cache_key]
                else:
                    rango_res = kdtree.rango(centro, radio_km)
                    indices_rango = {idx for _, idx in rango_res} if rango_res else set()
                    cache_rango[cache_key] = indices_rango

                if not indices_rango:
                    continue

                # Cruce con los índices de esta ventana
                indices_comunes = indices_rango & indices_ventana

                if len(indices_comunes) < 3:
                    continue

                df_camp = df_seg.loc[list(indices_comunes)]
                ips_unicas = df_camp['Src IP'].nunique()
                paises_unicos = df_camp['País'].nunique()
                es_campana = ips_unicas >= 3 and paises_unicos >= 3

                # Lista de países involucrados
                paises_lista = (
                    df_camp['País']
                    .value_counts()
                    .index[:10]
                    .tolist()
                )

                resultados.append({
                    'Ventana': ventana,
                    'Centro (lat,lon)': f'({centro[0]:.2f}, {centro[1]:.2f})',
                    'Radio (km)': radio_km,
                    'IPs_Unicas': ips_unicas,
                    'Paises': paises_unicos,
                    'Total_Ataques': len(df_camp),
                    'Lista_Paises': ', '.join(paises_lista),
                    'Es_Campana': es_campana,
                })

        t_total = time.time() - t0

        df_result = pd.DataFrame(resultados)
        if len(df_result) > 0:
            # Eliminar duplicados (mismo centro y ventana)
            df_result = (
                df_result
                .drop_duplicates(subset=['Ventana', 'Centro (lat,lon)'])
                .sort_values('Total_Ataques', ascending=False)
                .reset_index(drop=True)
            )

        print(f"\n  ⏱  Procesamiento completado en {t_total:.2f}s")
        return df_result

    @staticmethod
    def top_hotspots(df, kdtree, top_n=10):
        """
        Encuentra las zonas geográficas con mayor densidad de ataques
        en ventanas cortas (5 minutos).

        Para cada ventana de 5 minutos, identifica la celda de grilla
        (~0.5° × 0.5°) con más ataques. Luego retorna las top_n celdas
        con mayor concentración en todo el período.

        Args:
            df: DataFrame con columnas de coordenadas y temporales
            kdtree: KDTree (no usado directamente, pero mantenido por
                    consistencia de interfaz)
            top_n: número de hotspots a retornar (default: 10)

        Returns:
            DataFrame con columnas:
                lat, lon, total_ataques, ips_unicas, paises, ventana
        """
        # Segmentar en ventanas de 5 minutos
        print(f"  Segmentando en ventanas de 5 minutos...")
        t0 = time.time()
        df_seg = VentanaTemporal.segmentar(df, 5)
        print(f"  {VentanaTemporal.contar_ventanas(df, 5)} ventanas generadas")

        # Diccionario temporal: celda -> contadores
        # Para evitar iterar todas las ventanas individualmente (miles),
        # agrupamos por celda de grilla redondeada a 0.5° y contamos
        # cuántas ventanas distintas tienen actividad en cada celda.
        df_temp = df_seg.copy()
        df_temp['lat_r'] = df_temp['Latitud'].round(1)
        df_temp['lon_r'] = df_temp['Longitud'].round(1)

        # Agrupar por celda + ventana para encontrar concentraciones
        hotspots_raw = (
            df_temp
            .groupby(['lat_r', 'lon_r', 'Ventana'])
            .agg(
                total=('Src IP', 'count'),
                ips=('Src IP', 'nunique'),
                paises=('País', lambda x: x.nunique()),
            )
            .reset_index()
            .sort_values('total', ascending=False)
        )

        # Tomar top_n celdas más activas (independientemente de la ventana)
        # y para cada una registrar la ventana con más actividad
        top_celdas = (
            hotspots_raw
            .groupby(['lat_r', 'lon_r'])
            .agg(
                total_ataques=('total', 'max'),
                ips_unicas=('ips', 'max'),
                paises=('paises', 'max'),
                ventana=('Ventana', 'first'),
            )
            .reset_index()
            .sort_values('total_ataques', ascending=False)
            .head(top_n)
        )

        # Renombrar columnas
        top_celdas = top_celdas.rename(columns={
            'lat_r': 'lat',
            'lon_r': 'lon',
        })

        t_total = time.time() - t0
        print(f"  ⏱  Hotspots calculados en {t_total:.2f}s")

        return top_celdas


# ============================================================================
# Funciones de reporte
# ============================================================================

def generar_reporte_temporal(df):
    """
    Genera un reporte completo de análisis temporal del dataset.

    Calcula:
      1. Distribución de ataques por hora del día
      2. Distribución por día de la semana
      3. Top 5 horas más activas
      4. Correlación entre hora y tipo de ataque (label)
      5. Ventanas con más ataques simultáneos (5 min y 30 min)
      6. Estadísticas generales de cobertura temporal

    Args:
        df: DataFrame con columna 'Timestamp'

    Returns:
        dict: reporte con todas las métricas calculadas
    """
    reporte = {}

    # Parsear timestamp
    ts = pd.to_datetime(df['Timestamp'])
    df_temp = df.copy()
    df_temp['hora'] = ts.dt.hour
    df_temp['dia_semana'] = ts.dt.day_name()
    df_temp['fecha'] = ts.dt.date
    df_temp['minuto'] = ts.dt.minute

    # ==================================================================
    # 1. Distribución por hora del día
    # ==================================================================
    por_hora = df_temp.groupby('hora').size()
    reporte['por_hora'] = por_hora

    # ==================================================================
    # 2. Distribución por día de la semana
    # ==================================================================
    orden_dias = [
        'Monday', 'Tuesday', 'Wednesday', 'Thursday',
        'Friday', 'Saturday', 'Sunday'
    ]
    por_dia = df_temp.groupby('dia_semana').size()
    por_dia = por_dia.reindex(
        [d for d in orden_dias if d in por_dia.index]
    ).fillna(0).astype(int)
    reporte['por_dia_semana'] = por_dia

    # ==================================================================
    # 3. Top 5 horas más activas
    # ==================================================================
    top5_horas = por_hora.nlargest(5)
    reporte['top5_horas'] = top5_horas

    # ==================================================================
    # 4. Correlación hora vs tipo de ataque
    # ==================================================================
    hora_label = (
        df_temp
        .groupby(['hora', 'Label'])
        .size()
        .unstack(fill_value=0)
    )
    reporte['hora_vs_label'] = hora_label

    # ==================================================================
    # 5. Métricas adicionales
    # ==================================================================
    # Hora con más ataques
    hora_max = por_hora.idxmax()
    reporte['hora_mas_activa'] = (int(hora_max), int(por_hora.max()))

    # Día con más ataques
    dia_max = por_dia.idxmax()
    reporte['dia_mas_activo'] = (dia_max, int(por_dia.max()))

    # Ventanas de 5 min con más ataques simultáneos
    df_5min = VentanaTemporal.segmentar(df, 5)
    ventanas_5min = (
        df_5min
        .groupby('Ventana')
        .size()
        .sort_values(ascending=False)
    )
    reporte['top10_ventanas_5min'] = ventanas_5min.head(10)

    # Ventanas de 30 min con más ataques simultáneos
    df_30min = VentanaTemporal.segmentar(df, 30)
    ventanas_30min = (
        df_30min
        .groupby('Ventana')
        .size()
        .sort_values(ascending=False)
    )
    reporte['top10_ventanas_30min'] = ventanas_30min.head(10)

    # ==================================================================
    # 6. Estadísticas generales
    # ==================================================================
    reporte['total_registros'] = len(df)
    diff = ts.max() - ts.min()
    reporte['dias_cobertura'] = round(diff.total_seconds() / 86400, 1)
    reporte['horas_cobertura'] = round(diff.total_seconds() / 3600, 1)
    reporte['rango_fechas'] = f"{ts.min()}  →  {ts.max()}"

    return reporte


def formatear_reporte(reporte):
    """
    Formatea el reporte generado por generar_reporte_temporal() para
    impresión legible en consola.

    Args:
        reporte: dict generado por generar_reporte_temporal()

    Returns:
        str: texto formateado listo para print()
    """
    lines = []
    _w = lines.append

    _w("=" * 72)
    _w("  REPORTE DE ANÁLISIS TEMPORAL — SHIELD IoT")
    _w("=" * 72)
    _w("")

    # ---- Información general ----
    _w("  📋 INFORMACIÓN GENERAL")
    _w("  " + "-" * 60)
    _w(f"  Período de análisis:  {reporte['rango_fechas']}")
    _w(f"  Registros analizados: {reporte['total_registros']:>12,}")
    _w(f"  Cobertura temporal:   {reporte['dias_cobertura']:>8.1f} días  "
       f"({reporte['horas_cobertura']:.1f} horas)")
    _w("")

    # ---- Top 5 horas más activas ----
    _w("  ⏰ TOP 5 HORAS MÁS ACTIVAS")
    _w("  " + "-" * 60)
    _w(f"  {'Hora':>6s}  {'Ataques':>10s}  {'% del total':>10s}")
    _w(f"  {'-'*6:>6s}  {'-'*10:>10s}  {'-'*10:>10s}")
    total = reporte['total_registros']
    for hora, count in reporte['top5_horas'].items():
        pct = count / total * 100
        _w(f"  {hora:>6d}:00  {count:>10,}  {pct:>9.1f}%")
    _w("")

    # ---- Distribución por hora (gráfico de barras) ----
    _w("  📊 DISTRIBUCIÓN POR HORA DEL DÍA")
    _w("  " + "-" * 60)
    max_count = reporte['por_hora'].max()
    for hora, count in reporte['por_hora'].items():
        bar_len = max(1, int(count / max_count * 30))
        barra = '█' * bar_len
        _w(f"  {hora:>2d}:00 │ {barra} {count:>8,}")
    _w("")

    # ---- Distribución por día de la semana ----
    _w("  📅 DISTRIBUCIÓN POR DÍA DE LA SEMANA")
    _w("  " + "-" * 60)
    nombres_dia = {
        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado',
        'Sunday': 'Domingo'
    }
    for dia, count in reporte['por_dia_semana'].items():
        pct = count / total * 100
        nombre_es = nombres_dia.get(dia, dia)
        bar_len = max(1, int(count / reporte['por_dia_semana'].max() * 30))
        barra = '█' * bar_len
        _w(f"  {nombre_es:<10s} │ {barra} {count:>8,} ({pct:5.1f}%)")
    _w("")

    # ---- Hora y día más activos ----
    h, c = reporte['hora_mas_activa']
    _w(f"  ▶ Hora con más ataques: {h:>2d}:00  —  {c:,} ataques")
    d, c = reporte['dia_mas_activo']
    nombre_es = nombres_dia.get(d, d)
    _w(f"  ▶ Día con más ataques:  {nombre_es}  —  {c:,} ataques")
    _w("")

    # ---- Top 10 ventanas de 5 min ----
    _w("  ⚡ TOP 10 VENTANAS (5 min) CON MÁS ATAQUES SIMULTÁNEOS")
    _w("  " + "-" * 60)
    _w(f"  {'#':>3s}  {'Ventana':<35s}  {'Ataques':>10s}")
    _w(f"  {'-'*3:>3s}  {'-'*35:>35s}  {'-'*10:>10s}")
    for i, (ventana, count) in enumerate(
        reporte['top10_ventanas_5min'].items(), 1
    ):
        _w(f"  {i:>3d}  {ventana:<35s}  {count:>10,}")
    _w("")

    # ---- Top 10 ventanas de 30 min ----
    _w("  ⚡ TOP 10 VENTANAS (30 min) CON MÁS ATAQUES SIMULTÁNEOS")
    _w("  " + "-" * 60)
    _w(f"  {'#':>3s}  {'Ventana':<35s}  {'Ataques':>10s}")
    _w(f"  {'-'*3:>3s}  {'-'*35:>35s}  {'-'*10:>10s}")
    for i, (ventana, count) in enumerate(
        reporte['top10_ventanas_30min'].items(), 1
    ):
        _w(f"  {i:>3d}  {ventana:<35s}  {count:>10,}")
    _w("")

    # ---- Correlación hora vs label ----
    _w("  🔬 CORRELACIÓN: HORA × TIPO DE ATAQUE (LABEL)")
    _w("  " + "-" * 60)
    hvsl = reporte['hora_vs_label']
    labels = list(hvsl.columns)
    _w(f"  {'Hora':>5s}  " + "  ".join(f"{lbl:>10s}" for lbl in labels))
    _w(f"  {'-'*5:>5s}  " + "  ".join(f"{'-'*10:>10s}" for lbl in labels))
    for hora in sorted(hvsl.index):
        vals = "  ".join(f"{hvsl.loc[hora, lbl]:>10,}" for lbl in labels)
        _w(f"  {hora:>5d}  {vals}")
    _w("")

    _w("=" * 72)
    _w("  FIN DEL REPORTE")
    _w("=" * 72)

    return '\n'.join(lines)
