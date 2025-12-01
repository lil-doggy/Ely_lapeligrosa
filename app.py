from flask import Flask, render_template, request, jsonify, session, send_from_directory, send_file
from pathlib import Path
import json
import os
import pickle
import networkx as nx


app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'dev-secret-change-in-prod'


BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, 'datos')
STATS_FILE = os.path.join(DATA_DIR, 'grafo_stats.json')
PKL_FILE = os.path.join(DATA_DIR, 'grafo_plantaciones.pkl')
GRAPH_HTML_DIR = os.path.join('static', 'graphs')
GRAPH_GENERAL_HTML = os.path.join(GRAPH_HTML_DIR, 'grafo_general.html')
GRAPH_HIGHLIGHT_HTML = os.path.join(GRAPH_HTML_DIR, 'grafo_resaltado.html')


# Cache loaded graph
_GRAPH_CACHE = None


def load_graph():
    global _GRAPH_CACHE
    if _GRAPH_CACHE is not None:
        return _GRAPH_CACHE
    if not os.path.exists(PKL_FILE):
        _GRAPH_CACHE = nx.Graph()
        return _GRAPH_CACHE
    try:
        with open(PKL_FILE, 'rb') as f:
            g = pickle.load(f)
        # Si no es un NetworkX Graph, intentar construir uno
        if not isinstance(g, nx.Graph):
            g = nx.Graph(g)
        _GRAPH_CACHE = g
    except Exception:
        _GRAPH_CACHE = nx.Graph()
    return _GRAPH_CACHE


def resolve_node_identifier(g, identifier):

    if identifier is None:
        return None, []
    sid = str(identifier).strip()
    if sid in g:
        return sid, []
    sid_lower = sid.lower()
    candidates = []
    for n, attrs in g.nodes(data=True):
        # check label first
        label = None
        if isinstance(attrs, dict):
            label = attrs.get('label') or attrs.get('nombre') or attrs.get('titulo')
        if isinstance(label, str) and label.strip().lower() == sid_lower:
            candidates.append(str(n))
            continue
        # check all attribute values
        if isinstance(attrs, dict):
            for k, v in attrs.items():
                if v is None:
                    continue
                try:
                    if isinstance(v, str) and v.strip().lower() == sid_lower:
                        candidates.append(str(n)); break
                    if not isinstance(v, str) and str(v).strip().lower() == sid_lower:
                        candidates.append(str(n)); break
                except Exception:
                    continue
        # check node id string equality case-insensitive
        try:
            if str(n).strip().lower() == sid_lower:
                candidates.append(str(n))
        except Exception:
            pass
    # deduplicate preserving order
    uniq = []
    seen = set()
    for c in candidates:
        if c not in seen:
            uniq.append(c); seen.add(c)
    if len(uniq) == 1:
        return uniq[0], []
    return None, uniq


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/favicon.ico')
def favicon():
    static_dir = os.path.join(BASE_DIR, 'static')
    fav_path = os.path.join(static_dir, 'favicon.ico')
    if os.path.exists(fav_path):
        return send_from_directory(static_dir, 'favicon.ico')
    # If not present, return no content to avoid 404 in console
    return ('', 204)


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json() or {}
    username = data.get('username')
    password = data.get('password')
    # Credenciales de prueba según solicitud
    if username == 'usuario' and password == '1234':
        session['user'] = username
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Credenciales inválidas'}), 401


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.pop('user', None)
    return jsonify({'success': True})


@app.route('/api/stats', methods=['GET'])
def api_stats():
    try:
        with open(STATS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/graph', methods=['GET'])
def api_graph():
    g = load_graph()
    nodes = []
    edges = []
    for n, attrs in g.nodes(data=True):
        # Expose node attributes to the frontend to allow client-side aggregations
        node_data = {
            'id': str(n),
            'label': attrs.get('label', str(n)),
            # support both English/Spanish attribute names used by different scripts
            'type': attrs.get('type', attrs.get('tipo', attrs.get('categoria', 'Node'))),
        }
        # attach all attributes under 'attrs' so frontend can access departamento, provincia, etc.
        node = {'data': node_data, 'attrs': {k: v for k, v in attrs.items()}}
        nodes.append(node)
    for u, v, attrs in g.edges(data=True):
        eid = attrs.get('id', f"e_{u}_{v}")
        edges.append({'data': {'source': str(u), 'target': str(v), 'id': str(eid)}})
    return jsonify({'nodes': nodes, 'edges': edges})


@app.route('/graphs/<path:filename>')
def serve_graph_html(filename):
    # serve files from static/graphs safely
    safe_dir = os.path.join(BASE_DIR, 'static', 'graphs')
    full = os.path.join(safe_dir, filename)
    if not os.path.exists(full):
        return (jsonify({'error': 'Not found'}), 404)
    return send_from_directory(safe_dir, filename)


@app.route('/api/species_search', methods=['POST'])
def api_species_search():
    data = request.get_json() or {}
    query = data.get('query')
    if not query:
        return jsonify({'success': False, 'error': 'query required'}), 400
    try:
        from codigo.complex_grafo import build_visual_and_logical_graphs
        # load graphs
        # prefer project data CSV
        csv_candidates = [
            os.path.join(DATA_DIR, 'plantaciones-2021-1.csv'),
            os.path.join(DATA_DIR, 'plantaciones 2021.csv')
        ]
        csv_path = None
        for c in csv_candidates:
            if os.path.exists(c):
                csv_path = c; break
        if not csv_path:
            return jsonify({'success': False, 'error': 'CSV no encontrado'}), 400
        G_viz, G_logico = build_visual_and_logical_graphs(Path(csv_path))
        # collect unique species in G_viz matching query (substring, case-insensitive)
        q = query.strip().upper()
        matches = [n for n, attrs in G_viz.nodes(data=True) if attrs.get('tipo','').lower() == 'especie' and q in str(n).upper()]
        return jsonify({'success': True, 'matches': matches})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/bfs_execute', methods=['POST'])
def api_bfs_execute():
    data = request.get_json() or {}
    species = data.get('species')
    generate_highlight = bool(data.get('generate_highlight'))
    if not species:
        return jsonify({'success': False, 'error': 'species required'}), 400
    try:
        from codigo.complex_grafo import build_visual_and_logical_graphs, ejecutar_bfs_en_grafos, export_pyvis
        csv_candidates = [
            os.path.join(DATA_DIR, 'plantaciones-2021-1.csv'),
            os.path.join(DATA_DIR, 'plantaciones 2021.csv')
        ]
        csv_path = None
        for c in csv_candidates:
            if os.path.exists(c):
                csv_path = c; break
        if not csv_path:
            return jsonify({'success': False, 'error': 'CSV no encontrado'}), 400
        G_viz, G_logico = build_visual_and_logical_graphs(Path(csv_path))
        nodos_resaltar, bordes_resaltar = ejecutar_bfs_en_grafos(G_viz, G_logico, species)
        # Print matches to server console for the user's review
        print('\n--- BFS ejecutado para especie:', species, '---')
        if nodos_resaltar:
            print('Nodos a resaltar (incluye la especie y distritos encontrados):')
            for n in sorted(map(str, nodos_resaltar)):
                print(' -', n)
        else:
            print('No se encontraron nodos para la especie solicitada.')

        # Collect plantaciones details from logical graph
        try:
            plantas = G_logico.bfs_por_especie(species)
            plantaciones = []
            for p in plantas:
                plantaciones.append({
                    'id': getattr(p, 'id', None),
                    'especie': getattr(p, 'especie', None),
                    'titular': getattr(p, 'titular', None),
                    'distrito': getattr(p, 'distrito', None),
                    'superficie': getattr(p, 'superficie', None)
                })
        except Exception:
            plantaciones = []

        result = {
            'nodos_resaltar': list(nodos_resaltar),
            'num_bordes': len(bordes_resaltar),
            'bordes': [list(map(str, b)) for b in bordes_resaltar],
            'plantaciones': plantaciones
        }

        # If frontend requested generation, do it immediately
        if generate_highlight:
            out = Path(BASE_DIR) / GRAPH_HIGHLIGHT_HTML
            export_pyvis(G_viz, out, nodos_resaltar=nodos_resaltar, bordes_resaltar=bordes_resaltar)
            result['highlight_path'] = f'/static/graphs/{out.name}'
            print(f'Grafo resaltado generado: {out}')
            return jsonify({'success': True, 'result': result})

        return jsonify({'success': True, 'result': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/analysis', methods=['GET', 'POST'])
def api_analysis():
    # Allow GET for quick human-friendly info (avoids 405 when user opens the URL in browser)
    if request.method == 'GET':
        return jsonify({
            'success': True,
            'info': 'Este endpoint acepta POST con JSON. Ejemplo: {"tipo":"bfs","especie":"Pinus"}. Use POST para ejecutar análisis.'
        })

    data = request.get_json() or {}
    tipo = data.get('tipo')  # 'bfs', 'dfs', 'dijkstra', 'kruskal'
    especie = data.get('especie', '')
    distrito_inicio = data.get('startNode', '')
    distrito_fin = data.get('targetNode', '')

    # Lectura segura de stats
    try:
        with open(STATS_FILE, 'r', encoding='utf-8') as f:
            stats = json.load(f)
    except Exception:
        stats = {}

    # Preparar respuesta base
    response = {
        'tipo': tipo,
        'resultado': None,
        'mensaje': '',
        'nodos_resaltar': [],
        'bordes_resaltar': []
    }

    try:
        from codigo.complex_grafo import (
            build_visual_and_logical_graphs,
            ejecutar_bfs_en_grafos,
            ejecutar_dfs_en_grafos,
            dijkstra_ruta_optima,
            kruskal_mst,
            export_pyvis,
            cargar_datos_y_generar_grafos,
            normalize_string,
        )
        
        # Encontrar CSV
        csv_candidates = [
            os.path.join(DATA_DIR, 'plantaciones-2021-1.csv'),
            os.path.join(DATA_DIR, 'plantaciones 2021.csv')
        ]
        csv_path = None
        for c in csv_candidates:
            if os.path.exists(c):
                csv_path = c
                break
        
        if not csv_path:
            return jsonify({'success': False, 'error': 'CSV de plantaciones no encontrado'}), 400

        # Construir grafos
        # Usar cargador central que devuelve además el grafo proyectado de distritos
        conexiones_csv = os.path.join(DATA_DIR, 'conexiones.csv')
        conexiones_path = Path(conexiones_csv) if os.path.exists(conexiones_csv) else None
        G_viz, G_logico, G_viz_distritos, G_dijkstra = cargar_datos_y_generar_grafos(Path(csv_path), conexiones_path)

        # Ejecutar algoritmo según tipo
        if tipo == 'bfs':
            if not especie:
                return jsonify({'success': False, 'error': 'Se requiere "especie" para BFS'}), 400
            especie_n = normalize_string(especie)
            nodos_resaltar, bordes_resaltar = ejecutar_bfs_en_grafos(G_viz, G_logico, especie_n)
            plantas = G_logico.bfs_por_especie(especie_n)
            response['resultado'] = {
                'tipo': 'BFS',
                'especie': especie,
                'plantaciones_encontradas': len(plantas),
                'distritos_conectados': len(set(p.distrito for p in plantas)),
                'plantaciones': [
                    {
                        'id': p.id,
                        'especie': p.especie,
                        'distrito': p.distrito,
                        'titular': p.titular,
                        'superficie': float(p.superficie) if p.superficie else 0
                    }
                    for p in plantas
                ]
            }
            response['nodos_resaltar'] = list(nodos_resaltar)
            response['bordes_resaltar'] = [list(b) for b in bordes_resaltar]
            response['mensaje'] = f'BFS completado: {len(plantas)} plantaciones de {especie} encontradas'

        elif tipo == 'dfs':
            if not especie:
                return jsonify({'success': False, 'error': 'Se requiere "especie" para DFS'}), 400
            especie_n = normalize_string(especie)
            nodos_resaltar, bordes_resaltar = ejecutar_dfs_en_grafos(G_viz, G_logico, especie_n)
            plantas = G_logico.bfs_por_especie(especie_n)
            response['resultado'] = {
                'tipo': 'DFS',
                'especie': especie,
                'plantaciones_encontradas': len(plantas),
                'distritos_conectados': len(set(p.distrito for p in plantas)),
                'plantaciones': [
                    {
                        'id': p.id,
                        'especie': p.especie,
                        'distrito': p.distrito,
                        'titular': p.titular,
                        'superficie': float(p.superficie) if p.superficie else 0
                    }
                    for p in plantas
                ]
            }
            response['nodos_resaltar'] = list(nodos_resaltar)
            response['bordes_resaltar'] = [list(b) for b in bordes_resaltar]
            response['mensaje'] = f'DFS completado: {len(plantas)} plantaciones de {especie} encontradas'

        elif tipo == 'dijkstra':
            if not distrito_inicio or not distrito_fin:
                return jsonify({'success': False, 'error': 'Se requieren startNode y targetNode para Dijkstra'}), 400
            # Normalize district names to match graph node keys
            inicio_n = normalize_string(distrito_inicio)
            fin_n = normalize_string(distrito_fin)
            # Preferir grafo de distritos para rutas (G_dijkstra). Si no hay, usar proyección G_viz_distritos
            ruta, distancia = dijkstra_ruta_optima(G_dijkstra if G_dijkstra is not None else G_viz_distritos, inicio_n, fin_n)
            # distancia may be None when no path exists; avoid serializing Infinity
            distance_value = float(distancia) if (distancia is not None) else None
            response['resultado'] = {
                'tipo': 'Dijkstra',
                'inicio': distrito_inicio,
                'fin': distrito_fin,
                'distancia': distance_value,
                'ruta': ruta,
                'pasos': len(ruta) - 1 if ruta else 0
            }
            response['nodos_resaltar'] = ruta or []
            if ruta:
                for i in range(len(ruta) - 1):
                    response['bordes_resaltar'].append([ruta[i], ruta[i+1]])
                response['mensaje'] = f'Dijkstra completado: ruta de {len(ruta)} nodos'
            else:
                response['mensaje'] = f'Dijkstra: no se encontró ruta entre {distrito_inicio} y {distrito_fin}'

            # Si se pidió generar HTML resaltado, exportar la vista de distritos con la ruta
            try:
                generate_flag = bool(data.get('generate_highlight'))
                if generate_flag and ruta:
                    out = Path(BASE_DIR) / GRAPH_HIGHLIGHT_HTML
                    # Use the district-weighted graph if available, otherwise the projected districts graph
                    target_export_graph = G_dijkstra if (G_dijkstra is not None and G_dijkstra.number_of_nodes()>0) else G_viz_distritos
                    # build bordes_resaltar as pairs
                    route_edges = []
                    for i in range(len(ruta)-1):
                        route_edges.append((ruta[i], ruta[i+1]))
                    export_pyvis(target_export_graph, out, nodos_resaltar=ruta, bordes_resaltar=route_edges)
                    response['highlight_path'] = f'/static/graphs/{out.name}'
            except Exception as e:
                print('Error exportando Dijkstra a HTML:', e)

        elif tipo == 'kruskal':
            # Ejecutar Kruskal sobre el grafo de distritos (proyección) para una MST más significativa
            target_graph = G_viz_distritos if G_viz_distritos is not None else G_viz
            mst = kruskal_mst(target_graph)
            response['resultado'] = {
                'tipo': 'MST (Kruskal)',
                'nodos_mst': mst.number_of_nodes(),
                'aristas_mst': mst.number_of_edges(),
                'peso_total': float(mst.size(weight='weight'))
            }
            response['nodos_resaltar'] = list(mst.nodes())
            response['bordes_resaltar'] = [[u, v] for u, v in mst.edges()]
            response['mensaje'] = f'MST calculado: {mst.number_of_nodes()} nodos, {mst.number_of_edges()} aristas'

            # Si el frontend solicitó generación de HTML resaltado, exportar usando pyvis
            generate_flag = bool(data.get('generate_highlight'))
            if generate_flag:
                try:
                    out = Path(BASE_DIR) / GRAPH_HIGHLIGHT_HTML
                    # export_pyvis acepta nodos_resaltar y bordes_resaltar
                    export_pyvis(mst, out, nodos_resaltar=response['nodos_resaltar'], bordes_resaltar=response['bordes_resaltar'])
                    # ruta accesible desde el navegador
                    response['highlight_path'] = f'/static/graphs/{out.name}'
                except Exception as e:
                    # no bloquear por fallo en export
                    print('Error exportando MST a HTML:', e)

        else:
            return jsonify({'success': False, 'error': f'Tipo de análisis no reconocido: {tipo}'}), 400

    except Exception as e:
        print(f'Error en api_analysis: {str(e)}')
        return jsonify({'success': False, 'error': str(e)}), 500

    return jsonify({'success': True, 'result': response})


if __name__ == '__main__':
    # Al iniciar, intentar generar el grafo general HTML si hay CSV disponible
    try:
        from codigo.complex_grafo import build_visual_and_logical_graphs, export_pyvis
        csv_candidates = [
            os.path.join(DATA_DIR, 'plantaciones-2021-1.csv'),
            os.path.join(DATA_DIR, 'conexiones.csv'),
        ]
        csv_path = None
        for c in csv_candidates:
            if os.path.exists(c):
                csv_path = c; break
        if csv_path:
            try:
                print('Generando grafo general en HTML desde:', csv_path)
                G_viz, G_logico = build_visual_and_logical_graphs(Path(csv_path))
                out = Path(BASE_DIR) / GRAPH_GENERAL_HTML
                export_pyvis(G_viz, out)
                print('Grafo general generado en:', out)
            except Exception as e:
                print('No se pudo generar el grafo general al inicio:', e)
    except Exception:
        # ignore if complex_grafo not available
        pass

    app.run(host='127.0.0.1', port=5000, debug=True)

