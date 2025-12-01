import os
import re
from pathlib import Path
from typing import Set, Tuple, Iterable, List
from collections import deque

import pandas as pd
import networkx as nx
from pyvis.network import Network

# Colors
COLOR_DISTRITO = "skyblue"
COLOR_ESPECIE = "#4C9A2A"
COLOR_HIGHLIGHT = "red"


def normalize_string(text):
    if isinstance(text, str):
        text = text.strip()
        text = re.sub(r"\s+", " ", text)
        return text.upper()
    return str(text)


class Planta:
    def __init__(self, id, especie, titular, distrito, superficie):
        self.id = id
        self.especie = normalize_string(especie)
        self.titular = normalize_string(titular)
        self.distrito = normalize_string(distrito)
        self.superficie = superficie


class GrafoPlantaciones:
    def __init__(self):
        self.objetos = {}

    def agregar_planta(self, planta: Planta):
        self.objetos[planta.id] = planta

    def bfs_por_especie(self, especie: str) -> List[Planta]:
        q = normalize_string(especie)
        return [p for p in self.objetos.values() if p.especie == q]


def build_visual_and_logical_graphs(csv_path: Path) -> Tuple[nx.Graph, GrafoPlantaciones]:
    df = pd.read_csv(csv_path, sep=';', encoding='utf-8-sig')
    # ensure required columns
    required_cols = ["DISTRITO", "ESPECIE", "TITULAR", "SUPERFICIE_PLANTACION"]
    for c in required_cols:
        if c not in df.columns:
            raise ValueError(f"Falta columna requerida: {c}")

    G_viz = nx.Graph()
    G_logico = GrafoPlantaciones()

    df = df.copy()
    df['ID_PLANTA'] = range(1, len(df) + 1)

    for _, fila in df.iterrows():
        distrito = normalize_string(fila['DISTRITO'])
        especie = normalize_string(fila['ESPECIE'])
        titular = normalize_string(fila['TITULAR'])

        planta = Planta(id=fila['ID_PLANTA'], especie=especie, titular=titular, distrito=distrito, superficie=fila['SUPERFICIE_PLANTACION'])
        G_logico.agregar_planta(planta)

        if distrito not in G_viz:
            G_viz.add_node(distrito, tipo='Ubicación', color={'background': COLOR_DISTRITO, 'border': '#0066aa'}, title=f'Distrito: {distrito}', group=1)
        if especie not in G_viz:
            G_viz.add_node(especie, tipo='Especie', color={'background': COLOR_ESPECIE, 'border': '#114411'}, title=f'Especie: {especie}', group=2)

        G_viz.add_edge(distrito, especie, relacion='contiene', weight=1)

    return G_viz, G_logico


def ejecutar_bfs_en_grafos(G_viz: nx.Graph, G_logico: GrafoPlantaciones, especie_buscada: str):
    """Ejecuta BFS para encontrar todas las plantas de una especie y sus distritos."""
    plantas = G_logico.bfs_por_especie(especie_buscada)
    if not plantas:
        return set(), []
    distritos = set(p.distrito for p in plantas)
    nodos_resaltar = set([normalize_string(especie_buscada)])
    bordes_resaltar = []
    for d in distritos:
        if d in G_viz:
            nodos_resaltar.add(d)
            bordes_resaltar.append((normalize_string(especie_buscada), d))
    return nodos_resaltar, bordes_resaltar


def ejecutar_dfs_en_grafos(G_viz: nx.Graph, G_logico: GrafoPlantaciones, especie_buscada: str):
    """Ejecuta DFS para encontrar todas las plantas de una especie y sus distritos."""
    plantas = G_logico.bfs_por_especie(especie_buscada)
    if not plantas:
        return set(), []
    distritos = set(p.distrito for p in plantas)
    nodos_resaltar = set([normalize_string(especie_buscada)])
    bordes_resaltar = []
    for d in distritos:
        if d in G_viz:
            nodos_resaltar.add(d)
            bordes_resaltar.append((normalize_string(especie_buscada), d))
    return nodos_resaltar, bordes_resaltar


def dijkstra_ruta_optima(G_viz: nx.Graph, inicio: str, fin: str) -> Tuple[List[str], float]:
    """Encuentra la ruta más corta entre dos distritos usando Dijkstra."""
    try:
        ruta = nx.shortest_path(G_viz, source=inicio, target=fin, weight='weight')
        distancia = nx.shortest_path_length(G_viz, source=inicio, target=fin, weight='weight')
        return ruta, distancia
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        # Return None for distance when no path exists to avoid JSON Infinity
        return [], None


def kruskal_mst(G_viz: nx.Graph) -> nx.Graph:
    """Encuentra el Árbol de Expansión Mínima usando el algoritmo de Kruskal."""
    if not nx.is_connected(G_viz):
        # Si el grafo no está conectado, retornar el subgrafo del componente más grande
        componentes = list(nx.connected_components(G_viz))
        nodo_inicio = list(componentes[0])[0]
        subgrafo = G_viz.subgraph(componentes[0]).copy()
        return nx.minimum_spanning_tree(subgrafo, weight='weight', algorithm='kruskal')
    return nx.minimum_spanning_tree(G_viz, weight='weight', algorithm='kruskal')


def export_pyvis(G_viz: nx.Graph, out_path: Path, nodos_resaltar: Iterable[str] = None, bordes_resaltar: Iterable[Tuple[str,str]] = None):
    """Exporta el grafo a un archivo HTML interactivo usando pyvis."""
    if nodos_resaltar is None:
        nodos_resaltar = set()
    else:
        nodos_resaltar = set(map(str, nodos_resaltar))
    bordes_resaltar = set(tuple(sorted((str(u), str(v)))) for u,v in (bordes_resaltar or []))

    net = Network(height='900px', width='100%', notebook=False)
    for n, attrs in G_viz.nodes(data=True):
        color_bg = attrs.get('color', {}).get('background', '#CCCCCC')
        color_border = attrs.get('color', {}).get('border', '#333333')
        if str(n) in nodos_resaltar:
            color_bg = COLOR_HIGHLIGHT
            color_border = COLOR_HIGHLIGHT
        net.add_node(str(n), label=str(n), title=attrs.get('title', str(n)), color={'background': color_bg, 'border': color_border})

    for u, v, data in G_viz.edges(data=True):
        key = tuple(sorted((str(u), str(v))))
        if key in bordes_resaltar:
            net.add_edge(str(u), str(v), color=COLOR_HIGHLIGHT, width=3)
        else:
            net.add_edge(str(u), str(v), color='#888888', width=1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    net.toggle_physics(True)
    net.write_html(str(out_path))


def cargar_datos_y_generar_grafos(archivo_plantaciones: Path, archivo_conexiones: Path = None):
    """Carga CSVs y genera:
    - G_viz: grafo distrito<->especie
    - G_bfs: grafo lógico con plantas
    - G_viz_distritos: proyección de distritos (sin especies)
    - G_dijkstra: grafo de distritos con pesos (si existe archivo_conexiones se usa)
    """
    G_viz, G_bfs = build_visual_and_logical_graphs(archivo_plantaciones)

    # Proyección simple: conectar distritos que comparten una especie
    G_viz_distritos = nx.Graph()
    # Añadir nodos de distrito
    for n, attrs in G_viz.nodes(data=True):
        if attrs.get('tipo') == 'Ubicación' or attrs.get('tipo') == 'UBICACIÓN':
            G_viz_distritos.add_node(n, **attrs)

    # Conectar distritos si comparten una especie (peso 1)
    for especie_node, attrs in G_viz.nodes(data=True):
        if attrs.get('tipo') and attrs.get('tipo').lower() == 'especie':
            vecinos = [n for n in G_viz.neighbors(especie_node) if G_viz.nodes[n].get('tipo','').lower() == 'ubicación']
            for i in range(len(vecinos)):
                for j in range(i+1, len(vecinos)):
                    u = vecinos[i]; v = vecinos[j]
                    if G_viz_distritos.has_edge(u, v):
                        # incrementar peso si ya existe
                        G_viz_distritos[u][v]['weight'] += 1
                    else:
                        G_viz_distritos.add_edge(u, v, weight=1)

    # Si existe archivo de conexiones (con pesos/distance), cargarlo y crear G_dijkstra
    G_dijkstra = nx.Graph()
    if archivo_conexiones and archivo_conexiones.exists():
        try:
            dfc = pd.read_csv(archivo_conexiones)
            # Espera columnas: source,target,weight (o distancia)
            for _, r in dfc.iterrows():
                s = normalize_string(r.get('source') or r.get('origen') or r.get('origen'))
                t = normalize_string(r.get('target') or r.get('destino') or r.get('destino'))
                w = float(r.get('weight') or r.get('distancia') or r.get('distance') or 1)
                # Ensure nodes carry district metadata so export_pyvis can color them
                if not G_dijkstra.has_node(s):
                    G_dijkstra.add_node(s, tipo='Ubicación', color={'background': COLOR_DISTRITO, 'border': '#0066aa'}, title=f'Distrito: {s}')
                if not G_dijkstra.has_node(t):
                    G_dijkstra.add_node(t, tipo='Ubicación', color={'background': COLOR_DISTRITO, 'border': '#0066aa'}, title=f'Distrito: {t}')
                G_dijkstra.add_edge(s, t, weight=w)
        except Exception:
            # fallback: use projected district graph
            G_dijkstra = G_viz_distritos.copy()
    else:
        G_dijkstra = G_viz_distritos.copy()

    return G_viz, G_bfs, G_viz_distritos, G_dijkstra


def visualizar_grafo_interactivo_wrapper(G_viz: nx.Graph, nodos_resaltar: Iterable[str] = None, bordes_resaltar: Iterable[Tuple[str,str]] = None, out_file: Path = Path('static/graphs/grafo_general.html')):
    """Wrapper para exportar y abrir grafo general (pyvis)."""
    export_pyvis(G_viz, out_file, nodos_resaltar=nodos_resaltar, bordes_resaltar=bordes_resaltar)
    try:
        import webbrowser
        webbrowser.open_new_tab(str(out_file))
    except Exception:
        pass


def visualizar_grafo_distritos(G_viz_distritos: nx.Graph, nodos_resaltar: Iterable[str] = None, bordes_resaltar: Iterable[Tuple[str,str]] = None, out_file: Path = Path('static/graphs/grafo_distritos.html')):
    """Exporta y abre la vista de distritos resaltando nodos/aristas si se piden."""
    # Reuse export_pyvis
    export_pyvis(G_viz_distritos, out_file, nodos_resaltar=nodos_resaltar, bordes_resaltar=bordes_resaltar)
    try:
        import webbrowser
        webbrowser.open_new_tab(str(out_file))
    except Exception:
        pass

