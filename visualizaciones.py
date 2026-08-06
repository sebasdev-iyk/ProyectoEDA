#!/usr/bin/env python3
"""
visualizaciones.py — Visualizaciones geográficas para SHIELD IoT (Fase 6)
===========================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
          Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Funciones de visualización con Plotly para representar clusters geográficos,
regiones críticas, distribución de ASN y líneas de tiempo.

Dependencias: pandas, plotly
Si plotly no está instalado, las funciones imprimen una advertencia.
"""

import pandas as pd
import numpy as np

# ── Import Plotly con fallback ──────────────────────────────────────────────
try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    PLOTLY_DISPONIBLE = True
except ImportError:
    PLOTLY_DISPONIBLE = False


def _verificar_plotly():
    """Verifica que Plotly esté disponible, imprime advertencia si no."""
    if not PLOTLY_DISPONIBLE:
        print("⚠️  Plotly no está instalado. Instálalo con: pip install plotly")
        return False
    return True


# ============================================================================
# 1. Mapa de clusters geográficos
# ============================================================================

def mapa_clusters(clusters_df, titulo="Clusters Geográficos de Ataques"):
    """
    Genera un scatter map mostrando los clusters geográficos.

    Cada punto representa una celda de grilla (del grid clustering) con
    tamaño proporcional a la cantidad de ataques y color por país.

    Args:
        clusters_df: DataFrame con columnas celda_centro_lat, celda_centro_lon,
                     total_ataques, paises_unicos, ips_unicas
        titulo: título del gráfico

    Returns:
        plotly.graph_objects.Figure o None si no hay plotly
    """
    if not _verificar_plotly():
        return None

    if clusters_df is None or len(clusters_df) == 0:
        print("  No hay datos para mapa_clusters")
        return None

    # Limitar a top 200 para visualización
    df_vis = clusters_df.head(200).copy()

    # Escalar tamaño
    max_ataques = df_vis['total_ataques'].max()
    sizes = np.clip(df_vis['total_ataques'] / max_ataques * 40, 5, 40)

    fig = go.Figure()

    fig.add_trace(go.Scattergeo(
        lon=df_vis['celda_centro_lon'],
        lat=df_vis['celda_centro_lat'],
        mode='markers',
        marker=dict(
            size=sizes,
            color=df_vis['total_ataques'],
            colorscale='Reds',
            showscale=True,
            colorbar=dict(title="Ataques"),
            line=dict(width=0.5, color='darkred'),
            opacity=0.7,
        ),
        text=(
            f"Celda: ({df_vis['celda_centro_lat'].round(1)}, "
            f"{df_vis['celda_centro_lon'].round(1)})<br>"
            f"Ataques: {df_vis['total_ataques']}<br>"
            f"IPs únicas: {df_vis['ips_unicas']}<br>"
            f"Países: {df_vis['paises_unicos']}"
        ),
        hoverinfo='text',
        name='Clusters',
    ))

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(240, 240, 240)',
            coastlinecolor='rgb(180, 180, 180)',
            showocean=True,
            oceancolor='rgb(220, 230, 245)',
            showcountries=True,
            countrycolor='rgb(180, 180, 180)',
            lataxis=dict(range=[-60, 85]),
        ),
        height=600,
        margin=dict(l=20, r=20, t=50, b=20),
    )

    return fig


# ============================================================================
# 2. Barras top ASN
# ============================================================================

def barras_top_asn(top_asn_df, titulo="Top 20 ASN por Actividad de Ataques"):
    """
    Gráfico de barras horizontales mostrando los top 20 ASN.

    Args:
        top_asn_df: DataFrame con columnas ASN, total_ataques, nombre_isp,
                    porcentaje, ips_unicas
        titulo: título del gráfico

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    if top_asn_df is None or len(top_asn_df) == 0:
        print("  No hay datos para barras_top_asn")
        return None

    df_vis = top_asn_df.head(20).copy()

    # Crear etiquetas: "ASN12345 - ISP Name"
    df_vis['etiqueta'] = df_vis.apply(
        lambda r: f"AS{r['ASN']}" + (
            f" - {r['nombre_isp']}" if pd.notna(r.get('nombre_isp'))
            else ""
        ),
        axis=1
    )

    fig = go.Figure()

    fig.add_trace(go.Bar(
        y=df_vis['etiqueta'][::-1],  # invertir para orden descendente
        x=df_vis['total_ataques'][::-1],
        orientation='h',
        marker=dict(
            color=df_vis['total_ataques'][::-1],
            colorscale='Reds',
            line=dict(width=0.5, color='darkred'),
        ),
        text=df_vis['total_ataques'][::-1].apply(lambda x: f"{x:,}"),
        textposition='outside',
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Ataques: %{x:,}<br>"
            "IPs únicas: %{customdata[0]:,}<br>"
            "Porcentaje: %{customdata[1]:.1f}%"
            "<extra></extra>"
        ),
        customdata=np.column_stack([
            df_vis['ips_unicas'][::-1],
            df_vis['porcentaje'][::-1],
        ]),
    ))

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        xaxis=dict(title="Cantidad de Ataques"),
        yaxis=dict(title=""),
        height=max(400, 20 * 25),
        margin=dict(l=20, r=60, t=50, b=20),
        plot_bgcolor='rgb(245, 245, 245)',
    )

    return fig


# ============================================================================
# 3. Heatmap mundial de densidad
# ============================================================================

def heatmap_mundial(df, titulo="Densidad Global de Ataques"):
    """
    Heatmap de densidad de ataques usando density_mapbox o Scattergeo.

    Args:
        df: DataFrame con columnas 'Latitud', 'Longitud'
        titulo: título del gráfico

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    if df is None or len(df) == 0:
        print("  No hay datos para heatmap_mundial")
        return None

    # Muestrear para rendimiento (máx 100k puntos en el scatter)
    n_sample = min(100000, len(df))
    if n_sample < len(df):
        df_sample = df.sample(n=n_sample, random_state=42)
    else:
        df_sample = df

    fig = go.Figure()

    fig.add_trace(go.Scattergeo(
        lon=df_sample['Longitud'],
        lat=df_sample['Latitud'],
        mode='markers',
        marker=dict(
            size=3,
            color='red',
            opacity=0.3,
            symbol='circle',
        ),
        name='Ataques',
        hoverinfo='none',
    ))

    # Agregar histograma 2D para densidad
    # Crear bins de 2°
    bins_lat = np.arange(-90, 91, 2)
    bins_lon = np.arange(-180, 181, 2)

    hist, _, _ = np.histogram2d(
        df_sample['Latitud'], df_sample['Longitud'],
        bins=[bins_lat, bins_lon]
    )

    # Centros de los bins
    lat_centers = (bins_lat[:-1] + bins_lat[1:]) / 2
    lon_centers = (bins_lon[:-1] + bins_lon[1:]) / 2
    lon_grid, lat_grid = np.meshgrid(lon_centers, lat_centers)

    fig.add_trace(go.Heatmap(
        z=hist,
        x=lon_centers,
        y=lat_centers,
        colorscale='Hot',
        opacity=0.6,
        showscale=True,
        colorbar=dict(title="Ataques"),
        name='Densidad',
        hovertemplate='Lat: %{y:.1f}<br>Lon: %{x:.1f}<br>Ataques: %{z}<extra></extra>',
    ))

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(240, 240, 240)',
            coastlinecolor='rgb(180, 180, 180)',
            showocean=True,
            oceancolor='rgb(220, 230, 245)',
            showcountries=True,
            countrycolor='rgb(180, 180, 180)',
            lataxis=dict(range=[-60, 85]),
        ),
        height=600,
        margin=dict(l=20, r=20, t=50, b=20),
    )

    return fig


# ============================================================================
# 4. Timeline de ataques
# ============================================================================

def timeline_ataques(df, titulo="Ataques por Hora", ventana_minutos=60):
    """
    Línea de tiempo con conteo de ataques por hora/día.

    Args:
        df: DataFrame con columna 'Timestamp'
        titulo: título del gráfico
        ventana_minutos: tamaño de ventana para agrupar (60 = por hora)

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    if df is None or len(df) == 0:
        print("  No hay datos para timeline_ataques")
        return None

    # Parsear timestamps
    ts = pd.to_datetime(df['Timestamp'])

    # Agrupar por ventana
    if ventana_minutos == 60:
        # Por hora
        df_temp = df.copy()
        df_temp['periodo'] = ts.dt.floor('h')
        timeline = (
            df_temp.groupby('periodo')
            .size()
            .reset_index(name='ataques')
            .sort_values('periodo')
        )
        x_label = 'Hora'
    elif ventana_minutos == 1440:
        # Por día
        df_temp = df.copy()
        df_temp['periodo'] = ts.dt.floor('D')
        timeline = (
            df_temp.groupby('periodo')
            .size()
            .reset_index(name='ataques')
            .sort_values('periodo')
        )
        x_label = 'Fecha'
    else:
        # Personalizado
        df_temp = df.copy()
        freq = f'{ventana_minutos}min'
        df_temp['periodo'] = ts.dt.floor(freq)
        timeline = (
            df_temp.groupby('periodo')
            .size()
            .reset_index(name='ataques')
            .sort_values('periodo')
        )
        x_label = f'Ventanas ({ventana_minutos} min)'

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=timeline['periodo'],
        y=timeline['ataques'],
        mode='lines+markers',
        line=dict(color='darkred', width=1.5),
        marker=dict(size=4, color='red'),
        fill='tozeroy',
        fillcolor='rgba(255, 0, 0, 0.05)',
        name='Ataques',
    ))

    # Línea de promedio
    media = timeline['ataques'].mean()
    fig.add_hline(
        y=media,
        line_dash='dash',
        line_color='gray',
        annotation_text=f'Promedio: {media:,.0f}',
    )

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        xaxis=dict(title=x_label),
        yaxis=dict(title="Ataques"),
        height=450,
        margin=dict(l=20, r=20, t=50, b=40),
        plot_bgcolor='rgb(245, 245, 245)',
        hovermode='x unified',
    )

    return fig


# ============================================================================
# 5. Mapa de regiones críticas
# ============================================================================

def mapa_regiones_criticas(regiones_df,
                           titulo="Regiones Críticas de Ataques"):
    """
    Scatter map con tamaño por criticidad de región.

    Args:
        regiones_df: DataFrame con columnas lat, lon, total_ataques,
                     criticidad, ips, paises
        titulo: título del gráfico

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    if regiones_df is None or len(regiones_df) == 0:
        print("  No hay datos para mapa_regiones_criticas")
        return None

    df_vis = regiones_df.copy()

    # Definir colores por criticidad
    color_map = {
        'CRÍTICA': 'darkred',
        'ALTA': 'red',
        'MEDIA': 'orange',
        'BAJA': 'yellow',
    }
    df_vis['color'] = df_vis['criticidad'].map(color_map).fillna('gray')

    # Tamaño proporcional
    max_ataques = df_vis['total_ataques'].max()
    sizes = np.clip(df_vis['total_ataques'] / max_ataques * 50, 10, 50)

    fig = go.Figure()

    for crit in ['CRÍTICA', 'ALTA', 'MEDIA', 'BAJA']:
        subset = df_vis[df_vis['criticidad'] == crit]
        if len(subset) == 0:
            continue

        fig.add_trace(go.Scattergeo(
            lon=subset['lon'],
            lat=subset['lat'],
            mode='markers',
            marker=dict(
                size=10,
                color=color_map.get(crit, 'gray'),
                symbol='circle',
                opacity=0.8,
                line=dict(width=1, color='black'),
            ),
            text=(
                f"({subset['lat'].round(1)}, {subset['lon'].round(1)})<br>"
                f"Ataques: {subset['total_ataques']}<br>"
                f"IPs: {subset['ips']}<br>"
                f"Países: {subset['paises']}<br>"
                f"Criticidad: {crit}"
            ),
            hoverinfo='text',
            name=crit,
        ))

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(240, 240, 240)',
            coastlinecolor='rgb(180, 180, 180)',
            showocean=True,
            oceancolor='rgb(220, 230, 245)',
            showcountries=True,
            countrycolor='rgb(180, 180, 180)',
            lataxis=dict(range=[-60, 85]),
        ),
        height=600,
        margin=dict(l=20, r=20, t=50, b=20),
    )

    return fig


# ============================================================================
# 6. Histograma de distribución por país
# ============================================================================

def barras_paises(paises_df, titulo="Top Países por Ataques", top_n=15):
    """
    Gráfico de barras de los países con más ataques.

    Args:
        paises_df: DataFrame con columnas país, total, ips_unicas
        titulo: título del gráfico
        top_n: número de países a mostrar

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    if paises_df is None or len(paises_df) == 0:
        print("  No hay datos para barras_paises")
        return None

    df_vis = paises_df.head(top_n).copy()

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=df_vis['País'],
        y=df_vis['total'],
        marker=dict(
            color=df_vis['total'],
            colorscale='Viridis',
            line=dict(width=0.5, color='darkgreen'),
        ),
        text=df_vis['total'].apply(lambda x: f"{x:,}"),
        textposition='outside',
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Ataques: %{y:,}<br>"
            "IPs únicas: %{customdata[0]:,}<br>"
            "ASNs: %{customdata[1]}"
            "<extra></extra>"
        ),
        customdata=np.column_stack([
            df_vis.get('ips_unicas', [0]*len(df_vis)),
            df_vis.get('asns_unicos', [0]*len(df_vis)),
        ]),
    ))

    fig.update_layout(
        title=dict(text=titulo, x=0.5, font=dict(size=16)),
        xaxis=dict(title="País", tickangle=-45),
        yaxis=dict(title="Ataques"),
        height=450,
        margin=dict(l=20, r=20, t=50, b=100),
        plot_bgcolor='rgb(245, 245, 245)',
    )

    return fig


# ============================================================================
# 7. Panel combinado (dashboard compacto)
# ============================================================================

def dashboard_combinado(grid_df, top_asn_df, paises_df, regiones_df,
                        timeline_df):
    """
    Crea un dashboard con múltiples visualizaciones en una sola figura.

    Args:
        grid_df: DataFrame de grid clustering
        top_asn_df: DataFrame de top ASN
        paises_df: DataFrame de agrupación por país
        regiones_df: DataFrame de regiones críticas
        timeline_df: DataFrame original con 'Timestamp'

    Returns:
        plotly.graph_objects.Figure o None
    """
    if not _verificar_plotly():
        return None

    # Crear subplots: 2 filas × 3 columnas
    fig = make_subplots(
        rows=2, cols=3,
        specs=[
            [{"type": "geo", "colspan": 2}, None, {"type": "bar"}],
            [{"type": "bar"}, {"type": "bar"}, {"type": "bar"}],
        ],
        subplot_titles=(
            "Mapa de Clusters", "",
            "Top ASN",
            "Top Países",
            "Regiones Críticas",
            "Línea de Tiempo",
        ),
        vertical_spacing=0.1,
        horizontal_spacing=0.05,
    )

    # --- Panel 1: Mapa de clusters (colspan=2) ---
    if grid_df is not None and len(grid_df) > 0:
        df_vis = grid_df.head(150)
        fig.add_trace(
            go.Scattergeo(
                lon=df_vis['celda_centro_lon'],
                lat=df_vis['celda_centro_lat'],
                mode='markers',
                marker=dict(
                    size=df_vis['total_ataques'] / df_vis['total_ataques'].max() * 30 + 3,
                    color=df_vis['total_ataques'],
                    colorscale='Reds',
                    opacity=0.7,
                ),
                text=df_vis['total_ataques'],
                name='Clusters',
            ),
            row=1, col=1,
        )

    # --- Panel 2: Top ASN ---
    if top_asn_df is not None and len(top_asn_df) > 0:
        df_asn = top_asn_df.head(10)
        fig.add_trace(
            go.Bar(
                y=df_asn['ASN'].astype(str),
                x=df_asn['total_ataques'],
                orientation='h',
                marker_color='crimson',
                name='ASN',
            ),
            row=1, col=3,
        )

    # --- Panel 3: Top Países ---
    if paises_df is not None and len(paises_df) > 0:
        df_p = paises_df.head(10)
        fig.add_trace(
            go.Bar(
                x=df_p['País'],
                y=df_p['total'],
                marker_color='teal',
                name='Países',
            ),
            row=2, col=1,
        )

    # --- Panel 4: Regiones críticas ---
    if regiones_df is not None and len(regiones_df) > 0:
        df_r = regiones_df.head(10)
        fig.add_trace(
            go.Bar(
                y=df_r['total_ataques'],
                x=df_r.index,
                marker_color='orange',
                name='Regiones',
            ),
            row=2, col=2,
        )

    # --- Panel 5: Timeline ---
    if timeline_df is not None and len(timeline_df) > 0:
        ts = pd.to_datetime(timeline_df['Timestamp'])
        timeline = (
            timeline_df.groupby(ts.dt.floor('h'))
            .size()
            .reset_index(name='ataques')
        )
        fig.add_trace(
            go.Scatter(
                x=timeline.iloc[:, 0],
                y=timeline['ataques'],
                mode='lines',
                line=dict(color='navy', width=1),
                name='Timeline',
            ),
            row=2, col=3,
        )

    fig.update_layout(
        title=dict(text="SHIELD IoT — Dashboard de Clustering", x=0.5),
        height=800,
        showlegend=False,
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(235, 235, 235)',
        ),
    )

    return fig


# ============================================================================
# Función helper para guardar figuras
# ============================================================================

def guardar_figura(fig, nombre_archivo, formato='html'):
    """
    Guarda una figura de Plotly a archivo.

    Args:
        fig: plotly.graph_objects.Figure
        nombre_archivo: nombre del archivo (sin extensión)
        formato: 'html' (interactivo) o 'png' (estático)
    """
    if fig is None:
        print(f"  No se puede guardar: figura es None")
        return

    if formato == 'html':
        fig.write_html(f"{nombre_archivo}.html")
        print(f"  ✓ Figura guardada: {nombre_archivo}.html")
    elif formato == 'png':
        try:
            fig.write_image(f"{nombre_archivo}.png")
            print(f"  ✓ Figura guardada: {nombre_archivo}.png")
        except Exception as e:
            print(f"  ⚠️  No se pudo guardar PNG: {e}")
            print(f"     Instala kaleido: pip install -U kaleido")
    else:
        print(f"  Formato no soportado: {formato}")
