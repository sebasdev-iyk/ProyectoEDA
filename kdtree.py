#!/usr/bin/env python3
"""
kdtree.py — KD-Tree para indexación espacial geográfica (SHIELD IoT)
=====================================================================
Proyecto: SHIELD (Spatial Hybrid Indexing for Enhanced Lateral Detection)
           Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT

Implementación desde CERO de un KD-Tree para búsqueda geográfica
con distancia **Haversine** (NO euclídea).

Estructura:
  NodoKD      → nodo del árbol con punto (lat, lon, idx), eje y subárboles
  KDTree      → árbol completo con construcción recursiva y consultas
  haversine() → función de distancia ortodrómica en kilómetros

Construcción:
  - Selección de mediana en cada nivel (árbol balanceado)
  - Eje alternado: profundidad par → latitud, impar → longitud
  - O(n log² n) construcción, altura esperada O(log n)

Consultas:
  - knn(punto, k)  → k vecinos más cercanos con distancia Haversine + poda
  - rango(punto, r) → búsqueda por radio geográfico en kilómetros
  - buscar(punto)   → búsqueda exacta

Para ~1.6M puntos:
  - Altura balanceada ≈ 21 niveles
  - Construcción: ~5-15 segundos
  - KNN query (k=10): ~1-10 ms
  - Range query: depende del radio y distribución

Dependencias: numpy (solamente)
"""

import numpy as np
import sys
from math import radians, sin, cos, sqrt, asin, atan2
import heapq
import time

# ============================================================================
# Configuración de recursión
# ============================================================================
# El KD-Tree con 1.6M puntos puede tener hasta ~1.6M de profundidad en el
# peor caso (puntos colineales), pero en la práctica será ~21 niveles
# gracias a la selección de mediana.
MAX_RECURSION = 5_000_000
sys.setrecursionlimit(MAX_RECURSION)

# Conversion factor: 1 grado de latitud ≈ 111.32 km
GRADO_A_KM = 111.32


# ============================================================================
# Distancia Haversine
# ============================================================================

def haversine(lat1, lon1, lat2, lon2):
    """
    Calcula la distancia ortodrómica (Haversine) entre dos puntos.

    La fórmula de Haversine calcula la distancia de círculo máximo entre
    dos puntos en una esfera (la Tierra) a partir de sus latitudes y
    longitudes.

    Parámetros:
        lat1, lon1: coordenadas del punto 1 (grados decimales)
        lat2, lon2: coordenadas del punto 2 (grados decimales)

    Retorna:
        float: distancia en kilómetros

    Fórmula:
        a = sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2)
        c = 2 · atan2(√a, √(1-a))
        d = R · c

    donde φ=latitud, λ=longitud, R=6371 km.
    """
    R = 6371.0  # Radio medio de la Tierra en kilómetros

    # Convertir grados decimales a radianes
    φ1 = radians(lat1)
    φ2 = radians(lat2)
    Δφ = radians(lat2 - lat1)
    Δλ = radians(lon2 - lon1)

    # Haversine
    sin2_Δφ2 = sin(Δφ / 2) ** 2
    sin2_Δλ2 = sin(Δλ / 2) ** 2
    a = sin2_Δφ2 + cos(φ1) * cos(φ2) * sin2_Δλ2

    # Clampear por seguridad numérica (evitar errores de redondeo)
    a = max(0.0, min(1.0, a))

    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c


def distancia_angular_a_km(delta_grados, latitud_media):
    """
    Convierte una distancia angular (en grados) a kilómetros,
    considerando la latitud para la corrección de longitud.

    Para latitud: 1° ≈ 111.32 km (constante)
    Para longitud: 1° ≈ 111.32 × cos(latitud) km

    Parámetros:
        delta_grados: diferencia angular en grados
        latitud_media: latitud media entre los dos puntos

    Retorna:
        float: distancia aproximada en kilómetros
    """
    cos_lat = max(cos(radians(latitud_media)), 0.01)  # evitar división por 0
    return abs(delta_grados) * GRADO_A_KM * cos_lat


# ============================================================================
# Nodo del KD-Tree
# ============================================================================

class NodoKD:
    """
    Nodo del KD-Tree.

    Almacena la referencia a un punto y los subárboles izquierdo y derecho.

    Atributos:
        idx:       índice del punto en el arreglo `puntos` del árbol
        eje:       eje de partición (0 = latitud, 1 = longitud)
        izquierdo: subárbol izquierdo (puntos con valor < mediana en el eje)
        derecho:   subárbol derecho (puntos con valor >= mediana en el eje)

    Uso de __slots__ para reducir el overhead de memoria:
      - Con __dict__: ~200 bytes/nodo → 1.6M nodos → 320 MB
      - Con __slots__:  ~56 bytes/nodo → 1.6M nodos →  90 MB
    """
    __slots__ = ('idx', 'eje', 'izquierdo', 'derecho')

    def __init__(self, idx, eje, izquierdo=None, derecho=None):
        self.idx = idx
        self.eje = eje
        self.izquierdo = izquierdo
        self.derecho = derecho

    def __repr__(self):
        return f"NodoKD(idx={self.idx}, eje={'lat' if self.eje == 0 else 'lon'})"


# ============================================================================
# KD-Tree
# ============================================================================

class KDTree:
    """
    KD-Tree para indexación espacial de coordenadas geográficas.

    Construye un árbol binario de particionamiento del espacio alternando
    entre latitud (eje 0) y longitud (eje 1) en cada nivel.

    Ejemplo de uso:
        >>> puntos = np.array([[19.4326, -99.1332], [40.7128, -74.0060], ...])
        >>> tree = KDTree(puntos)
        >>> vecinos = tree.knn([19.4, -99.1], k=5)
        >>> cercanos = tree.rango([19.4, -99.1], 100.0)
    """

    def __init__(self, puntos):
        """
        Construye el KD-Tree a partir de un arreglo de coordenadas.

        El algoritmo:
          1. Toma el conjunto de puntos completo
          2. Encuentra la mediana a lo largo del eje actual (lat o lon)
          3. El punto mediano se convierte en la raíz del subárbol
          4. Los puntos a la izquierda de la mediana → subárbol izquierdo
          5. Los puntos a la derecha de la mediana → subárbol derecho
          6. Cambia de eje y repite recursivamente

        Parámetros:
            puntos: numpy.ndarray de forma (N, 2)
                    Cada fila debe ser [latitud, longitud]
        """
        if not isinstance(puntos, np.ndarray):
            puntos = np.array(puntos, dtype=np.float64)

        # Asegurar tipo float64 para precisión en cálculos
        self.puntos = np.ascontiguousarray(puntos, dtype=np.float64)
        self.n = len(puntos)

        print(f"  Construyendo KD-Tree con {self.n:,} puntos...")
        t0 = time.time()

        if self.n > 0:
            # Arreglo de índices que reordenaremos in-place durante la construcción
            self._indices = np.arange(self.n, dtype=np.int64)
            self.raiz = self._construir(0, self.n, depth=0)
            # Liberar el índice de construcción (ya no se necesita)
            del self._indices
        else:
            self.raiz = None

        self.tiempo_construccion = time.time() - t0
        print(f"  ✓ KD-Tree construido en {self.tiempo_construccion:.2f}s")

    # ---- Construcción del árbol -----------------------------------------

    def _construir(self, left, right, depth):
        """
        Construcción recursiva del KD-Tree sobre self._indices[left:right].

        En cada nivel:
          1. Determina el eje: 0 = latitud (profundidad par), 1 = longitud (impar)
          2. Ordena el segmento self._indices[left:right] según el eje actual
          3. El elemento mediano es la raíz del subárbol
          4. Recurre en la mitad izquierda y derecha

        Parámetros:
            left:  índice izquierdo (inclusive) del segmento a procesar
            right: índice derecho (exclusive) del segmento a procesar
            depth: profundidad actual en el árbol

        Retorna:
            NodoKD o None si el segmento está vacío
        """
        n = right - left
        if n <= 0:
            return None

        eje = depth % 2  # 0 = latitud, 1 = longitud

        # Obtener una vista del segmento actual
        segmento = self._indices[left:right]

        # --- Selección de mediana ---
        # Para un árbol balanceado, necesitamos el elemento mediano.
        # Usamos argsort para ordenar los índices según sus coordenadas.
        # numpy.argsort tiene complejidad O(n log n) con implementación C
        # altamente optimizada.
        valores = self.puntos[segmento, eje]
        orden = np.argsort(valores, kind='quicksort')
        segmento_ordenado = segmento[orden]

        # Escribir de vuelta al segmento original (reorden in-place)
        segmento[:] = segmento_ordenado

        med = left + n // 2
        idx_mediana = self._indices[med]

        # Crear nodo con el punto mediano
        nodo = NodoKD(idx_mediana, eje)

        # Reconstruir subárboles
        # Nota: pasamos left/right en lugar de copias de arreglos
        # para minimizar asignaciones de memoria
        if med - left > 0:
            nodo.izquierdo = self._construir(left, med, depth + 1)
        if right - (med + 1) > 0:
            nodo.derecho = self._construir(med + 1, right, depth + 1)

        return nodo

    # ---- Búsqueda exacta -------------------------------------------------

    def buscar(self, punto):
        """
        Busca un punto exacto en el árbol.

        Parámetros:
            punto: lista/tupla/ndarray [lat, lon]

        Retorna:
            int: índice del punto en self.puntos, o None si no existe
        """
        lat, lon = float(punto[0]), float(punto[1])
        return self._buscar(self.raiz, lat, lon)

    def _buscar(self, nodo, lat, lon):
        if nodo is None:
            return None

        p = self.puntos[nodo.idx]
        # Comparación exacta con tolerancia
        if abs(p[0] - lat) < 1e-8 and abs(p[1] - lon) < 1e-8:
            return nodo.idx

        # Decidir dirección según el eje de partición
        if nodo.eje == 0:  # latitud
            if lat < p[0]:
                return self._buscar(nodo.izquierdo, lat, lon) or \
                       self._buscar(nodo.derecho, lat, lon)
            else:
                return self._buscar(nodo.derecho, lat, lon) or \
                       self._buscar(nodo.izquierdo, lat, lon)
        else:  # longitud
            if lon < p[1]:
                return self._buscar(nodo.izquierdo, lat, lon) or \
                       self._buscar(nodo.derecho, lat, lon)
            else:
                return self._buscar(nodo.derecho, lat, lon) or \
                       self._buscar(nodo.izquierdo, lat, lon)

    # ---- k-NN (k vecinos más cercanos) -----------------------------------

    def knn(self, punto, k=5):
        """
        Encuentra los k vecinos más cercanos al punto dado.

        Algoritmo:
          1. Recorre el árbol en profundidad, siempre explorando primero
             el subárbol que contiene al punto de consulta.
          2. Mantiene un max-heap de los k mejores candidatos.
          3. Decide si explorar el otro subárbol usando la distancia
             al plano de partición como cota inferior.

        La poda funciona comparando la distancia perpendicular al plano
        de partición (convertida a km) contra la distancia del k-ésimo
        candidato actual. Si la distancia al plano es mayor, ningún punto
        del otro lado puede estar más cerca.

        Parámetros:
            punto: [lat, lon] coordenadas del punto de consulta
            k:     número de vecinos a retornar

        Retorna:
            list: [(distancia_km, indice), ...] ordenado por distancia
        """
        if self.raiz is None or k <= 0:
            return []

        lat_q, lon_q = float(punto[0]), float(punto[1])

        # Max-heap implementado con valores negativos
        # Cada elemento: (-distancia, idx)
        heap = []

        self._knn_buscar(self.raiz, lat_q, lon_q, k, heap)

        # Extraer del heap y ordenar por distancia ascendente
        # Los valores en el heap son negativos (max-heap simulado con min-heap)
        resultados = sorted(heap, key=lambda x: -x[0])
        return [(round(-d, 4), idx) for d, idx in resultados]

    def _knn_buscar(self, nodo, lat_q, lon_q, k, heap):
        if nodo is None:
            return

        # --- 1. Evaluar el punto del nodo actual ---
        p = self.puntos[nodo.idx]
        dist = haversine(lat_q, lon_q, p[0], p[1])

        if len(heap) < k:
            # Heap no está lleno → agregar directamente
            heapq.heappush(heap, (-dist, nodo.idx))
        elif dist < -heap[0][0]:
            # Este punto es más cercano que el k-ésimo actual → reemplazar
            heapq.heapreplace(heap, (-dist, nodo.idx))

        # --- 2. Determinar el subárbol más cercano al punto de consulta ---
        # El subárbol "cerca" es el que contendría al punto si lo insertáramos
        if nodo.eje == 0:  # latitud
            diff = lat_q - p[0]
        else:  # longitud
            diff = lon_q - p[1]

        if diff < 0:
            cerca, lejos = nodo.izquierdo, nodo.derecho
        else:
            cerca, lejos = nodo.derecho, nodo.izquierdo

        # --- 3. Explorar el subárbol cercano (siempre) ---
        self._knn_buscar(cerca, lat_q, lon_q, k, heap)

        # --- 4. Decidir si explorar el subárbol lejano ---
        if lejos is None:
            return

        if len(heap) < k:
            # Aún no tenemos k candidatos → explorar el otro lado
            self._knn_buscar(lejos, lat_q, lon_q, k, heap)
        else:
            # Distancia del k-ésimo candidato actual
            dist_k = -heap[0][0]

            # Distancia mínima desde el punto de consulta al plano de partición
            # (convertida de grados a kilómetros)
            if nodo.eje == 0:
                # Eje latitud: 1° ≈ 111.32 km (casi constante)
                dist_plano_km = abs(diff) * GRADO_A_KM
            else:
                # Eje longitud: depende de la latitud (coseno)
                lat_media = (lat_q + p[0]) / 2
                dist_plano_km = distancia_angular_a_km(diff, lat_media)

            # Solo explorar si el plano de partición está más cerca
            # que el k-ésimo vecino actual
            if dist_plano_km < dist_k:
                self._knn_buscar(lejos, lat_q, lon_q, k, heap)

    # ---- Búsqueda por rango ----------------------------------------------

    def rango(self, punto, radio_km):
        """
        Encuentra todos los puntos dentro de un radio geográfico.

        Algoritmo de poda similar al k-NN pero con radio fijo:
        si el plano de partición está más lejos que el radio, se
        descarta el subárbol lejano.

        Parámetros:
            punto:    [lat, lon] coordenadas del centro
            radio_km: radio de búsqueda en kilómetros

        Retorna:
            list: [(distancia_km, indice), ...] ordenado por distancia
        """
        if self.raiz is None or radio_km <= 0:
            return []

        lat_q, lon_q = float(punto[0]), float(punto[1])
        resultados = []

        self._rango_buscar(self.raiz, lat_q, lon_q, radio_km, resultados)
        resultados.sort(key=lambda x: x[0])
        return resultados

    def _rango_buscar(self, nodo, lat_q, lon_q, radio_km, resultados):
        if nodo is None:
            return

        # --- 1. Evaluar el punto del nodo actual ---
        p = self.puntos[nodo.idx]
        dist = haversine(lat_q, lon_q, p[0], p[1])

        if dist <= radio_km:
            resultados.append((round(dist, 4), nodo.idx))

        # --- 2. Decidir qué subárboles explorar ---
        if nodo.eje == 0:
            diff = lat_q - p[0]
            dist_plano_km = abs(diff) * GRADO_A_KM
        else:
            diff = lon_q - p[1]
            lat_media = (lat_q + p[0]) / 2
            dist_plano_km = distancia_angular_a_km(diff, lat_media)

        # El subárbol del lado donde está el punto de consulta
        # siempre puede contener puntos dentro del radio
        if diff < 0:
            # Punto está a la izquierda del plano
            if nodo.izquierdo is not None:
                self._rango_buscar(nodo.izquierdo, lat_q, lon_q, radio_km, resultados)
            # Explorar el lado derecho solo si el plano está dentro del radio
            if dist_plano_km <= radio_km and nodo.derecho is not None:
                self._rango_buscar(nodo.derecho, lat_q, lon_q, radio_km, resultados)
        else:
            # Punto está a la derecha del plano
            if nodo.derecho is not None:
                self._rango_buscar(nodo.derecho, lat_q, lon_q, radio_km, resultados)
            # Explorar el lado izquierdo solo si el plano está dentro del radio
            if dist_plano_km <= radio_km and nodo.izquierdo is not None:
                self._rango_buscar(nodo.izquierdo, lat_q, lon_q, radio_km, resultados)

    # ---- Operación insertar ----------------------------------------------

    def insertar(self, punto):
        """
        Inserta un nuevo punto en el árbol.

        NOTA: Esta implementación construye el árbol completo en __init__.
        La inserción dinámica en un KD-Tree existente puede desbalancearlo.
        Si necesitas agregar muchos puntos, es mejor reconstruir el árbol.

        Esta operación inserta y marca el árbol como "modificado", lo que
        significa que queries futuras pueden ser menos eficientes.

        Parámetros:
            punto: [lat, lon] coordenadas a insertar

        Retorna:
            int: índice del nuevo punto en self.puntos (se agrega al final)
        """
        # Verificar si el punto ya existe
        for i in range(len(self.puntos)):
            if (abs(self.puntos[i, 0] - punto[0]) < 1e-8 and
                abs(self.puntos[i, 1] - punto[1]) < 1e-8):
                return i

        # Agregar el punto al arreglo
        self.puntos = np.vstack([self.puntos, punto])
        idx = len(self.puntos) - 1
        self.n += 1

        # Insertar en el árbol
        self.raiz = self._insertar(self.raiz, idx, depth=0)

        return idx

    def _insertar(self, nodo, idx, depth):
        """Inserción recursiva de un nuevo punto."""
        if nodo is None:
            return NodoKD(idx, depth % 2)

        eje = depth % 2
        p_nuevo = self.puntos[idx]
        p_nodo = self.puntos[nodo.idx]

        if p_nuevo[eje] < p_nodo[eje]:
            nodo.izquierdo = self._insertar(nodo.izquierdo, idx, depth + 1)
        else:
            nodo.derecho = self._insertar(nodo.derecho, idx, depth + 1)

        return nodo

    # ---- Estadísticas ----------------------------------------------------

    def size(self):
        """Retorna el número total de puntos en el árbol."""
        return self.n

    def altura(self):
        """
        Retorna la altura máxima del árbol (número de niveles).

        Para un árbol perfectamente balanceado con N puntos:
            altura ≈ log₂(N) + 1

        Para un árbol desbalanceado (peor caso): altura ≈ N
        """
        return self._altura(self.raiz)

    def _altura(self, nodo):
        if nodo is None:
            return 0
        return 1 + max(self._altura(nodo.izquierdo), self._altura(nodo.derecho))

    def profundidad_promedio(self):
        """
        Retorna la profundidad promedio de las hojas del árbol.
        Útil para evaluar el balance del árbol.
        """
        total, count = self._sum_profundidad(self.raiz, 0)
        return total / count if count > 0 else 0

    def _sum_profundidad(self, nodo, depth):
        if nodo is None:
            return (0, 0)
        if nodo.izquierdo is None and nodo.derecho is None:
            return (depth, 1)  # es hoja
        total_depth, leaf_count = 0, 0
        td, lc = self._sum_profundidad(nodo.izquierdo, depth + 1)
        total_depth += td
        leaf_count += lc
        td, lc = self._sum_profundidad(nodo.derecho, depth + 1)
        total_depth += td
        leaf_count += lc
        return (total_depth, leaf_count)


# ============================================================================
# Main (auto-test)
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  KD-Tree — Auto-test")
    print("=" * 60)

    # --- Test 1: Haversine ---
    print("\n📐 Test: Haversine")
    # Distancia Tokio → Tokio debe ser 0
    d = haversine(35.6762, 139.6503, 35.6762, 139.6503)
    print(f"  Tokio → Tokio: {d:.2f} km (esperado: 0.00)")
    assert d == 0.0, "La distancia de un punto a sí mismo debe ser 0"

    # Distancia Tokio → Osaka: ~403 km
    d = haversine(35.6762, 139.6503, 34.6937, 135.5023)
    print(f"  Tokio → Osaka: {d:.2f} km (esperado: ~403 km)")
    assert 390 < d < 420, f"Distancia Tokio-Osaka debería ser ~403 km, obtenido {d}"

    # Distancia Ecuador → Polo Norte: ~10,000 km
    d = haversine(0, 0, 90, 0)
    print(f"  Ecuador → Polo Norte: {d:.2f} km (esperado: ~10,000 km)")
    assert 9900 < d < 10100, f"Distancia Ecuador-Polo Norte debería ser ~10000 km"

    # --- Test 2: KD-Tree pequeño ---
    print("\n🌳 Test: KD-Tree pequeño")
    pts = np.array([
        [40.7128, -74.0060],   # New York
        [34.0522, -118.2437],  # Los Angeles
        [51.5074, -0.1278],    # London
        [48.8566, 2.3522],     # Paris
        [35.6762, 139.6503],   # Tokyo
        [37.7749, -122.4194],  # San Francisco
        [19.4326, -99.1332],   # Mexico City
        [-33.8688, 151.2093],  # Sydney
    ])
    tree = KDTree(pts)
    print(f"  Tamaño: {tree.size()}")
    print(f"  Altura: {tree.altura()}")

    # KNN
    knn_r = tree.knn([40.7128, -74.0060], k=3)  # desde New York
    print(f"\n  KNN (k=3) desde New York:")
    for dist, idx in knn_r:
        print(f"    {dist:>8.2f} km → {pts[idx]}")

    # Range
    rng_r = tree.rango([48.8566, 2.3522], 500.0)  # 500 km desde Paris
    print(f"\n  Range (500 km) desde París: {len(rng_r)} puntos")
    for dist, idx in rng_r:
        print(f"    {dist:>8.2f} km → {pts[idx]}")

    # --- Test 3: Rendimiento ---
    print("\n⚡ Test: Rendimiento con 100,000 puntos aleatorios")
    np.random.seed(42)
    n_test = 100_000
    pts_test = np.column_stack([
        np.random.uniform(-60, 70, n_test),    # latitud
        np.random.uniform(-180, 180, n_test),  # longitud
    ])
    tree_test = KDTree(pts_test)
    print(f"  Altura: {tree_test.altura()} (esperado ≈ log₂({n_test}) ≈ {int(np.log2(n_test)) + 1})")

    t0 = time.time()
    knn_r = tree_test.knn([35.68, 139.65], k=10)
    t_knn = time.time() - t0
    print(f"  KNN (k=10): {t_knn*1000:.1f} ms")

    t0 = time.time()
    rng_r = tree_test.rango([35.68, 139.65], 500)
    t_rng = time.time() - t0
    print(f"  Range (500 km): {t_rng*1000:.1f} ms, {len(rng_r)} puntos")

    print("\n✅ Todos los tests pasaron.")
