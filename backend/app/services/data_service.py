import pandas as pd
import ipaddress
import warnings

warnings.filterwarnings('ignore', category=pd.errors.DtypeWarning)

def is_public_ip(ip_str):
    try:
        if pd.isna(ip_str): return False
        ip = ipaddress.ip_address(str(ip_str).strip())
        return ip.is_global
    except ValueError:
        return False

def process_raw_dataset(input_path: str, output_path: str) -> dict:
    """
    Realiza la Fase 1: Limpieza y preparación del dataset.
    Retorna un diccionario con las estadísticas del proceso.
    """
    try:
        # Intentar leer con engine de python si hay problemas de parser, o low_memory=False
        df = pd.read_csv(input_path, low_memory=False, encoding='utf-8', on_bad_lines='skip')
    except Exception as e:
        # Intentar con otro encoding
        df = pd.read_csv(input_path, low_memory=False, encoding='latin1', on_bad_lines='skip')
        
    # Limpiar nombres de columnas (espacios extras)
    df.columns = df.columns.str.strip()
    
    # Crear un diccionario con las columnas del df en minúsculas para búsqueda fácil
    df_cols_lower = {col.lower().strip(): col for col in df.columns}
    
    # Mapear posibles nombres de columnas a los requeridos (todo en minúscula para comparar)
    column_mapping = {
        'Src IP': ['src ip', 'source ip', 'src_ip', 'sourceip'],
        'Dst IP': ['dst ip', 'destination ip', 'dst_ip', 'destinationip'],
        'Timestamp': ['timestamp', 'time', 'date'],
        'Protocol': ['protocol'],
        'Flow Duration': ['flow duration', 'flow_duration', 'duration'],
        'Label': ['label', 'class']
    }
    
    columns_to_keep = []
    missing_cols = []
    
    for required_col, possible_names in column_mapping.items():
        found = False
        for name in possible_names:
            if name in df_cols_lower:
                actual_col_name = df_cols_lower[name]
                columns_to_keep.append(actual_col_name)
                # Renombrar para estandarizar en el DataFrame
                df.rename(columns={actual_col_name: required_col}, inplace=True)
                found = True
                break
        if not found:
            missing_cols.append(required_col)
            
    if missing_cols:
        raise ValueError(f"No se pudieron encontrar las columnas requeridas (o sus equivalentes): {missing_cols}. Columnas detectadas: {list(df.columns)}")
        
    # Ahora usamos los nombres estandarizados
    std_columns = list(column_mapping.keys())
    initial_total = len(df)
    
    # 1. Filtro de columnas
    df_cleaned = df[std_columns].copy()
    
    # 2. Eliminar Nulos
    len_before = len(df_cleaned)
    df_cleaned.dropna(inplace=True)
    nulls_removed = len_before - len(df_cleaned)
    
    # 3. Eliminar Duplicados
    len_before = len(df_cleaned)
    df_cleaned.drop_duplicates(inplace=True)
    duplicates_removed = len_before - len(df_cleaned)
    
    # 4. Filtrar IPs públicas en Src IP
    len_before = len(df_cleaned)
    df_cleaned['is_public'] = df_cleaned['Src IP'].apply(is_public_ip)
    df_cleaned = df_cleaned[df_cleaned['is_public']]
    df_cleaned.drop(columns=['is_public'], inplace=True)
    local_ips_removed = len_before - len(df_cleaned)
    
    # 5. Normalizar Timestamps
    len_before = len(df_cleaned)
    df_cleaned['Timestamp'] = pd.to_datetime(df_cleaned['Timestamp'], errors='coerce')
    df_cleaned.dropna(subset=['Timestamp'], inplace=True)
    # Formatear explícitamente a 24 horas (YYYY-MM-DD HH:MM:SS)
    df_cleaned['Timestamp'] = df_cleaned['Timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
    invalid_dates_removed = len_before - len(df_cleaned)
    
    final_total = len(df_cleaned)
    
    # Guardar a disco
    df_cleaned.to_csv(output_path, index=False)
    
    return {
        "initial_total": initial_total,
        "nulls_removed": nulls_removed,
        "duplicates_removed": duplicates_removed,
        "local_ips_removed": local_ips_removed,
        "invalid_dates_removed": invalid_dates_removed,
        "final_total": final_total
    }
