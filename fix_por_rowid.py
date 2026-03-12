"""
Script para eliminar filas duplicadas usando rowid (no id de columna)
en la tabla Monitoreo de Ventas.
"""
import sqlite3
import sys
sys.stdout.reconfigure(encoding='utf-8')

db_path = 'C:/Users/ewine/Documents/airtable_clone/data.db'
conn = sqlite3.connect(db_path)

# Ver las filas duplicadas con sus rowid reales
print("=== FILAS DUPLICADAS (con rowid real) ===")
rows = conn.execute('''
    SELECT rowid, id, "Nombre de la Venta", "Cliente"
    FROM "Monitoreo de Ventas"
    ORDER BY "Nombre de la Venta", id
''').fetchall()

# Agrupar por Nombre de la Venta
from collections import defaultdict
groups = defaultdict(list)
for rowid, id_, nombre, cliente in rows:
    groups[nombre].append((rowid, id_))

print("Grupos con >1 entrada:")
dups_rowids = []
for nombre, entries in groups.items():
    if len(entries) > 1:
        # Keep first rowid (smallest), delete the rest
        entries_sorted = sorted(entries, key=lambda x: x[0])
        to_keep = entries_sorted[0][0]
        to_delete = [e[0] for e in entries_sorted[1:]]
        dups_rowids.extend(to_delete)
        print(f"  '{nombre}' -> mantener rowid={to_keep}, eliminar rowids={to_delete}")

if dups_rowids:
    print(f"\nEliminando {len(dups_rowids)} filas duplicadas por rowid...")
    placeholders = ','.join(['?'] * len(dups_rowids))
    conn.execute(f'DELETE FROM "Monitoreo de Ventas" WHERE rowid IN ({placeholders})', dups_rowids)
    conn.commit()
    final = conn.execute('SELECT COUNT(*) FROM "Monitoreo de Ventas"').fetchone()[0]
    print(f"[OK] Monitoreo de Ventas ahora tiene {final} filas.")
else:
    print("No se encontraron duplicados por Nombre de la Venta.")

# Hacer lo mismo para TODAS las tablas
print("\n=== LIMPIEZA DE TODAS LAS TABLAS ===")
tables = conn.execute("SELECT name FROM system_tables").fetchall()
tables = [t[0] for t in tables]

for table in tables:
    if table == "Monitoreo de Ventas":
        continue  # Ya limpiada
    try:
        cols_info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        cols = [c[1] for c in cols_info if c[1].lower() != 'id']
        if not cols:
            continue
        
        before = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        
        # Get all rows with rowid
        col_select = ', '.join([f'"{c}"' for c in cols])
        all_rows = conn.execute(f'SELECT rowid, {col_select} FROM "{table}"').fetchall()
        
        seen = {}
        to_delete = []
        for row in all_rows:
            rowid = row[0]
            key = row[1:]  # All non-id values
            if key in seen:
                to_delete.append(rowid)
            else:
                seen[key] = rowid
        
        if to_delete:
            placeholders = ','.join(['?'] * len(to_delete))
            conn.execute(f'DELETE FROM "{table}" WHERE rowid IN ({placeholders})', to_delete)
            conn.commit()
        
        after = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        print(f"[{table}] {before} -> {after} filas | Eliminados: {before - after}")
    except Exception as e:
        print(f"[{table}] ERROR: {e}")

conn.close()
print("\n[LISTO] Limpieza completa.")
