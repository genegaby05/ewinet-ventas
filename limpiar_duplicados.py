"""
Script para limpiar duplicados existentes en data.db
Mantiene el registro con el id MAS BAJO de cada grupo de duplicados.
"""
import sqlite3
import sys

# Force UTF-8 output to avoid encoding errors in Windows PowerShell
sys.stdout.reconfigure(encoding='utf-8')

db_path = 'C:/Users/ewine/Documents/airtable_clone/data.db'
conn = sqlite3.connect(db_path)

# Get all user tables
tables = conn.execute("SELECT name FROM system_tables").fetchall()
tables = [t[0] for t in tables]

print(f"Tablas encontradas: {tables}\n")

total_removed = 0

for table in tables:
    try:
        # Get columns excluding 'id'
        cols_info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        cols = [c[1] for c in cols_info if c[1].lower() != 'id']
        
        if not cols:
            print(f"[{table}] Sin columnas para comparar. Saltando.")
            continue
        
        cols_str = ", ".join([f'"{c}"' for c in cols])
        
        # Count before
        before = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        
        # Delete duplicates keeping lowest id
        sql = f"""
            DELETE FROM "{table}"
            WHERE id NOT IN (
                SELECT MIN(id) FROM "{table}"
                GROUP BY {cols_str}
            )
        """
        conn.execute(sql)
        conn.commit()
        
        # Count after
        after = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        removed = before - after
        total_removed += removed
        
        print(f"[{table}] {before} filas → {after} filas | Duplicados eliminados: {removed}")
    
    except Exception as e:
        print(f"[{table}] ERROR: {e}")

conn.close()
print(f"\n[OK] Limpieza completada. Total duplicados eliminados: {total_removed}")
