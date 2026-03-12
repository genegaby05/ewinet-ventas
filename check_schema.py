import sqlite3

conn = sqlite3.connect('C:/Users/ewine/Documents/airtable_clone/data.db')
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
print("Tables:", tables)

for t in tables:
    name = t[0]
    if name.startswith('sqlite') or name.startswith('system'):
        continue
    print(f"\n--- Schema for {name} ---")
    cursor.execute(f"PRAGMA table_info(\"{name}\")")
    print(cursor.fetchall())
    
    cursor.execute(f"SELECT id, COUNT(*) FROM \"{name}\" GROUP BY id HAVING COUNT(*) > 1")
    dups = cursor.fetchall()
    print(f"Duplicate IDs: {dups}")
    
    cursor.execute(f"SELECT COUNT(*) FROM \"{name}\"")
    total = cursor.fetchone()[0]
    print(f"Total rows: {total}")
    
    # Check for rows with NULL id
    cursor.execute(f"SELECT COUNT(*) FROM \"{name}\" WHERE id IS NULL")
    null_ids = cursor.fetchone()[0]
    print(f"Rows with NULL id: {null_ids}")
