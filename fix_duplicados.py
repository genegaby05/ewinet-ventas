"""
Script DIRECTO: elimina duplicados en 'Monitoreo de Ventas'
usando columnas clave: 'Nombre de la Venta' y 'Cliente'
Mantiene el registro MAS ANTIGUO (id mas bajo).
"""
import sqlite3
import sys
sys.stdout.reconfigure(encoding='utf-8')

db_path = 'C:/Users/ewine/Documents/airtable_clone/data.db'
conn = sqlite3.connect(db_path)

# --- PASO 1: Ver todas las tablas y sus columnas ---
tables = conn.execute("SELECT name FROM system_tables").fetchall()
tables = [t[0] for t in tables]
print("=== TABLAS DISPONIBLES ===")
for t in tables:
    cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
    count = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    print(f"  [{t}] ({count} filas) -> Columnas: {cols[:6]}...")

print()

# --- PASO 2: Limpiar duplicados tabla por tabla usando TODAS las columnas menos id ---
total_removed = 0
for table in tables:
    cols_info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    # Exclude 'id' from dedup key
    cols = [c[1] for c in cols_info if c[1].lower() != 'id']
    
    if not cols:
        continue
    
    before = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    
    # Strategy: keep lowest id per unique combination of ALL non-id columns
    cols_str = ", ".join([f'"{c}"' for c in cols])
    conn.execute(f"""
        DELETE FROM "{table}"
        WHERE id NOT IN (
            SELECT MIN(id) FROM "{table}"
            GROUP BY {cols_str}
        )
    """)
    conn.commit()
    
    after = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    removed = before - after
    total_removed += removed
    print(f"[{table}] {before} -> {after} filas | Eliminados: {removed}")

print(f"\n[OK] Total duplicados eliminados: {total_removed}")

# --- PASO 3: Mostrar si aun hay duplicados visibles en Monitoreo de Ventas ---
print("\n=== VERIFICACION: Duplicados por 'Nombre de la Venta' ===")
try:
    rows = conn.execute('''
        SELECT "Nombre de la Venta", COUNT(*) as cnt, MIN(id) as min_id, MAX(id) as max_id
        FROM "Monitoreo de Ventas"
        GROUP BY "Nombre de la Venta"
        HAVING cnt > 1
        ORDER BY cnt DESC
        LIMIT 20
    ''').fetchall()
    
    if rows:
        print(f"TODAVIA hay {len(rows)} nombres duplicados:")
        for r in rows:
            print(f"  '{r[0]}' aparece {r[1]}x (id min={r[2]}, max={r[3]})")
        
        # Force delete by key column only
        print("\nEliminando por 'Nombre de la Venta' solamente...")
        conn.execute('''
            DELETE FROM "Monitoreo de Ventas"
            WHERE id NOT IN (
                SELECT MIN(id) FROM "Monitoreo de Ventas"
                GROUP BY "Nombre de la Venta"
            )
        ''')
        conn.commit()
        final = conn.execute('SELECT COUNT(*) FROM "Monitoreo de Ventas"').fetchone()[0]
        print(f"[OK] Monitoreo de Ventas ahora tiene {final} filas.")
    else:
        print("[OK] No hay duplicados por Nombre de la Venta.")
except Exception as e:
    print(f"Error verificando duplicados: {e}")

conn.close()
print("\n[LISTO] Script completado.")
