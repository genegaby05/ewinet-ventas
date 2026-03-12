import sqlite3
import pandas as pd
from datetime import datetime
import os
import shutil

class DatabaseManager:
    def __init__(self, db_path="data.db"):
        self.db_path = db_path
        self.upload_dir = "uploads"
        if not os.path.exists(self.upload_dir):
            os.makedirs(self.upload_dir)
        self._init_system_tables()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_system_tables(self):
        """Initializes tables to keep track of user-defined tables and fields."""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_tables (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_fields (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    table_id INTEGER,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    FOREIGN KEY (table_id) REFERENCES system_tables (id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL
                )
            """)

    def create_user_table(self, table_name, fields):
        """
        Creates a new user table.
        fields: list of dicts [{'name': 'col1', 'type': 'TEXT'}, ...]
        """
        with self._get_connection() as conn:
            # Register in system_tables
            cursor = conn.execute("INSERT INTO system_tables (name) VALUES (?)", (table_name,))
            table_id = cursor.lastrowid

            # Build SQL for the new table
            field_sqls = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
            for field in fields:
                field_sqls.append(f"\"{field['name']}\" {field['type']}")
                conn.execute(
                    "INSERT INTO system_fields (table_id, name, type) VALUES (?, ?, ?)",
                    (table_id, field['name'], field['type'])
                )
            
            sql = f"CREATE TABLE \"{table_name}\" ({', '.join(field_sqls)})"
            conn.execute(sql)

    def get_tables(self):
        """Lists all user tables."""
        with self._get_connection() as conn:
            tables = pd.read_sql("SELECT name FROM system_tables", conn)
            return tables

    # get_table_data is defined below with full ensure_id_column support

    def move_row_to_table(self, source_table, target_table, row_id_val, new_status):
        """Moves a row from one table to another, ensuring all data is preserved."""
        self.ensure_id_column(source_table)
        self.ensure_id_column(target_table)
        
        with self._get_connection() as conn:
            # 1. Find the actual rowid — robust regardless of 'id' column data type
            # Try exact match first, then cast-based match
            match = conn.execute(
                f"SELECT rowid FROM \"{source_table}\" WHERE id = ? OR CAST(id AS TEXT) = ? LIMIT 1",
                (row_id_val, str(row_id_val))
            ).fetchone()
            if not match:
                return False
            real_rowid = match[0]

            # 2. Get full row data by rowid
            cursor = conn.execute(f"SELECT * FROM \"{source_table}\" WHERE rowid = ?", (real_rowid,))
            row = cursor.fetchone()
            if not row:
                return False

            columns = [description[0] for description in cursor.description]
            row_dict = dict(zip(columns, row))
            if "Status Final" in row_dict:
                row_dict['Status Final'] = new_status

            # 3. Sync columns in target table
            target_cols = [c[1] for c in conn.execute(f"PRAGMA table_info(\"{target_table}\")").fetchall()]
            for col in columns:
                if col not in target_cols and col.lower() != 'id':
                    conn.execute(f"ALTER TABLE \"{target_table}\" ADD COLUMN \"{col}\" TEXT")

            # 4. Insert into target (manually assign id to prevent NULLs in non-AUTOINCREMENT schemas)
            new_target_cols = [c[1] for c in conn.execute(f"PRAGMA table_info(\"{target_table}\")").fetchall()]
            clean_row = {k: v for k, v in row_dict.items() if k in new_target_cols and k.lower() != 'id'}

            max_id = conn.execute(f"SELECT MAX(id) FROM \"{target_table}\"").fetchone()[0]
            clean_row['id'] = int(max_id or 0) + 1

            cols_str = ", ".join([f"\"{k}\"" for k in clean_row.keys()])
            placeholders = ", ".join(["?" for _ in clean_row])
            conn.execute(f"INSERT INTO \"{target_table}\" ({cols_str}) VALUES ({placeholders})", list(clean_row.values()))

            # 5. Delete from source by rowid — always works
            conn.execute(f"DELETE FROM \"{source_table}\" WHERE rowid = ?", (real_rowid,))
            return True

    def update_table_data(self, table_name, df):
        """Updates the table by merging changes from the provided dataframe based on the 'id' column."""
        if 'id' not in df.columns:
            # Fallback to replace if no ID
            with self._get_connection() as conn:
                df.to_sql(table_name, conn, if_exists='replace', index=False)
            return True
            
        with self._get_connection() as conn:
            # Get existing table columns to avoid errors
            cursor = conn.execute(f"PRAGMA table_info(\"{table_name}\")")
            existing_cols = [c[1] for c in cursor.fetchall()]
            
            # Filter df columns to those that exist in DB
            clean_df = df[[c for c in df.columns if c in existing_cols]]
            
            processed_ids = []
            for _, row in clean_df.iterrows():
                row_dict = row.to_dict()
                row_id = row_dict.pop('id')
                
                # Sanitize values: SQLite doesn't understand pandas NaT/NaN
                vals = [(None if pd.isna(v) else v) for v in row_dict.values()]
                
                # Robust check for new vs existing row
                is_new = pd.isna(row_id) or str(row_id).strip() == ""
                
                if is_new:
                    # Only insert truly new rows, generating ID explicitly
                    max_id = conn.execute(f"SELECT MAX(id) FROM \"{table_name}\"").fetchone()[0]
                    new_id = int(max_id or 0) + 1
                    row_dict['id'] = new_id
                    
                    # Resanitize vals because we added 'id'
                    vals = [(None if pd.isna(v) else v) for v in row_dict.values()]

                    cols_str = ", ".join([f"\"{k}\"" for k in row_dict.keys()])
                    placeholders = ", ".join(["?" for _ in row_dict])
                    cursor = conn.execute(f"INSERT INTO \"{table_name}\" ({cols_str}) VALUES ({placeholders})", vals)
                    processed_ids.append(new_id)
                else:
                    # Only UPDATE if the row actually exists in this table
                    # (it may have been moved away — in that case, do NOT reinsert it)
                    try:
                        int_id = int(float(row_id))
                    except:
                        continue
                    exists = conn.execute(
                        f"SELECT 1 FROM \"{table_name}\" WHERE id = ? OR CAST(id AS TEXT) = ? LIMIT 1",
                        (int_id, str(int_id))
                    ).fetchone()
                    if not exists:
                        # Row was deleted/moved — skip silently, do NOT reinsert
                        continue
                    update_str = ", ".join([f"\"{k}\" = ?" for k in row_dict.keys()])
                    conn.execute(f"UPDATE \"{table_name}\" SET {update_str} WHERE id = ?", vals + [int_id])
                    conn.execute(f"UPDATE \"{table_name}\" SET {update_str} WHERE id = ?", vals + [row_id])
                    try:
                        processed_ids.append(int(float(row_id))) # Handle string representations of numbers safely
                    except:
                        processed_ids.append(None) # Safety fallback
        return processed_ids

    def bulk_delete_rows(self, table_name, row_ids):
        """Deletes multiple rows at once."""
        if not row_ids:
            return False
        placeholders = ", ".join(["?" for _ in row_ids])
        sql = f"DELETE FROM \"{table_name}\" WHERE id IN ({placeholders})"
        with self._get_connection() as conn:
            conn.execute(sql, row_ids)
        return True

    def add_row(self, table_name, row_dict):
        with self._get_connection() as conn:
            if 'id' not in row_dict:
                max_id = conn.execute(f"SELECT MAX(id) FROM \"{table_name}\"").fetchone()[0]
                row_dict['id'] = int(max_id or 0) + 1

            cols = ", ".join([f"\"{k}\"" for k in row_dict.keys()])
            placeholders = ", ".join(["?" for _ in row_dict])
            sql = f"INSERT INTO \"{table_name}\" ({cols}) VALUES ({placeholders})"
            cursor = conn.execute(sql, list(row_dict.values()))
            return row_dict['id']

    def ensure_id_column(self, table_name):
        """Ensures the 'id' column exists as a primary key or unique identifier."""
        with self._get_connection() as conn:
            cols = [c[1].lower() for c in conn.execute(f"PRAGMA table_info(\"{table_name}\")").fetchall()]
            if 'id' not in cols:
                # This is tricky in SQLite. Simplest way for our use case is to recreate or add
                try:
                    conn.execute(f"ALTER TABLE \"{table_name}\" ADD COLUMN id INTEGER")
                    # Fill with sequence
                    conn.execute(f"UPDATE \"{table_name}\" SET id = rowid")
                except:
                    pass

    def get_table_data(self, table_name):
        """Returns all rows from the specified table as a pandas DataFrame."""
        self.ensure_id_column(table_name)
        with self._get_connection() as conn:
            return pd.read_sql_query(f"SELECT * FROM \"{table_name}\"", conn)

    def import_csv_to_table(self, table_name, csv_file):
        """Imports a CSV file and creates/updates a table with header sanitization."""
        # Try to read with multiple encodings
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
        except:
            df = pd.read_csv(csv_file, encoding='latin-1')

        # Robust Header Sanitization
        def clean(name):
            import re
            # Remove any non-standard/mangled chars but keep Spanish ones
            s = re.sub(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ\s:/()\-\.\$,%:@]', '', str(name)).strip()
            # If string is massive/repetitive (the previous disaster), just keep letters
            if len(s) > 100:
                s = re.sub(r'[áéíóúÁÉÍÓÚñÑ]', '', s).strip()
            return s

        df.columns = [clean(c) for c in df.columns]
        
        # Ensure ID column for internal tracking
        if 'id' not in [c.lower() for c in df.columns]:
            df.insert(0, 'id', range(1, len(df) + 1))
        
        with self._get_connection() as conn:
            df.to_sql(table_name, conn, if_exists='replace', index=False)
            # Register in system_tables if not exists
            exists = conn.execute("SELECT id FROM system_tables WHERE name = ?", (table_name,)).fetchone()
            if not exists:
                conn.execute("INSERT INTO system_tables (name) VALUES (?)", (table_name,))
        return True

    def save_uploaded_file(self, uploaded_file):
        """Saves an uploaded file to the uploads directory and returns the path."""
        if uploaded_file is None:
            return None
        
        file_path = os.path.join(self.upload_dir, uploaded_file.name)
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        return file_path

    def remove_duplicate_rows(self, table_name):
        """Removes duplicate rows (same data, different id) keeping the lowest id."""
        with self._get_connection() as conn:
            cursor = conn.execute(f"PRAGMA table_info(\"{table_name}\")") 
            cols = [c[1] for c in cursor.fetchall() if c[1].lower() != 'id']
            if not cols:
                return 0
            cols_str = ", ".join([f"\"{c}\"" for c in cols])
            sql = f"""
                DELETE FROM \"{table_name}\"
                WHERE id NOT IN (
                    SELECT MIN(id) FROM \"{table_name}\"
                    GROUP BY {cols_str}
                )
            """
            conn.execute(sql)
            return conn.total_changes

    def update_cell(self, table_name, row_id_col, row_id_val, target_col, new_val):
        """Updates a single cell in the database."""
        sql = f"UPDATE \"{table_name}\" SET \"{target_col}\" = ? WHERE \"{row_id_col}\" = ?"
        with self._get_connection() as conn:
            conn.execute(sql, (new_val, row_id_val))
        return True

    def delete_table(self, table_name):
        """Deletes a table and its system registration."""
        with self._get_connection() as conn:
            # 1. Drop the table
            conn.execute(f"DROP TABLE IF EXISTS \"{table_name}\"")
            # 2. Delete field registration
            conn.execute("DELETE FROM system_fields WHERE table_id IN (SELECT id FROM system_tables WHERE name = ?)", (table_name,))
            # 3. Delete table registration
            conn.execute("DELETE FROM system_tables WHERE name = ?", (table_name,))
        return True
