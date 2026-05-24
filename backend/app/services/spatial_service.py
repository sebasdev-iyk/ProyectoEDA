import math
import pandas as pd

class KDNode:
    """Nodo para la estructura del KD-Tree Espacial."""
    def __init__(self, point, data_record, left=None, right=None, axis=None):
        # point: (latitud, longitud)
        self.point = point
        # data_record: Diccionario con la fila del CSV (para devolver la data de la IP atacante)
        self.data_record = data_record
        self.left = left
        self.right = right
        self.axis = axis # 0 para latitud, 1 para longitud

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calcula la distancia en kilómetros entre dos puntos en la Tierra."""
    R = 6371.0 # Radio de la Tierra en km
    
    lat1_rad, lon1_rad = math.radians(lat1), math.radians(lon1)
    lat2_rad, lon2_rad = math.radians(lat2), math.radians(lon2)
    
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c

class SpatialKDTree:
    """Implementación desde cero de un KD-Tree optimizado para coordenadas geográficas."""
    def __init__(self):
        self.root = None
        self.size = 0
        
    def build_from_dataframe(self, df: pd.DataFrame):
        """Construye el árbol a partir del dataset geolocalizado (Fase 2)."""
        # Convertir el DataFrame a una lista de diccionarios para manipulación rápida en memoria
        records = df.to_dict('records')
        self.root = self._build_tree(records, depth=0)
        self.size = len(records)
        
    def _build_tree(self, records, depth):
        if not records:
            return None
            
        k = 2 # Dimensiones: latitud y longitud
        axis = depth % k
        
        # Ordenar por el eje actual (0: Latitud, 1: Longitud)
        # key_func extrae la coordenada adecuada de la fila
        if axis == 0:
            records.sort(key=lambda x: x['Latitude'])
        else:
            records.sort(key=lambda x: x['Longitude'])
            
        # Encontrar la mediana
        median_idx = len(records) // 2
        median_record = records[median_idx]
        median_point = (median_record['Latitude'], median_record['Longitude'])
        
        # Construcción recursiva
        return KDNode(
            point=median_point,
            data_record=median_record,
            left=self._build_tree(records[:median_idx], depth + 1),
            right=self._build_tree(records[median_idx + 1:], depth + 1),
            axis=axis
        )
        
    def search_radius(self, target_lat, target_lon, radius_km):
        """Busca todos los ataques dentro de un radio en km usando Pruning (Poda de ramas)."""
        results = []
        self._search_radius_recursive(self.root, target_lat, target_lon, radius_km, results)
        return results
        
    def _search_radius_recursive(self, node, target_lat, target_lon, radius_km, results):
        if node is None:
            return
            
        node_lat, node_lon = node.point
        
        # 1. Calcular distancia real exacta (Haversine)
        dist = haversine_distance(target_lat, target_lon, node_lat, node_lon)
        if dist <= radius_km:
            # Añadimos la distancia al registro para devolvérselo al frontend
            record_copy = node.data_record.copy()
            record_copy['distance_km'] = round(dist, 2)
            results.append(record_copy)
            
        # 2. Pruning (Poda Matemática del Árbol)
        # 1 grado de latitud ~= 111.32 km
        lat_bound = radius_km / 111.32
        
        # 1 grado de longitud depende de la latitud: 111.32 * cos(lat)
        # Prevenimos división por 0 en los polos
        cos_lat = math.cos(math.radians(target_lat))
        lon_bound = (radius_km / (111.32 * cos_lat)) if cos_lat > 0.01 else 360.0
        
        axis = node.axis
        
        # Si el eje es latitud
        if axis == 0:
            dist_axis = target_lat - node_lat
            bound = lat_bound
        # Si el eje es longitud
        else:
            dist_axis = target_lon - node_lon
            bound = lon_bound
            
        # Explorar el hijo izquierdo si el área objetivo solapa con el hiperplano izquierdo
        if dist_axis < bound:
            self._search_radius_recursive(node.left, target_lat, target_lon, radius_km, results)
            
        # Explorar el hijo derecho si el área objetivo solapa con el hiperplano derecho
        if dist_axis > -bound:
            self._search_radius_recursive(node.right, target_lat, target_lon, radius_km, results)

    def search_knn(self, target_lat, target_lon, k):
        """Búsqueda de los k vecinos más cercanos (k-NN) usando un Max-Heap."""
        import heapq
        
        # Heap para mantener los k elementos más cercanos. Guardaremos (-distancia, id_nodo, record)
        # Usamos distancia negativa porque heapq en Python es un Min-Heap por defecto.
        best_k = []
        
        def knn_recursive(node):
            if node is None:
                return
                
            node_lat, node_lon = node.point
            dist = haversine_distance(target_lat, target_lon, node_lat, node_lon)
            
            # Guardamos id(node) para evitar empates de distancia en heapq que causarían error al comparar diccionarios
            if len(best_k) < k:
                heapq.heappush(best_k, (-dist, id(node), node.data_record))
            else:
                if dist < -best_k[0][0]:
                    heapq.heappushpop(best_k, (-dist, id(node), node.data_record))
                    
            axis = node.axis
            
            # Para el pruning en k-NN, calculamos la distancia perpendicular al hiperplano (en km)
            if axis == 0:
                dist_hyperplane = haversine_distance(target_lat, target_lon, node_lat, target_lon)
                is_left_closer = target_lat < node_lat
            else:
                dist_hyperplane = haversine_distance(target_lat, target_lon, target_lat, node_lon)
                is_left_closer = target_lon < node_lon
                
            # Determinar qué hijo visitar primero (el más cercano al hiperplano)
            first = node.left if is_left_closer else node.right
            second = node.right if is_left_closer else node.left
            
            # Explorar el lado más prometedor
            knn_recursive(first)
            
            # Explorar el otro lado solo si la distancia al hiperplano es menor que el peor de nuestros k actuales
            # o si todavía no tenemos k elementos.
            if len(best_k) < k or dist_hyperplane < -best_k[0][0]:
                knn_recursive(second)

        knn_recursive(self.root)
        
        # Extraer los resultados, convertirlos a formato positivo y ordenarlos del más cercano al más lejano
        results = []
        for neg_dist, _, record in sorted(best_k, key=lambda x: -x[0]):
            rec = record.copy()
            rec['distance_km'] = round(-neg_dist, 2)
            results.append(rec)
            
        return results

    def identify_hotspots_grid(self, cell_size_degrees=5.0, top_n=10):
        """
        Identifica zonas densas (Hotspots) superponiendo un Grid File (Malla matemática).
        Divide el mundo en cuadrículas de cell_size_degrees y cuenta las ocurrencias.
        """
        from collections import defaultdict
        
        grid_counts = defaultdict(int)
        grid_sample_ips = defaultdict(list)
        grid_labels = defaultdict(list)
        
        def traverse(node):
            if node is None:
                return
            
            lat, lon = node.point
            # Calcular en qué celda de la cuadrícula cae esta coordenada
            grid_y = math.floor(lat / cell_size_degrees)
            grid_x = math.floor(lon / cell_size_degrees)
            cell_key = (grid_y, grid_x)
            
            grid_counts[cell_key] += 1
            
            # Guardar una pequeña muestra de IPs y labels para contexto
            if len(grid_sample_ips[cell_key]) < 3:
                grid_sample_ips[cell_key].append(node.data_record['Src IP'])
            grid_labels[cell_key].append(node.data_record['Label'])
            
            traverse(node.left)
            traverse(node.right)
            
        traverse(self.root)
        
        # Formatear los resultados
        hotspots = []
        for (gy, gx), count in grid_counts.items():
            # Calcular el centroide geográfico aproximado de la cuadrícula
            center_lat = (gy * cell_size_degrees) + (cell_size_degrees / 2)
            center_lon = (gx * cell_size_degrees) + (cell_size_degrees / 2)
            
            # Determinar el ataque predominante
            import statistics
            try:
                predominant_attack = statistics.mode(grid_labels[(gy, gx)])
            except:
                predominant_attack = grid_labels[(gy, gx)][0]
                
            hotspots.append({
                "grid_center_lat": round(center_lat, 2),
                "grid_center_lon": round(center_lon, 2),
                "attack_count": count,
                "sample_ips": grid_sample_ips[(gy, gx)],
                "predominant_attack": predominant_attack
            })
            
        # Ordenar por densidad y tomar los top_n
        hotspots.sort(key=lambda x: x['attack_count'], reverse=True)
        return hotspots[:top_n]

    def get_all_records(self):
        """Devuelve todos los registros almacenados en el árbol para procesamientos globales."""
        records = []
        def traverse(node):
            if node is None:
                return
            records.append(node.data_record)
            traverse(node.left)
            traverse(node.right)
        traverse(self.root)
        return records

# Instancia global en memoria (Singleton para la API)
global_kd_tree = SpatialKDTree()
