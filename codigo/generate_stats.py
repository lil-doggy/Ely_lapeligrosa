#!/usr/bin/env python3
"""Genera `datos/grafo_stats.json` a partir de los CSVs disponibles.

Utiliza `cargar_datos_y_generar_grafos` de `codigo.complex_grafo` para garantizar
consistencia con la construcción de grafos usada por la app.
"""
import json
from pathlib import Path
import os
import sys

# Ensure repo root is on sys.path so 'codigo' package can be imported when running the script
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))


def find_csv_candidates(base_dir: Path):
    cands = []
    # common names
    names = ['plantaciones-2021-1.csv', 'plantaciones 2021.csv', 'plantaciones-2021.csv', 'plantaciones.csv']
    for n in names:
        p = base_dir / n
        if p.exists():
            cands.append(p)
    # fallback: any CSV in datos starting with 'plant'
    if not cands:
        for p in base_dir.glob('plant*.csv'):
            cands.append(p)
    return cands


def main():
    repo_root = Path(__file__).resolve().parent.parent
    datos = repo_root / 'datos'
    datos.mkdir(exist_ok=True)

    csv_candidates = find_csv_candidates(datos)
    if not csv_candidates:
        print('No se encontró CSV de plantaciones en', datos)
        return 1

    csv_path = csv_candidates[0]
    print('Usando CSV:', csv_path)

    try:
        from codigo.complex_grafo import cargar_datos_y_generar_grafos
    except Exception as e:
        print('No se pudo importar cargar_datos_y_generar_grafos:', e)
        return 1

    conexiones_csv = datos / 'conexiones.csv'
    conexiones_path = conexiones_csv if conexiones_csv.exists() else None

    try:
        G_viz, G_logico, G_viz_distritos, G_dijkstra = cargar_datos_y_generar_grafos(csv_path, conexiones_path)
    except Exception as e:
        print('Error al generar grafos:', e)
        return 1

    # calcular estadisticas
    stats = {}
    try:
        stats['num_nodos'] = int(G_viz.number_of_nodes())
        stats['num_aristas'] = int(G_viz.number_of_edges())
    except Exception:
        stats['num_nodos'] = 0
        stats['num_aristas'] = 0

    # distritos
    try:
        if G_viz_distritos is not None:
            stats['num_distritos'] = int(G_viz_distritos.number_of_nodes())
        else:
            # attempt count by node attribute
            stats['num_distritos'] = len({n for n, a in G_viz.nodes(data=True) if str(a.get('tipo','')).lower()=='distrito'})
    except Exception:
        stats['num_distritos'] = 0

    # especies
    try:
        stats['num_especies'] = len({n for n, a in G_viz.nodes(data=True) if str(a.get('tipo','')).lower()=='especie'})
    except Exception:
        stats['num_especies'] = 0

    # plantaciones: prefer counting rows from CSV (pandas) if available; otherwise fallback to graph-derived counts
    stats['num_plantaciones'] = 0

    # titulares and ubicaciones from CSV quick parse
    try:
        import pandas as pd
        df = pd.read_csv(csv_path, low_memory=False)
        # try common column names
        titular_cols = [c for c in df.columns if 'titular' in c.lower()]
        distrito_cols = [c for c in df.columns if 'distrito' in c.lower()]
        especie_cols = [c for c in df.columns if 'espec' in c.lower()]
        # set plantaciones count directly from dataframe
        try:
            stats['num_plantaciones'] = int(df.shape[0])
        except Exception:
            pass
        if titular_cols:
            stats['num_titulares'] = int(df[titular_cols[0]].dropna().astype(str).str.strip().nunique())
        else:
            stats['num_titulares'] = 0
        if distrito_cols:
            stats['num_ubicaciones'] = int(df[distrito_cols[0]].dropna().astype(str).str.strip().nunique())
        else:
            stats['num_ubicaciones'] = stats.get('num_distritos', 0)
        if especie_cols:
            stats['num_especies_csv'] = int(df[especie_cols[0]].dropna().astype(str).str.strip().nunique())
    except Exception as e:
        # pandas may be missing or CSV parse fail: fallback to csv module
        try:
            import csv
            with open(csv_path, newline='', encoding='utf-8') as fh:
                reader = csv.reader(fh)
                headers = next(reader)
                headers_lower = [h.lower() for h in headers]
                titular_idx = next((i for i, h in enumerate(headers_lower) if 'titular' in h), None)
                distrito_idx = next((i for i, h in enumerate(headers_lower) if 'distrito' in h), None)
                especie_idx = next((i for i, h in enumerate(headers_lower) if 'espec' in h), None)
                titulares = set()
                distritos = set()
                especies = set()
                row_count = 0
                for row in reader:
                    row_count += 1
                    if titular_idx is not None and titular_idx < len(row):
                        titulares.add(row[titular_idx].strip())
                    if distrito_idx is not None and distrito_idx < len(row):
                        distritos.add(row[distrito_idx].strip())
                    if especie_idx is not None and especie_idx < len(row):
                        especies.add(row[especie_idx].strip())
                stats['num_plantaciones'] = int(row_count)
                stats['num_titulares'] = int(len([t for t in titulares if t]))
                stats['num_ubicaciones'] = int(len([d for d in distritos if d])) if distritos else stats.get('num_distritos', 0)
                if especies:
                    stats['num_especies_csv'] = int(len([s for s in especies if s]))
        except Exception:
            stats.setdefault('num_titulares', 0)
            stats.setdefault('num_ubicaciones', stats.get('num_distritos', 0))

    # keep compatibility keys from existing grafo_stats.json
    stats.setdefault('num_plantaciones', stats.get('num_plantaciones', 0))
    stats.setdefault('num_nodos', stats.get('num_nodos', 0))
    stats.setdefault('num_aristas', stats.get('num_aristas', 0))

    out_file = datos / 'grafo_stats.json'
    try:
        with open(out_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        print('Wrote', out_file)
    except Exception as e:
        print('Error writing stats file:', e)
        return 1

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
