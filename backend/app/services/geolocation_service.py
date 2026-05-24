import pandas as pd
import geoip2.database
import os
import logging

logger = logging.getLogger(__name__)

def geolocate_dataset(input_csv: str, output_csv: str, city_db_path: str, asn_db_path: str) -> dict:
    """
    Fase 2: Enriquecimiento Espacial del Dataset
    Toma las direcciones IP de 'Src IP' y obtiene Latitud, Longitud, País, Ciudad y ASN.
    """
    if not os.path.exists(city_db_path) or not os.path.exists(asn_db_path):
        raise FileNotFoundError(f"Las bases de datos MaxMind no se encontraron en: {city_db_path} o {asn_db_path}. Por favor, descarga los archivos GeoLite2-City.mmdb y GeoLite2-ASN.mmdb y colócalos en la carpeta backend/data/db/")

    try:
        df = pd.read_csv(input_csv)
    except Exception as e:
        raise ValueError(f"Error al leer el dataset preparado: {str(e)}")

    if 'Src IP' not in df.columns:
        raise ValueError("El dataset no contiene la columna 'Src IP' necesaria para geolocalizar.")

    # Preparar nuevas columnas
    df['Latitude'] = None
    df['Longitude'] = None
    df['Country'] = None
    df['City'] = None
    df['ASN'] = None

    successful_geolocations = 0
    orphan_records = 0
    unique_countries = set()

    try:
        # Abrir los lectores de MaxMind
        with geoip2.database.Reader(city_db_path) as city_reader, geoip2.database.Reader(asn_db_path) as asn_reader:
            
            for index, row in df.iterrows():
                ip = row['Src IP']
                try:
                    # Datos de Ciudad/País/Coordenadas
                    city_response = city_reader.city(ip)
                    df.at[index, 'Latitude'] = city_response.location.latitude
                    df.at[index, 'Longitude'] = city_response.location.longitude
                    
                    country_name = city_response.country.name
                    df.at[index, 'Country'] = country_name
                    if country_name:
                        unique_countries.add(country_name)
                        
                    df.at[index, 'City'] = city_response.city.name
                    
                    # Datos de ASN
                    asn_response = asn_reader.asn(ip)
                    df.at[index, 'ASN'] = asn_response.autonomous_system_number
                    
                    successful_geolocations += 1
                except geoip2.errors.AddressNotFoundError:
                    orphan_records += 1
                except Exception as inner_e:
                    logger.warning(f"Error inesperado geolocalizando la IP {ip}: {inner_e}")
                    orphan_records += 1

    except Exception as e:
        raise RuntimeError(f"Error durante la lectura de la base de datos MaxMind: {str(e)}")

    # Guardar el dataset enriquecido
    # Podemos eliminar o dejar las filas huérfanas dependiendo del enfoque. 
    # Para la fase espacial, las IPs sin coordenadas no nos sirven en un KD-Tree, así que las filtramos.
    df_enriched = df.dropna(subset=['Latitude', 'Longitude'])
    final_count = len(df_enriched)
    
    df_enriched.to_csv(output_csv, index=False)

    return {
        "processed_records": len(df),
        "successful_geolocations": successful_geolocations,
        "orphan_records": orphan_records,
        "unique_countries": len(unique_countries),
        "final_enriched_count": final_count
    }
