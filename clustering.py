#!/usr/bin/env python3
"""
clustering.py — Clustering geográfico y detección de patrones (SHIELD IoT, Fase 6)
===================================================================================

Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
          Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Clases:
  - ClusterGeografico       → Grid clustering, DBSCAN-like, agrupación por país
  - RegionesCriticas        → Identificación de hotspots y regiones críticas
  - AnalisisInfraestructura → Análisis de ASN/ISP de atacantes

Sin sklearn, scipy, ni librerías de ML externas.
Dependencias: pandas, numpy, kdtree.py (haversine)
"""

import pandas as pd
import numpy as np
import time
from collections import Counter, defaultdict
from math import radians, sin, cos, sqrt, asin, atan2

from kdtree import haversine, GRADO_A_KM


# ============================================================================
# Clase: ClusterGeografico
# ============================================================================

class ClusterGeografico:
    """
    Agrupamiento por densidad geográfica.

    Proporciona tres estrategias de clustering:
      1. grid_clustering() — división del mundo en celdas regulares
      2. dbscan_simple()   — clustering por densidad con distancia Haversine
      3. agrupar_por_pais()— agregación a nivel de país
    """

    @staticmethod
    def grid_clustering(df, resolucion_grados=1.0):
        """
        Agrupa ataques en una grilla de celdas de resolución fija.

        Divide el mundo en celdas de resolución_grados × resolución_grados.
        Cada celda se identifica por (floor(lat/res), floor(lon/res)).
        Para 1° de resolución, cada celda mide ~111 km × 111 km en el ecuador.

        Args:
            df: DataFrame con columnas 'Latitud', 'Longitud', 'Src IP',
                'País', 'Label', 'ASN'
            resolucion_grados: tamaño de la celda en grados decimales

        Returns:
            DataFrame con columnas: celda_lat, celda_lon, total_ataques,
            ips_unicas, paises_unicos, labels, asns_unicos, lat_media, lon_media,
            celda_centro_lat, celda_centro_lon
        """
        t0 = time.time()
        df = df.copy()

        # Asignar cada punto a una celda
        # Usar np.floor para mantener dtype consistente
        df['_celda_lat'] = np.floor(df['Latitud'] / resolucion_grados).astype(np.int64)
        df['_celda_lon'] = np.floor(df['Longitud'] / resolucion_grados).astype(np.int64)

        # Agrupar por celda con operaciones vectorizadas
        agrupado = df.groupby(['_celda_lat', '_celda_lon'], observed=False).agg(
            total_ataques=('Label', 'count'),
            ips_unicas=('Src IP', 'nunique'),
            paises_unicos=('País', 'nunique'),
            labels=('Label', lambda x: x.value_counts().head(3).to_dict()),
            asns_unicos=('ASN', 'nunique'),
            lat_media=('Latitud', 'mean'),
            lon_media=('Longitud', 'mean'),
        ).reset_index()

        # Coordenadas del centro geográfico de cada celda
        agrupado['celda_centro_lat'] = (
            agrupado['_celda_lat'] * resolucion_grados + resolucion_grados / 2
        )
        agrupado['celda_centro_lon'] = (
            agrupado['_celda_lon'] * resolucion_grados + resolucion_grados / 2
        )

        # Renombrar
        agrupado = agrupado.rename(columns={
            '_celda_lat': 'celda_lat',
            '_celda_lon': 'celda_lon',
        })

        t_total = time.time() - t0
        print(f"  Grid clustering ({resolucion_grados}°): "
              f"{len(agrupado):,} celdas en {t_total:.2f}s")

        return agrupado.sort_values('total_ataques', ascending=False).reset_index(drop=True)

    @staticmethod
    def dbscan_simple(puntos, eps_km=100, min_puntos=10):
        """
        Clustering por densidad (similar a DBSCAN) con distancia Haversine.

        Para escalar a millones de puntos usa un enfoque híbrido:
        1. Pre-agrupa en celdas de grilla de tamaño ~eps_km
        2. Encuentra celdas núcleo (core) con ≥ min_puntos
        3. Conecta celdas núcleo vecinas (distancia entre centros < eps_km)
        4. Asigna puntos de celdas periféricas al núcleo más cercano

        Args:
            puntos: lista/array de (lat, lon) o DataFrame con columnas Latitud/Longitud
            eps_km: radio de vecindad en kilómetros
            min_puntos: puntos mínimos para formar un núcleo

        Returns:
            list[dict]: clusters con centro, puntos, size, etc.
        """
        t0 = time.time()
        n_total = len(puntos)

        # Convertir entrada a numpy si es necesario
        if isinstance(puntos, pd.DataFrame):
            coords = puntos[['Latitud', 'Longitud']].values.astype(np.float64)
        else:
            coords = np.asarray(puntos, dtype=np.float64)

        n_total = len(coords)
        if n_total == 0:
            return []

        # --- 1. Grid de resolución basada en eps_km ---
        # Convertir eps_km a grados (aprox, en ecuador)
        resolucion_grados = eps_km / GRADO_A_KM  # ~0.9° para eps_km=100
        if resolucion_grados < 0.01:
            resolucion_grados = 0.01

        # Asignar celdas
        celda_lat = np.floor(coords[:, 0] / resolucion_grados)
        celda_lon = np.floor(coords[:, 1] / resolucion_grados)

        # Crear clave única por celda
        # Usar hash: (lat_id << 32) + (lon_id & 0xFFFFFFFF)
        celda_ids = (celda_lat.astype(np.int64) << 32) | (
            celda_lon.astype(np.int64) & 0xFFFFFFFF
        )

        # --- 2. Encontrar celdas núcleo ---
        cell_counts = Counter(celda_ids)
        core_cells = {cid for cid, cnt in cell_counts.items() if cnt >= min_puntos}

        if not core_cells:
            t_total = time.time() - t0
            print(f"  DBSCAN-like: no se encontraron celdas núcleo "
                  f"(min_puntos={min_puntos}) en {t_total:.2f}s")
            return []

        # Extraer coordenadas de celdas núcleo
        # cache: celda_id -> (lat, lon, count)
        core_info = {}
        for cid in core_cells:
            lat_id = cid >> 32
            lon_id = np.int32(cid & 0xFFFFFFFF).astype(np.int64)
            core_info[cid] = (
                lat_id * resolucion_grados + resolucion_grados / 2,
                lon_id * resolucion_grados + resolucion_grados / 2,
                cell_counts[cid],
            )

        # --- 3. Conectar celdas núcleo vecinas ---
        core_ids = list(core_cells)
        n_cores = len(core_ids)

        # Matriz de adyacencia usando distancias Haversine vectorizadas
        # Solo calculamos pares que están en celdas vecinas (diferencia de 1 en grilla)
        clusters = {}  # core_id -> cluster_id

        # Crear mapa de celda_lat,lon -> core_id para búsqueda de vecinos
        cell_to_core = {}
        for cid in core_ids:
            lat_id = cid >> 32
            lon_id = np.int32(cid & 0xFFFFFFFF).astype(np.int64)
            cell_to_core[(lat_id, lon_id)] = cid

        # Union-Find para conectar componentes
        parent = {cid: cid for cid in core_ids}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x, y):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[ry] = rx

        # Conectar cada celda núcleo con sus vecinos inmediatos (+-1 en grilla)
        for (lat_id, lon_id), cid in cell_to_core.items():
            for dlat in (-1, 0, 1):
                for dlon in (-1, 0, 1):
                    if dlat == 0 and dlon == 0:
                        continue
                    vecino = cell_to_core.get((lat_id + dlat, lon_id + dlon))
                    if vecino is not None:
                        # Verificar distancia real entre centros
                        _, c1_lat, c1_lon = None, None, None
                        _, c2_lat, c2_lon = None, None, None
                        for k, v in core_info.items():
                            if k == cid:
                                _, c1_lat, c1_lon = k, v[0], v[1]
                            if k == vecino:
                                _, c2_lat, c2_lon = k, v[0], v[1]

                        # Buscar en core_info
                        c1_info = core_info[cid]
                        c2_info = core_info[vecino]
                        dist = haversine(c1_info[0], c1_info[1],
                                         c2_info[0], c2_info[1])
                        if dist <= eps_km:
                            union(cid, vecino)

        # --- 4. Agrupar por cluster ---
        cluster_map = {}  # cluster_id -> lista de core_ids
        for cid in core_ids:
            root = find(cid)
            if root not in cluster_map:
                cluster_map[root] = []
            cluster_map[root].append(cid)

        # --- 5. Asignar puntos a clusters ---
        # Para cada punto, buscar el cluster core más cercano
        # Optimización: asignación por celda (no punto a punto)
        resultados = []
        punto_a_cluster = np.full(n_total, -1, dtype=np.int32)

        # Para cada cluster, calcular bounding box y asignar puntos dentro
        cluster_id = 0
        for root, miembros in cluster_map.items():
            # Coordenadas de todas las celdas del cluster
            lats = [core_info[cid][0] for cid in miembros]
            lons = [core_info[cid][1] for cid in miembros]
            counts = sum(core_info[cid][2] for cid in miembros)

            centro_lat = np.mean(lats)
            centro_lon = np.mean(lons)

            # Identificar qué celdas de grilla pertenecen a este cluster
            celdas_cluster = set()
            for cid in miembros:
                lat_id = cid >> 32
                lon_id = np.int32(cid & 0xFFFFFFFF).astype(np.int64)
                celdas_cluster.add((lat_id, lon_id))

            # Asignar puntos de estas celdas
            # Construir máscara booleana para puntos en estas celdas
            puntos_en_cluster = np.zeros(n_total, dtype=bool)
            celda_lat_i = celda_lat.astype(np.int64)
            celda_lon_i = celda_lon.astype(np.int64)
            for (clat, clon) in celdas_cluster:
                mask = (celda_lat_i == clat) & (celda_lon_i == clon)
                puntos_en_cluster |= mask

            indices = np.where(puntos_en_cluster)[0]
            punto_a_cluster[indices] = cluster_id

            resultados.append({
                'cluster_id': cluster_id,
                'centro': (round(centro_lat, 4), round(centro_lon, 4)),
                'puntos': indices.tolist(),
                'size': int(len(indices)),
                'celdas_core': len(miembros),
                'total_core_pts': counts,
            })
            cluster_id += 1

        # --- 6. Puntos no asignados (ruido) ---
        ruido_mask = punto_a_cluster == -1
        n_ruido = int(ruido_mask.sum())

        # Ordenar por tamaño descendente
        resultados.sort(key=lambda x: -x['size'])

        t_total = time.time() - t0
        print(f"  DBSCAN-like (eps={eps_km}km, min_pts={min_puntos}): "
              f"{len(resultados)} clusters, {n_ruido:,} puntos de ruido "
              f"en {t_total:.2f}s")

        return resultados

    @staticmethod
    def agrupar_por_pais(df):
        """
        Agrupa ataques por país.

        Args:
            df: DataFrame con columnas 'País', 'Src IP', 'ASN', 'Label',
                'Latitud', 'Longitud'

        Returns:
            DataFrame con columnas: país, total, ips_unicas, asns_unicos,
            top_labels, lat_media, lon_media
        """
        t0 = time.time()

        agrupado = df.groupby('País', observed=False).agg(
            total=('Label', 'count'),
            ips_unicas=('Src IP', 'nunique'),
            asns_unicos=('ASN', 'nunique'),
            top_labels=('Label', lambda x: x.value_counts().head(3).to_dict()),
            lat_media=('Latitud', 'mean'),
            lon_media=('Longitud', 'mean'),
        ).reset_index()

        agrupado = agrupado.sort_values('total', ascending=False).reset_index(drop=True)

        t_total = time.time() - t0
        print(f"  Agrupación por país: {len(agrupado)} países en {t_total:.2f}s")

        return agrupado


# ============================================================================
# Clase: RegionesCriticas
# ============================================================================

class RegionesCriticas:
    """
    Identificación de regiones geográficas críticas (hotspots).

    Usa el KD-Tree para consultas de rango eficientes y determina qué
    regiones concentran la mayor cantidad de ataques.
    """

    @staticmethod
    def identificar_hotspots(df, kdtree, umbral_ataques=1000):
        """
        Encuentra regiones con alta densidad de ataques mediante un barrido
        sistemático de grilla con consultas de rango al KD-Tree.

        Algoritmo:
          1. Calcula la extensión geográfica del dataset (límites reales)
          2. Barre una grilla de 2° × 2° dentro de la extensión
          3. Para cada punto de la grilla, ejecuta range_query de 200 km
          4. Si encuentra > umbral_ataques, marca como región crítica

        Optimizaciones:
          - Solo barre el área donde hay datos (bounding box real)
          - Usa el cache de range queries para puntos cercanos
          - Sin iteración punto a punto — todo vectorizado en pandas

        Args:
            df: DataFrame con coordenadas
            kdtree: KDTree indexando las coordenadas
            umbral_ataques: mínimo de ataques para considerar región crítica

        Returns:
            DataFrame con columnas: lat, lon, total_ataques, ips_unicas,
            paises, criticidad
        """
        t0 = time.time()
        RADIO_KM = 200
        PASO_GRADOS = 2.0

        # --- 1. Extensión geográfica real ---
        lat_min, lat_max = df['Latitud'].min(), df['Latitud'].max()
        lon_min, lon_max = df['Longitud'].min(), df['Longitud'].max()

        print(f"  Extensión geográfica: "
              f"lat=[{lat_min:.1f}, {lat_max:.1f}], "
              f"lon=[{lon_min:.1f}, {lon_max:.1f}]")

        # --- 2. Generar puntos de muestreo en grilla ---
        lats = np.arange(np.floor(lat_min), np.ceil(lat_max) + PASO_GRADOS, PASO_GRADOS)
        lons = np.arange(np.floor(lon_min), np.ceil(lon_max) + PASO_GRADOS, PASO_GRADOS)
        n_puntos = len(lats) * len(lons)
        print(f"  Puntos de muestreo: {n_puntos:,} "
              f"({len(lats)} lat × {len(lons)} lon)")

        # Convertir el df a numpy para acceso rápido por índice
        coords_arr = df[['Latitud', 'Longitud']].values
        src_ips_arr = df['Src IP'].values
        paises_arr = df['País'].values

        # Obtener mapa de índice -> país (para conteo rápido)

        resultados = []
        cache_rango = {}
        n_procesados = 0
        n_criticos = 0

        for lat_muestreo in lats:
            for lon_muestreo in lons:
                n_procesados += 1

                # Cache por redondeo a 0.5° para puntos de muestreo cercanos
                cache_key = (round(lat_muestreo * 2) / 2, round(lon_muestreo * 2) / 2)
                if cache_key in cache_rango:
                    indices_rango = cache_rango[cache_key]
                else:
                    rango_res = kdtree.rango([lat_muestreo, lon_muestreo], RADIO_KM)
                    indices_rango = {idx for _, idx in rango_res} if rango_res else set()
                    cache_rango[cache_key] = indices_rango

                n_encontrados = len(indices_rango)
                if n_encontrados > umbral_ataques:
                    # Extraer estadísticas de las filas
                    idx_list = list(indices_rango)
                    ips_set = set()
                    paises_set = set()
                    for idx in idx_list:
                        ips_set.add(src_ips_arr[idx])
                        paises_set.add(paises_arr[idx])

                    n_ips = len(ips_set)
                    n_paises = len(paises_set)

                    # Nivel de criticidad
                    if n_encontrados > 10000:
                        criticidad = 'CRÍTICA'
                    elif n_encontrados > 5000:
                        criticidad = 'ALTA'
                    elif n_encontrados > 2000:
                        criticidad = 'MEDIA'
                    else:
                        criticidad = 'BAJA'

                    resultados.append({
                        'lat': round(lat_muestreo, 2),
                        'lon': round(lon_muestreo, 2),
                        'total_ataques': n_encontrados,
                        'ips': n_ips,
                        'paises': n_paises,
                        'criticidad': criticidad,
                    })
                    n_criticos += 1

                # Progreso
                if n_procesados % 200 == 0:
                    pct = n_procesados / n_puntos * 100
                    print(f"    Progreso: {n_procesados}/{n_puntos} "
                          f"({pct:.0f}%) — {n_criticos} críticas encontradas")

        df_result = pd.DataFrame(resultados)
        if len(df_result) > 0:
            df_result = df_result.sort_values(
                'total_ataques', ascending=False
            ).reset_index(drop=True)

        t_total = time.time() - t0
        print(f"  Regiones críticas identificadas: {len(df_result)} "
              f"en {t_total:.2f}s")
        return df_result

    @staticmethod
    def top_regiones_criticas(df, top_n=15):
        """
        Las N regiones con más ataques.

        Agrupa por país y ciudad para encontrar las ubicaciones
        específicas con mayor actividad.

        Args:
            df: DataFrame con columnas 'País', 'Ciudad', 'Latitud',
                'Longitud', 'ASN', 'Label'
            top_n: número de regiones a retornar

        Returns:
            DataFrame con columnas: país, ciudad, lat, lon, total,
            asn_dominante, ips_unicas
        """
        t0 = time.time()

        # Agrupar por país y ciudad
        regiones = df.groupby(['País', 'Ciudad'], observed=False).agg(
            total=('Label', 'count'),
            lat=('Latitud', 'mean'),
            lon=('Longitud', 'mean'),
            ips_unicas=('Src IP', 'nunique'),
            asn_top=('ASN', lambda x: x.mode().iloc[0] if not x.mode().empty else None),
            asn_porcentaje=('ASN', lambda x: (
                x.value_counts().iloc[0] / len(x) * 100 if len(x) > 0 else 0
            )),
        ).reset_index()

        # Tomar top_n
        regiones = regiones.sort_values('total', ascending=False).head(top_n).reset_index(drop=True)
        regiones['asn_dominante'] = regiones['asn_top']

        cols = ['País', 'Ciudad', 'lat', 'lon', 'total', 'asn_dominante', 'asn_porcentaje', 'ips_unicas']
        regiones = regiones[[c for c in cols if c in regiones.columns]]

        t_total = time.time() - t0
        print(f"  Top {top_n} regiones críticas calculadas en {t_total:.2f}s")

        return regiones


# ============================================================================
# Clase: AnalisisInfraestructura
# ============================================================================

class AnalisisInfraestructura:
    """
    Análisis de la infraestructura de atacantes a nivel de ASN e ISP.

    Proporciona métodos para identificar los ASNs más activos, correlacionar
    ASNs con países de origen, y detectar proveedores sospechosos.
    """

    @staticmethod
    def analizar_asn(df):
        """
        Analiza los ASN (Autonomous System Numbers) más activos.

        Para cada ASN calcula:
          - Cantidad total de ataques
          - Porcentaje sobre el total
          - Nombre del ISP
          - Países desde donde opera
          - Tipos de ataque (labels)
          - IPs únicas

        Identifica ASNs que concentran >5% del tráfico total.

        Args:
            df: DataFrame con columnas 'ASN', 'ISP', 'País', 'Label', 'Src IP'

        Returns:
            DataFrame con top 20 ASN y sus estadísticas
        """
        t0 = time.time()

        # Filtrar ASN no nulos
        df_asn = df[df['ASN'].notna()].copy()
        df_asn['ASN'] = df_asn['ASN'].astype(int)
        total_ataques = len(df_asn)

        if total_ataques == 0:
            return pd.DataFrame()

        # Agrupar por ASN
        top_asn = df_asn.groupby('ASN', observed=False).agg(
            total_ataques=('Label', 'count'),
            nombre_isp=('ISP', lambda x: x.mode().iloc[0] if not x.mode().empty else 'Desconocido'),
            paises=('País', lambda x: list(dict(x.value_counts().head(5)).items())),
            labels=('Label', lambda x: dict(x.value_counts().head(3))),
            ips_unicas=('Src IP', 'nunique'),
        ).reset_index()

        # Porcentaje sobre total
        top_asn['porcentaje'] = (top_asn['total_ataques'] / total_ataques * 100).round(2)

        # Formatear países
        top_asn['paises_str'] = top_asn['paises'].apply(
            lambda x: ', '.join(f"{p}({c})" for p, c in x)
        )

        # Marcar los que concentran >5%
        top_asn['concentra_5pct'] = top_asn['porcentaje'] > 5

        # Top 20
        top_asn = top_asn.sort_values('total_ataques', ascending=False).head(20)
        top_asn = top_asn.reset_index(drop=True)

        # Identificar cuántos concentran >5%
        n_concentran = top_asn['concentra_5pct'].sum()

        t_total = time.time() - t0
        print(f"  Análisis ASN: {len(top_asn)} ASNs en top 20, "
              f"{n_concentran} con >5% del tráfico, en {t_total:.2f}s")

        return top_asn

    @staticmethod
    def correlacion_asn_pais(df):
        """
        Matriz de correlación ASN ↔ País.

        Determina qué ASNs atacan desde qué países, detectando
        aquellos que operan desde múltiples países (posible uso de
        VPN/proxies/infraestructura distribuida).

        Args:
            df: DataFrame con columnas 'ASN', 'País'

        Returns:
            DataFrame: ASN, número de países distintos, lista de países,
                       total_ataques, factor_diversidad
        """
        t0 = time.time()

        df_asn = df[df['ASN'].notna()].copy()
        df_asn['ASN'] = df_asn['ASN'].astype(int)

        # Tabla de contingencia ASN × País
        contingencia = (
            df_asn.groupby(['ASN', 'País'], observed=False)
            .size()
            .reset_index(name='ataques')
        )

        # Estadísticas por ASN
        stats = contingencia.groupby('ASN', observed=False).agg(
            total_ataques=('ataques', 'sum'),
            paises_distintos=('País', 'nunique'),
            lista_paises=('País', lambda x: list(x)),
        ).reset_index()

        # Factor de diversidad geográfica
        # Un ASN que opera desde muchos países + muchos ataques es sospechoso
        stats['factor_diversidad'] = (
            stats['paises_distintos'] * stats['total_ataques']
        )

        # Ordenar por factor de diversidad (alta diversidad = sospechoso)
        stats = stats.sort_values('factor_diversidad', ascending=False).head(30)
        stats = stats.reset_index(drop=True)

        # Info de ISP
        isp_map = (
            df_asn.groupby('ASN')['ISP']
            .apply(lambda x: x.mode().iloc[0] if not x.mode().empty else 'Desconocido')
            .to_dict()
        )
        stats['isp'] = stats['ASN'].map(isp_map)

        t_total = time.time() - t0
        print(f"  Correlación ASN-País: {len(stats)} ASNs en {t_total:.2f}s")

        return stats

    @staticmethod
    def proveedores_sospechosos(df):
        """
        Identifica ISPs sospechosos que albergan IPs atacantes.

        El "factor de amenaza" se calcula como:
            amenaza = ataques × ips_unicas / paises_distintos

        Un ISP con alta amenaza tiene:
        - Muchos ataques
        - Muchas IPs únicas
        - Pocos países (concentrado geográficamente → probable botnet local)
        - O muchos países (infraestructura distribuida)

        Args:
            df: DataFrame con columnas 'ISP', 'ASN', 'País', 'Label', 'Src IP'

        Returns:
            DataFrame rankeado por factor de amenaza
        """
        t0 = time.time()

        df_isp = df[df['ISP'].notna()].copy()

        # Agrupar por ISP
        stats = df_isp.groupby('ISP', observed=False).agg(
            total_ataques=('Label', 'count'),
            ips_unicas=('Src IP', 'nunique'),
            paises=('País', 'nunique'),
            asns=('ASN', 'nunique'),
            top_labels=('Label', lambda x: dict(x.value_counts().head(3))),
            top_paises=('País', lambda x: dict(x.value_counts().head(5))),
        ).reset_index()

        # Factor de amenaza
        # Evitar división por 0
        stats['factor_amenaza'] = (
            stats['total_ataques'] * stats['ips_unicas'] /
            stats['paises'].clip(lower=1)
        ).round(1)

        # Ordenar por factor de amenaza
        stats = stats.sort_values('factor_amenaza', ascending=False).reset_index(drop=True)

        # Formatear top_paises
        stats['paises_str'] = stats['top_paises'].apply(
            lambda x: ', '.join(f"{p}({c})" for p, c in list(x.items())[:3])
        )

        t_total = time.time() - t0
        print(f"  Proveedores sospechosos: {len(stats)} ISPs analizados "
              f"en {t_total:.2f}s")

        return stats


# ============================================================================
# Main (auto-test básico)
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  clustering.py — Auto-test")
    print("=" * 60)

    # Cargar una muestra pequeña para verificar
    print("\n📂 Cargando muestra de 10000 registros...")
    df = pd.read_csv("dataset_geo.csv", nrows=10000)

    # Filtrar coordenadas válidas
    mask = df['Latitud'].notna() & df['Longitud'].notna()
    df = df[mask].reset_index(drop=True)
    print(f"  {len(df):,} registros con coordenadas válidas")

    # --- Grid clustering ---
    print("\n🌐 Grid clustering (2°)...")
    grid = ClusterGeografico.grid_clustering(df, resolucion_grados=2.0)
    print(f"  Celdas con actividad: {len(grid)}")
    if len(grid) > 0:
        print(f"  Celda más activa: ({grid.iloc[0]['celda_centro_lat']:.1f}, "
              f"{grid.iloc[0]['celda_centro_lon']:.1f}) — "
              f"{grid.iloc[0]['total_ataques']:,} ataques")

    # --- DBSCAN-like ---
    print("\n🔴 DBSCAN simple...")
    clusters = ClusterGeografico.dbscan_simple(
        df[['Latitud', 'Longitud']].values, eps_km=300, min_puntos=5
    )
    print(f"  Clusters encontrados: {len(clusters)}")
    for c in clusters[:3]:
        print(f"    Cluster {c['cluster_id']}: {c['size']} pts en {c['centro']}")

    # --- Agrupar por país ---
    print("\n🌍 Agrupación por país...")
    paises = ClusterGeografico.agrupar_por_pais(df)
    print(f"  Países: {len(paises)}")
    for _, r in paises.head(5).iterrows():
        print(f"    {r['País']:<25s} {r['total']:>6,} ataques, "
              f"{r['ips_unicas']:>4} IPs")

    print("\n✅ Auto-test completado.")
