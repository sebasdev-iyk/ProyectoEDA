# PLAN DE TRABAJO — UNIDAD 1
## Sistema de Detección Espacio-Temporal de Amenazas en Redes IoT (SHIELD IoT)

---

## 1. Objetivo General

Diseñar e implementar un sistema de análisis espacio-temporal capaz de identificar patrones geográficos y
campañas coordinadas de ataques en redes IoT mediante técnicas de indexación espacial y correlación
temporal, utilizando flujos de datos reales provenientes de entornos distribuidos.

## 2. Objetivos Específicos

- Analizar, auditar y preparar datasets masivos de tráfico de red y honeypots de IoT.
- Geolocalizar direcciones IP atacantes mediante bases de datos de inteligencia de red.
- Implementar estructuras de acceso espacial eficientes basadas en KD-Tree para optimizar la indexación
  de coordenadas.
- Realizar consultas espaciales y ventanas de correlación temporal estructuradas.
- Detectar clusters geográficos latentes y hotspots de actividad maliciosa global.
- Visualizar patrones complejos de amenazas a través de tableros de control interactivos.

---

## 3. Fase 1: Análisis y Preparación del Dataset

### 3.1. Objetivo
Auditar, limpiar y estructurar los datos crudos de tráfico de red para asegurar su viabilidad espacial y
temporal.

### 3.2. Actividades
1. **Obtención del Dataset**: Integración de la telemetría global del repositorio
   `sibichakkaravarthys/vikrant-honeypot-data` de Kaggle.
2. **Selección y Extracción de Columnas Críticas**: Reducción dimensional seleccionando variables clave:
   `Src IP`, `Dst IP`, `Timestamp`, `Protocol`, `Flow Duration` y `Label`.
3. **Auditoría Global de Direcciones IP**: Clasificación y filtrado riguroso mediante librerías de análisis de red
   para aislar IPs públicas geolocalizables y descartar IPs locales/laboratorio no indexables en mapas globales.
4. **Depuración de Datos**: Eliminación sistemática de registros nulos, filas duplicadas y normalización de
   marcas de tiempo (`Timestamps`).

### 3.3. Resultado Esperado
Dataset refinado, libre de ruido local, con un flujo consistente de IPs públicas listo para el motor de indexación
espacial.

---

## 4. Fase 2: Geolocalización de Direcciones IP

### 4.1. Objetivo
Transformar identificadores lógicos de red (IPs) en coordenadas geográficas tridimensionales estables.

### 4.2. Actividades
1. **Integración de Inteligencia de Ubicación**: Conexión del flujo de datos con la base de datos optimizada
   MaxMind GeoLite2.
2. **Enriquecimiento de Atributos Espaciales**: Traducción de la columna `Src IP` en campos
   estructurados de `Latitud`, `Longitud`, `País`, `Ciudad` y `Número de Sistema Autónomo (ASN)`.
3. **Consolidación del Dataset Enriquecido**: Generación de un almacén intermedio con la representación
   espacial de cada vector de ataque detectado.

### 4.3. Resultado Esperado
Matriz de datos expandida con coordenadas precisas asociadas a cada flujo de ataque.

---

## 5. Fase 3: Implementación del Modelo Espacial

### 5.1. Objetivo
Construir la arquitectura de indexación de datos de alta velocidad para búsquedas multidimensionales
eficientes.

### 5.2. Tecnología Principal
KD-Tree (Estructura de particionamiento espacial binario).

### 5.3. Actividades
1. **Mapeo de Puntos Espaciales**: Conversión de los campos de latitud y longitud en vectores de entrada
   binarios o flotantes para el árbol.
2. **Desarrollo del Árbol de Búsqueda**: Implementación y prueba de algoritmos optimizados de inserción,
   búsqueda exacta, vecinos más cercanos (k-NN) y consultas por rango geográfico.
3. **Optimización de Rendimiento**: Minimización de los tiempos de respuesta en consultas concurrentes
   sobre grandes volúmenes de datos espaciales.

### 5.4. Resultado Esperado
Estructura de datos espacial en memoria capaz de resolver consultas de proximidad geográfica en tiempo
sub-segundo.

---

## 6. Fase 4: Análisis Temporal

### 6.1. Objetivo
Incorporar la dimensión cronológica al motor de detección para identificar la simultaneidad de eventos
maliciosos.

### 6.2. Actividades
1. **Modelado de Ventanas Temporales**: Configuración de segmentaciones cronológicas dinámicas e
   intervalos fijos de análisis (5 minutos, 30 minutos y 1 hora).
2. **Fusión Espacio-Temporal**: Correlación cruzada entre la proximidad física (distancia en el árbol KD-Tree)
   y la simultaneidad de los ataques en la línea de tiempo.
3. **Detección de Campañas Coordinadas**: Algoritmia avanzada para identificar si múltiples ataques
   remotos pertenecen a botnets coordinadas actuando de forma simultánea.

### 6.3. Resultado Esperado
Motor lógico con capacidad de clasificar amenazas complejas basadas en la sincronía y cercanía geográfica.

---

## 7. Fase 5: Implementación de Consultas Espaciales

### 7.1. Objetivo
Desarrollar la interfaz de consultas inteligentes (API) del motor espacial del sistema.

### 7.2. Consultas Principales
- **Búsqueda de Vecinos Cercanos**: Localización inmediata de los atacantes más próximos a una
  infraestructura objetivo.
- **Búsquedas por Rango Geográfico**: Delimitación de perímetros personalizados (radios de afectación)
  sobre el globo.
- **Interrogación Espacio-Temporal Unificada**: Extracción de flujos maliciosos activos en regiones
  específicas dentro de rangos horarios determinados.
- **Identificación Primaria de Hotspots**: Localización de zonas densas de tráfico malicioso recurrente.

### 7.3. Resultado Esperado
Capa de servicios web expuesta y optimizada para la interacción y extracción ágil de métricas geoespaciales.

---

## 8. Fase 6: Detección de Patrones y Clustering

### 8.1. Objetivo
Automatizar la agrupación de amenazas y aislar las infraestructuras de red utilizadas por los atacantes.

### 8.2. Actividades
1. **Agrupamiento Geográfico Automático**: Segmentación de vectores de ataque de acuerdo a su densidad
   en coordenadas.
2. **Aislamiento de Regiones Críticas**: Identificación de focos geográficos de alta emisión de tráfico DDoS o
   escaneos maliciosos.
3. **Análisis de Infraestructura Proveedora**: Correlación de los clusters geográficos descubiertos con sus
   respectivos identificadores ASN y proveedores de servicios de internet implicados.

### 8.3. Resultado Esperado
Módulo analítico capaz de consolidar ataques individuales en eventos o campañas macro estructuradas.

---

## 9. Fase 7: Visualización y Dashboard

### 9.1. Objetivo
Traducir las métricas y clusters del motor espacio-temporal en interfaces gráficas interactivas para la toma de
decisiones.

### 9.2. Componentes Principales
- **Mapa Geográfico Global de Ataques**: Representación cartográfica interactiva de los puntos de origen de
  la amenaza.
- **Mapa de Calor (Heatmap)**: Indicadores visuales de densidad de ataques por regiones geográficas en
  tiempo real.
- **Línea de Tiempo Dinámica (Timeline)**: Gráficas analíticas de la frecuencia temporal de los incidentes
  detectados.
- **Panel Centralizado de Alertas**: Consola interactiva para el filtrado, clasificación y notificación inmediata
  de anomalías espacio-temporales de alta prioridad.

### 9.3. Resultado Esperado
Dashboard funcional, intuitivo e interactivo para el monitoreo integral y la respuesta temprana ante incidentes
IoT.

---

## 10. Tecnologías Utilizadas

| Área de Aplicación | Tecnología Seleccionada |
|---|---|
| Lenguaje Principal | Python |
| Procesamiento y Auditoría de Datos | Pandas / Ipaddress |
| Indexación y Estructura Espacial | KD-Tree (Scikit-learn / SciPy) |
| Geolocalización Automática | MaxMind GeoLite2 |
| Visualización Gráfica | Plotly / Leaflet |
| Backend y API | FastAPI |
| Frontend Interactivo | React |
| Base de Datos Relacional | PostgreSQL |
