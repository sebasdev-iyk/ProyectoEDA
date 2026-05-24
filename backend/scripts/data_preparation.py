import pandas as pd
import ipaddress
import os
import sys
import warnings

# Ignorar advertencias de DtypeWarning por columnas mixtas al leer CSV grandes
warnings.filterwarnings('ignore', category=pd.errors.DtypeWarning)

def is_public_ip(ip_str):
    """Verifica si una IP es pública y geolocalizable."""
    try:
        ip = ipaddress.ip_address(ip_str)
        # Retorna True si la IP no es privada, ni de loopback, ni multicast, ni link-local
        return ip.is_global
    except ValueError:
        return False

def clean_dataset(input_path, output_path):
    print(f"\n[+] Cargando dataset desde: {input_path}...")
    try:
        # Cargar CSV
        df = pd.read_csv(input_path)
    except Exception as e:
        print(f"[-] Error al leer el archivo: {e}")
        return None

    # Normalizar nombres de columnas eliminando espacios en blanco extra al inicio/final
    df.columns = df.columns.str.strip()

    # Columnas críticas especificadas en el plan
    columns_to_keep = ['Src IP', 'Dst IP', 'Timestamp', 'Protocol', 'Flow Duration', 'Label']
    
    # Validar si existen todas las columnas necesarias
    missing_cols = [col for col in columns_to_keep if col not in df.columns]
    if missing_cols:
        print(f"[-] Error: Faltan las siguientes columnas requeridas en el dataset: {missing_cols}")
        print("[-] Columnas detectadas:", df.columns.tolist())
        return None

    print(f"[+] Dataset cargado con {len(df)} registros. Iniciando Fase 1: Limpieza...")

    # 1. Selección y extracción de columnas críticas
    df_cleaned = df[columns_to_keep].copy()

    # 2. Eliminación de registros nulos
    initial_len = len(df_cleaned)
    df_cleaned.dropna(inplace=True)
    nulos_eliminados = initial_len - len(df_cleaned)
    print(f"[+] Se eliminaron {nulos_eliminados} registros nulos.")

    # 3. Eliminación de filas duplicadas
    initial_len = len(df_cleaned)
    df_cleaned.drop_duplicates(inplace=True)
    duplicados_eliminados = initial_len - len(df_cleaned)
    print(f"[+] Se eliminaron {duplicados_eliminados} registros duplicados.")

    # 4. Auditoría Global de Direcciones IP (Filtrar IPs locales/laboratorio en 'Src IP')
    print("[+] Validando y aislando IPs públicas geolocalizables en 'Src IP'...")
    initial_len = len(df_cleaned)
    # Aplicar la función de validación
    df_cleaned['is_public'] = df_cleaned['Src IP'].apply(is_public_ip)
    df_cleaned = df_cleaned[df_cleaned['is_public']]
    df_cleaned.drop(columns=['is_public'], inplace=True)
    ips_invalidas_eliminadas = initial_len - len(df_cleaned)
    print(f"[+] Se descartaron {ips_invalidas_eliminadas} registros con IPs locales o de laboratorio.")

    # 5. Normalización de marcas de tiempo (Timestamps)
    print("[+] Normalizando marcas de tiempo (Timestamp)...")
    # Convertir a datetime, forzando nulos (NaT) si hay errores de formato
    df_cleaned['Timestamp'] = pd.to_datetime(df_cleaned['Timestamp'], errors='coerce')
    
    # Eliminar posibles fechas que no se pudieron parsear
    initial_len = len(df_cleaned)
    df_cleaned.dropna(subset=['Timestamp'], inplace=True)
    fechas_invalidas = initial_len - len(df_cleaned)
    if fechas_invalidas > 0:
         print(f"[+] Se eliminaron {fechas_invalidas} registros con formato de fecha inválido.")

    # Formatear la fecha a un string estandarizado (ISO 8601 opcional, o dejar como string)
    # Aquí lo dejamos como datetime object que al guardar a CSV se formateará estándar.

    print(f"\n[+] Fase 1 Completada. Registros finales válidos (Dataset Refinado): {len(df_cleaned)}")
    
    # Guardar archivo limpio
    try:
        # Asegurar que el directorio de salida existe
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        df_cleaned.to_csv(output_path, index=False)
        print(f"[+] Dataset limpio guardado exitosamente en: {output_path}")
        return df_cleaned
    except Exception as e:
         print(f"[-] Error al intentar guardar el archivo limpio: {e}")
         return None

def main():
    print("="*70)
    print("   SHIELD IoT - Motor de Análisis Espacio-Temporal")
    print("   Fase 1: Análisis y Preparación del Dataset")
    print("="*70)
    print("\nOpciones de Inicio:")
    print("1. Cargar archivo crudo (Raw) para auditar y limpiar (Realizar Fase 1)")
    print("2. Cargar archivo ya limpio y pasar directo a la siguiente fase")
    
    opcion = input("\nSeleccione una opción (1 o 2): ").strip()
    
    if opcion == '1':
        input_path = input("\n[>] Ingrese la ruta del archivo CSV crudo (ej. data/raw/dataset.csv): ").strip()
        # Limpiar comillas si el usuario arrastra el archivo a la consola
        input_path = input_path.strip('\"\'')
        
        if not os.path.exists(input_path):
            print(f"[-] Error: No se encontró el archivo en la ruta '{input_path}'.")
            sys.exit(1)
            
        output_path = input("[>] Ingrese la ruta de destino para el archivo limpio (ej. data/processed/cleaned.csv): ").strip()
        output_path = output_path.strip('\"\'')
        
        df = clean_dataset(input_path, output_path)
        if df is not None:
             print("\n[INFO] El programa tiene los datos limpios en memoria y está listo para pasar a la FASE 2.")
             # TODO: Invocar Fase 2 (Geolocalización)
             
    elif opcion == '2':
        input_path = input("\n[>] Ingrese la ruta del archivo CSV YA LIMPIO (ej. data/processed/cleaned.csv): ").strip()
        input_path = input_path.strip('\"\'')
        
        if not os.path.exists(input_path):
            print(f"[-] Error: No se encontró el archivo en la ruta '{input_path}'.")
            sys.exit(1)
            
        print(f"\n[+] Cargando dataset limpio directamente desde: {input_path}...")
        try:
             df = pd.read_csv(input_path)
             print(f"[+] Dataset cargado exitosamente. {len(df)} registros listos.")
             print("\n[INFO] Pasando directamente a la FASE 2...")
             # TODO: Invocar Fase 2 (Geolocalización)
        except Exception as e:
             print(f"[-] Error al cargar el dataset: {e}")
             sys.exit(1)
    else:
        print("[-] Opción inválida. El programa terminará.")
        sys.exit(1)

if __name__ == "__main__":
    main()
