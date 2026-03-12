import sqlite3
import pandas as pd

def check_db():
    db_path = 'C:/Users/ewine/Documents/airtable_clone/data.db'
    conn = sqlite3.connect(db_path)
    
    df = pd.read_sql_query('SELECT id, "Nombre de la Venta" FROM "Monitoreo de Ventas"', conn)
    print("Total rows:", len(df))
    
    duplicates = df[df.duplicated(subset=['Nombre de la Venta'], keep=False)]
    if duplicates.empty:
        print("No duplicates found in database.")
    else:
        print(f"Still duplicates in DB: {len(duplicates)} rows")
        sorted_dups = duplicates.sort_values('Nombre de la Venta')
        for name, group in sorted_dups.groupby('Nombre de la Venta'):
            print(f"--- {name} ---")
            print(group[['id']].to_string())
        
    conn.close()

if __name__ == "__main__":
    check_db()
