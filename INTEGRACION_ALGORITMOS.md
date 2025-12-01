# Integración de Algoritmos - Sistema de Análisis de Plantaciones

## Descripción General

Los algoritmos han sido integrados correctamente en el proyecto. La arquitectura funciona así:

### 1. **Backend (Python - Flask)**

#### Archivo: `codigo/complex_grafo.py`
Este archivo contiene toda la lógica de los algoritmos:

- **Clases:**
  - `Planta`: Modelo de datos para una plantación individual
  - `GrafoPlantaciones`: Almacena las plantas y permite búsquedas

- **Funciones:**
  - `build_visual_and_logical_graphs()`: Carga CSV y crea dos grafos:
    - `G_viz`: Grafo de visualización (Distritos ↔ Especies)
    - `G_logico`: Grafo de datos (almacena Plantas individuales)
  
  - `ejecutar_bfs_en_grafos()`: Implementa BFS para encontrar todas las plantas de una especie
  - `ejecutar_dfs_en_grafos()`: Implementa DFS similar al BFS
  - `dijkstra_ruta_optima()`: Encuentra ruta más corta entre distritos
  - `kruskal_mst()`: Calcula Árbol de Expansión Mínima
  - `export_pyvis()`: Exporta grafo a HTML interactivo

#### Archivo: `app.py`
La ruta `/api/analysis` ahora:
1. Recibe peticiones POST con `tipo` (bfs, dfs, dijkstra, kruskal)
2. Carga los CSV automáticamente
3. Construye los grafos usando `complex_grafo.py`
4. Ejecuta el algoritmo solicitado
5. Retorna resultados estructurados con:
   - `resultado`: Datos del análisis
   - `nodos_resaltar`: Nodos para destacar en la UI
   - `bordes_resaltar`: Aristas para destacar
   - `mensaje`: Descripción del resultado

### 2. **Frontend (JavaScript)**

#### Archivo: `static/js/app.js`
La función `ejecutarAnalisis()` ahora:
1. Recopila datos del formulario (tipo, especie, nodos inicio/fin)
2. Envía POST a `/api/analysis`
3. Recibe respuesta estructurada
4. Renderiza resultados en tabla/detalles
5. Resalta nodos en Cytoscape (si hay)

#### Archivo: `templates/index.html`
El formulario en la sección "Análisis" contiene:
- Selector de tipo: BFS, DFS, Dijkstra
- Opción de añadir MST con Kruskal
- Campos para especie (para BFS/DFS)
- Campos para distritos inicio/fin (para Dijkstra)

### 3. **Flujo de Datos**

```
Usuario selecciona algoritmo
    ↓
Envía formulario a /api/analysis
    ↓
Flask construye G_viz y G_logico desde CSV
    ↓
Ejecuta algoritmo con complex_grafo.py
    ↓
Retorna resultado con nodos/bordes resaltados
    ↓
JavaScript renderiza tabla/detalles y resalta en Cytoscape
```

## Cómo Usar

### BFS (Búsqueda en Anchura)
1. Selecciona "BFS (Anchura)" en Tipo de Análisis
2. Ingresa nombre de especie (ej: "Pinus", "Eucalyptus")
3. Click en "Ejecutar"
4. Ver todas las plantaciones de esa especie y sus distritos

### DFS (Búsqueda en Profundidad)
1. Selecciona "DFS (Profundidad)" en Tipo de Análisis
2. Ingresa nombre de especie
3. Click en "Ejecutar"
4. Similar a BFS pero con búsqueda en profundidad

### Dijkstra (Ruta Más Corta)
1. Selecciona "Dijkstra (Ruta más corta)" en Tipo de Análisis
2. Ingresa nodo/distrito inicio (ej: "LIMA")
3. Ingresa nodo/distrito destino (ej: "AREQUIPA")
4. Click en "Ejecutar"
5. Ver ruta óptima entre distritos

### MST Kruskal (Árbol de Expansión Mínima)
1. En la sección "Análisis", configura tipo como Dijkstra
2. Los datos del MST se cargan en el backend
3. Puedes visualizar la conectividad óptima completa

## Requisitos

- pandas
- networkx
- pyvis
- Flask

Instalar con:
```bash
pip install pandas networkx pyvis flask
```

## Estructura de CSV Esperada

El CSV debe tener las columnas:
- `DISTRITO`: Nombre del distrito
- `ESPECIE`: Nombre de la especie
- `TITULAR`: Titular de la plantación
- `SUPERFICIE_PLANTACION`: Área en hectáreas

Archivos soportados:
- `datos/plantaciones-2021-1.csv`
- `datos/plantaciones 2021.csv`

## Notas Técnicas

- Los distritos y especies se normalizan a MAYÚSCULAS
- Las aristas tienen peso = 1 (distancia)
- El grafo de visualización conecta Distritos ↔ Especies
- El grafo lógico almacena las Plantas individuales para detalles
