import streamlit as st
import pandas as pd
import os
from database import DatabaseManager
from auth import AuthManager

# Page Configuration
st.set_page_config(page_title="Ewinet Telecom - Base de Datos", page_icon="📊", layout="wide")

# Resolve absolute paths for assets
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSS_PATH = os.path.join(BASE_DIR, "styles.css")
LOGO_PATH = os.path.join(BASE_DIR, "logo.png")

# Load CSS
if os.path.exists(CSS_PATH):
    with open(CSS_PATH) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Initialize Managers
db = DatabaseManager("data.db")
auth = AuthManager("data.db")

# Session State for Auth
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "username" not in st.session_state:
    st.session_state.username = None

# --- AUTHENTICATION ---
if not st.session_state.authenticated:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, use_container_width=True)
    st.title("🛡️ Acceso Seguro - Ewinet Telecom")
    tab1, tab2 = st.tabs(["Iniciar Sesión", "Registrarse"])
    
    with tab1:
        with st.form("login_form"):
            user = st.text_input("Usuario", key="login_user")
            pwd = st.text_input("Contraseña", type="password", key="login_pwd")
            if st.form_submit_button("Entrar", use_container_width=True):
                if auth.login(user, pwd):
                    st.session_state.authenticated = True
                    st.session_state.username = user
                    st.rerun()
                else:
                    st.error("Credenciales incorrectas")
                
    with tab2:
        with st.form("register_form"):
            new_user = st.text_input("Nuevo Usuario")
            new_pwd = st.text_input("Nueva Contraseña", type="password")
            if st.form_submit_button("Crear Cuenta", use_container_width=True):
                if auth.register_user(new_user, new_pwd):
                    st.success("Usuario creado con éxito. Ya puedes iniciar sesión.")
                else:
                    st.error("El usuario ya existe o hubo un error.")

# --- MAIN APP ---
else:
    if os.path.exists(LOGO_PATH):
        st.sidebar.image(LOGO_PATH, use_container_width=True)
    st.sidebar.title(f"Hola, {st.session_state.username}")
    if st.sidebar.button("Cerrar Sesión"):
        st.session_state.authenticated = False
        st.rerun()

    st.sidebar.divider()

    # Sidebar: List Tables
    st.sidebar.subheader("Tus Bases de Datos")
    tables_df = db.get_tables()
    
    if tables_df.empty:
        st.sidebar.info("No tienes tablas aún.")
        selected_table = None
    else:
        selected_table = st.sidebar.selectbox("Seleccionar Tabla", tables_df['name'].tolist())
    
    st.sidebar.divider()
    
    # --- GLOBAL TOOLS (Always visible) ---
    
    # Sidebar: Table Management
    with st.sidebar.expander("⚙️ Mantenimiento de Tablas"):
        st.warning("⚠️ ¡Atención! Eliminar una tabla es permanente.")
        # We use tables_df here which is defined at line 74
        t_list = tables_df['name'].tolist() if not tables_df.empty else []
        if t_list:
            table_to_del = st.selectbox("Selecciona tabla para eliminar:", t_list, key="del_tab_sel")
            # Security text confirmation
            confirm_name = st.text_input(f"Escribe '{table_to_del}' para confirmar:")
            
            if st.button("🔴 ELIMINAR TABLA", type="primary", use_container_width=True):
                if confirm_name == table_to_del:
                    try:
                        db.delete_table(table_to_del)
                        st.success(f"Tabla '{table_to_del}' eliminada correctamente.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al eliminar: {e}")
                else:
                    st.error("El nombre no coincide. No se eliminó nada.")
        else:
            st.info("No hay tablas para eliminar.")

    # Sidebar: Create New Table
    with st.sidebar.expander("➕ Nueva Tabla"):
        new_table_name = st.text_input("Nombre de la tabla")
        num_fields = st.number_input("Número de campos", min_value=1, step=1, value=1)
        
        fields = []
        for i in range(int(num_fields)):
            col1, col2 = st.columns(2)
            f_name = col1.text_input(f"Nombre campo {i+1}")
            f_type = col2.selectbox(f"Tipo {i+1}", ["TEXT", "INTEGER", "REAL", "TIMESTAMP"], key=f"type_{i}")
            if f_name:
                fields.append({"name": f_name, "type": f_type})
        
        if st.button("Crear Tabla"):
            if new_table_name and fields:
                try:
                    db.create_user_table(new_table_name, fields)
                    st.success(f"Tabla '{new_table_name}' creada!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
            else:
                st.warning("Completa el nombre y campos.")

    # Sidebar: Import CSV
    with st.sidebar.expander("📥 Importar desde Airtable (CSV)"):
        import_table_name = st.text_input("Nombre de la nueva tabla", key="import_name")
        uploaded_file = st.file_uploader("Sube tu archivo CSV", type="csv")
        
        if st.button("Empezar Importación"):
            if import_table_name and uploaded_file:
                try:
                    with st.spinner("Importando datos..."):
                        db.import_csv_to_table(import_table_name, uploaded_file)
                        st.success(f"¡Éxito! Tabla '{import_table_name}' creada.")
                        st.rerun()
                except Exception as e:
                    st.error(f"Error en importación: {e}")
            else:
                st.warning("Escribe un nombre y sube el archivo.")

    if selected_table:
        # --- TAB MANAGEMENT ---
        st.title(f"📋 {selected_table}")
        
        data = db.get_table_data(selected_table)

        # Helper for Checkboxes
        def is_checkbox_col(col_name, df_slice):
            if col_name not in df_slice.columns:
                return False
            # Explicitly exclude date columns from being treated as checkboxes
            if is_date_col(col_name):
                return False
                
            unique_v = [str(x).lower().strip() for x in df_slice[col_name].dropna().unique()]
            is_checkbox = any(v in ['checked', '1', 'true', 'sí', 'si', '✅', 'x'] for v in unique_v) 
            return is_checkbox or col_name.lower() in ['contrato', 'documentos', 'verificado', 'pagado']
        
        # Robust Date Parsing for Spanish
        def flexible_date_parse(val):
            if pd.isna(val) or str(val).strip() == "": return pd.NaT
            val_str = str(val).lower()
            months = {
                "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
                "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
                "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12"
            }
            # Handle "11 de febrero de 2026"
            for m_name, m_num in months.items():
                if m_name in val_str:
                    import re
                    # Replace " de [mes] de " with /[num]/
                    val_str = re.sub(rf'\s+de\s+{m_name}\s+de\s+', f'/{m_num}/', val_str)
                    # Also handle simple "20 de mayo" (current year)
                    val_str = val_str.replace(f" de {m_name}", f"/{m_num}")
            
            # Try standard parsing
            try:
                return pd.to_datetime(val_str, dayfirst=True, errors='coerce')
            except:
                return pd.NaT

        # Helper for Dates
        def is_date_col(col_name):
            low = col_name.lower().strip()
            return any(k in low for k in ["fecha", "solicitud", "instalación", "instalacion", "inicio", "retiro", "date", "created"])

        # Helper for Categorical (Dropdowns)
        def get_categorical_config(df):
            config = {}
            for col in df.columns:
                unique_vals = df[col].dropna().unique().tolist()
                low_col = col.lower().strip()
                # Broaden detection: if name is special or few unique vals (categorical)
                is_status = any(k in low_col for k in ["status", "estado", "etapa", "prioridad", "priorid", "priorit", "estatus"])
                if is_status or (0 < len(unique_vals) < 25):
                    options = sorted([str(x).strip() for x in unique_vals if str(x).strip() != ""], key=str.lower)
                    if "" not in options: options.insert(0, "")
                    config[col] = options
            return config

        # 1. SEARCH & FILTERS
        col_search, _ = st.columns([2, 1])
        with col_search:
            search_query = st.text_input("🔍 Buscar en toda la tabla...", placeholder="Ej: Nombre, Ciudad, Status...")
        
        filtered_data = data.copy()
        
        # Main Area Filters (Restored to original location)
        cat_options_map = get_categorical_config(data)
        if cat_options_map:
            with st.expander("🎯 Filtros por Columna", expanded=True):
                cols = st.columns(len(cat_options_map) if len(cat_options_map) < 4 else 4)
                for i, (col, options) in enumerate(cat_options_map.items()):
                    with cols[i % 4]:
                        selected_options = st.multiselect(f"Filtrar {col}", options, key=f"filter_{selected_table}_{col}")
                        if selected_options:
                            if "" in selected_options:
                                filtered_data = filtered_data[filtered_data[col].isin(selected_options) | filtered_data[col].isna() | (filtered_data[col] == "")]
                            else:
                                filtered_data = filtered_data[filtered_data[col].isin(selected_options)]

        if search_query:
            mask = filtered_data.astype(str).apply(lambda x: x.str.contains(search_query, case=False)).any(axis=1)
            filtered_data = filtered_data[mask]

        # 2. MAIN GRID
        st.subheader("Vista de Cuadrícula")
        
        # Pre-process data:
        # IMPORTANT: Work on full 'data' (not filtered) so that all rows have their 'id'
        # and won't be re-inserted as new records on save. Filtering is for display only.
        grid_data = data.copy()
        
        # Apply search/category filter for display (mask, not subset)
        if search_query:
            mask = grid_data.astype(str).apply(lambda x: x.str.contains(search_query, case=False, na=False)).any(axis=1)
            grid_data = grid_data[mask]
        
        # Apply category filters
        for col_f, sel_opts in [(col, st.session_state.get(f"filter_{selected_table}_{col}", [])) for col in cat_options_map]:
            if sel_opts:
                if "" in sel_opts:
                    grid_data = grid_data[grid_data[col_f].isin(sel_opts) | grid_data[col_f].isna() | (grid_data[col_f] == "")]
                else:
                    grid_data = grid_data[grid_data[col_f].isin(sel_opts)]
        
        if "🗑️" not in grid_data.columns:
            grid_data.insert(0, "🗑️", False)
        
        if 'id' not in grid_data.columns:
            grid_data['id'] = grid_data.index
        
        # Identify checkbox columns
        checkbox_cols = [c for c in data.columns if is_checkbox_col(c, data)]
        for col in checkbox_cols:
            if col in grid_data.columns:
                def to_bool(x):
                    s = str(x).lower().strip()
                    return s in ['checked', '1', 'true', 'sí', 'si', '✅', 'x']
                grid_data[col] = grid_data[col].apply(to_bool)
        
        # Date Parsing
        for col in data.columns:
            if is_date_col(col):
                if col in grid_data.columns:
                    grid_data[col] = grid_data[col].apply(flexible_date_parse)

        # Automatic Sorting by Date (Oldest First)
        date_cols = [c for c in data.columns if is_date_col(c)]
        if date_cols and not grid_data.empty:
            # We sort by the first date column detected
            grid_data = grid_data.sort_values(by=date_cols[0], ascending=True, na_position='first')
        
        if "Status Final" in grid_data.columns:
            grid_data["Status Final"] = grid_data["Status Final"].fillna("")

        # Dynamic Column Configuration
        cat_options_map = get_categorical_config(data)
        col_config = {
            "🗑️": st.column_config.CheckboxColumn("🗑️", help="Eliminar", width="small"),
            "id": st.column_config.NumberColumn("ID", disabled=True, width="small")
        }
        
        for col in data.columns:
            if col.lower().strip() in ['id', '🗑️']: continue
            
            if is_date_col(col):
                col_config[col] = st.column_config.DateColumn(col, format="DD/MM/YYYY")
            elif col in checkbox_cols:
                col_config[col] = st.column_config.CheckboxColumn(col)
            elif col in cat_options_map:
                col_config[col] = st.column_config.SelectboxColumn(col, options=cat_options_map[col])
            else:
                col_config[col] = st.column_config.TextColumn(col)
        
        # No special config for Status Final here to avoid confusion with the manual move tool

        edited_df = st.data_editor(
            grid_data, 
            use_container_width=True, 
            key=f"grid_{selected_table}",
            hide_index=False,
            num_rows="dynamic",
            column_config=col_config
        )
        
        # ── BOTONES DE ACCIÓN ──────────────────────────────────────────────
        col_save, col_del_chk, col_del_id = st.columns([1, 2, 2])

        with col_save:
            save_clicked = st.button("💾 Guardar Cambios", use_container_width=True)

        # --- Eliminar por checkbox 🗑️ ---
        with col_del_chk:
            to_delete_ids = []
            if "🗑️" in edited_df.columns and "id" in edited_df.columns:
                to_delete_ids = edited_df[edited_df["🗑️"] == True]['id'].dropna().astype(int).tolist()
            if "id" in grid_data.columns and "id" in edited_df.columns:
                remaining_ids = edited_df['id'].dropna().astype(int).tolist()
                original_ids  = grid_data['id'].dropna().astype(int).tolist()
                to_delete_ids += [i for i in original_ids if i not in remaining_ids]
            to_delete_ids = list(set(to_delete_ids))
            if to_delete_ids:
                if st.button(f"🗑️ Eliminar seleccionados ({len(to_delete_ids)})",
                             type="primary", use_container_width=True):
                    db.bulk_delete_rows(selected_table, to_delete_ids)
                    st.success(f"¡{len(to_delete_ids)} registros eliminados!")
                    st.rerun()
            else:
                st.info("Marca el checkbox 🗑️ de una fila para eliminarla")

        # --- Eliminar directamente por ID (sin marcar checkbox) ---
        with col_del_id:
            with st.expander("🔴 Eliminar registro por ID"):
                st.caption("Escribe el ID del registro que quieres borrar")
                ids_text = st.text_input("IDs a eliminar (separados por coma)",
                                         placeholder="ej: 5, 12, 39",
                                         key=f"direct_del_{selected_table}")
                if st.button("🗑️ ELIMINAR AHORA", type="primary",
                             use_container_width=True, key=f"btn_direct_del_{selected_table}"):
                    try:
                        ids_to_del = [int(x.strip()) for x in ids_text.split(",") if x.strip().isdigit()]
                        if ids_to_del:
                            db.bulk_delete_rows(selected_table, ids_to_del)
                            st.success(f"Eliminados: {ids_to_del}")
                            st.rerun()
                        else:
                            st.warning("Escribe al menos un ID valido.")
                    except Exception as e:
                        st.error(f"Error: {e}")

        if save_clicked:
            # Convert booleans and dates back to strings before saving
            save_df = edited_df.copy()
            # CRITICAL: Always remove the temporary UI column before saving to DB
            if "🗑️" in save_df.columns:
                save_df = save_df.drop(columns=["🗑️"])
            
            # Revert transformations back to DB-friendly strings
            for col in save_df.columns:
                if is_checkbox_col(col, data):
                    save_df[col] = save_df[col].apply(lambda x: 'checked' if x is True else '')
                elif is_date_col(col):
                    save_df[col] = pd.to_datetime(save_df[col], errors='ignore').apply(
                        lambda x: x.strftime('%Y-%m-%d') if pd.notnull(x) and hasattr(x, 'strftime') else x
                    )
            
            # --- FINALLY BATCH SAVE ALL OTHER CHANGES ---
            processed_ids = db.update_table_data(selected_table, save_df) 
            
            st.success("¡Cambios guardados!")
            st.rerun()
        
        # ── MOVER REGISTRO A OTRA TABLA ────────────────────────────────────
        st.divider()
        with st.expander("🔀 Mover registro a otra tabla", expanded=False):
            st.caption("Selecciona el registro y la tabla de destino. El registro será eliminado de esta tabla y copiado a la nueva.")

            move_target_map = {
                "no cerrado  → Clientes No Cerrados":       ("no cerrado",  "Clientes No Cerrados"),
                "negociacion → Prospecto Clientes":         ("negociacion", "Prospecto Clientes"),
                "activo      → Clientes Activos":           ("activo",      "Clientes Activos"),
                "retirado    → Retiros de Clientes Ewinet": ("retirado",    "Retiros de Clientes Ewinet"),
            }

            col_m1, col_m2, col_m3 = st.columns([2, 2, 1])

            with col_m1:
                # Build name→id map from full data
                if not data.empty and 'id' in data.columns:
                    # Use first non-id column as display name
                    display_col = next((c for c in data.columns if c.lower() != 'id'), None)
                    if display_col:
                        name_id_map = {
                            f"[ID {int(r['id'])}] {str(r[display_col])[:60]}": int(r['id'])
                            for _, r in data.iterrows()
                            if not pd.isna(r['id'])
                        }
                        chosen_label = st.selectbox("Selecciona el registro a mover:",
                                                    ["-- Elige --"] + list(name_id_map.keys()),
                                                    key=f"move_sel_{selected_table}")
                    else:
                        chosen_label = "-- Elige --"
                        name_id_map = {}
                else:
                    chosen_label = "-- Elige --"
                    name_id_map = {}

            with col_m2:
                chosen_dest = st.selectbox("Mover a estado / tabla:",
                                           list(move_target_map.keys()),
                                           key=f"move_dest_{selected_table}")

            with col_m3:
                st.write("")
                st.write("")
                do_move = st.button("🔀 MOVER", type="primary",
                                    use_container_width=True,
                                    key=f"do_move_{selected_table}")

            if do_move:
                if chosen_label == "-- Elige --":
                    st.warning("Selecciona un registro primero.")
                else:
                    move_row_id = name_id_map[chosen_label]
                    new_st_val, raw_dest = move_target_map[chosen_dest]
                    existing_tables_now = db.get_tables()['name'].tolist()
                    dest_table = next((t for t in existing_tables_now if t.strip() == raw_dest), raw_dest)

                    # Create dest table if needed
                    if dest_table not in existing_tables_now:
                        fields = [{"name": c, "type": "TEXT"} for c in data.columns if c.lower() != 'id']
                        db.create_user_table(dest_table, fields)

                    if db.move_row_to_table(selected_table, dest_table, move_row_id, new_st_val):
                        st.success(f"¡Registro movido a '{dest_table}' con estado '{new_st_val}'!")
                        st.rerun()
                    else:
                        st.error(f"No se encontró el registro con ID {move_row_id} en esta tabla.")

        # 3. ADD RECORD & DETAIL VIEW
        st.divider()
        col_add, col_ficha = st.columns([1, 1])

        with col_add:
            st.subheader("➕ Agregar Registro")
            with st.expander("Abrir formulario de nuevo cliente"):
                with st.form(f"add_form_{selected_table}"):
                    new_row = {}
                    file_uploaders = {}
                    for col in data.columns:
                        if col.lower() == 'id' or col == "🗑️": continue
                        
                        low_col = col.lower().strip()
                        
                        # Type Detection Logic
                        if any(k in low_col for k in ["foto", "cedula", "rif", "mercantil", "documento", "archivo"]) and "checked" not in low_col and low_col != "documentos":
                             file_uploaders[col] = st.file_uploader(f"Subir {col}", type=["jpg", "png", "jpeg", "pdf"], key=f"add_{col}")
                        elif is_checkbox_col(col, data):
                            new_row[col] = st.checkbox(f"{col}", key=f"add_chk_{col}")
                        elif is_date_col(col):
                            new_row[col] = st.date_input(f"{col}", key=f"add_date_{col}", value=None)
                        elif col in cat_options_map:
                            new_row[col] = st.selectbox(f"{col}", options=cat_options_map[col], key=f"add_sel_{col}")
                        else:
                            new_row[col] = st.text_input(f"{col}", key=f"add_txt_{col}")
                    
                    if st.form_submit_button("Guardar en Base de Datos"):
                        for c_col, file in file_uploaders.items():
                            if file:
                                saved_path = db.save_uploaded_file(file)
                                new_row[c_col] = saved_path
                            else:
                                new_row[c_col] = ""
                        
                        # Data conversion for saving
                        for col_name in list(new_row.keys()):
                            if is_checkbox_col(col_name, data):
                                new_row[col_name] = 'checked' if new_row[col_name] else ''
                            elif is_date_col(col_name) and new_row[col_name]:
                                new_row[col_name] = new_row[col_name].strftime("%Y-%m-%d")

                        if any(str(v).strip() != "" for v in new_row.values()):
                            new_row_id = db.add_row(selected_table, new_row)
                            st.success("¡Registro añadido con éxito!")
                            st.rerun()

        with col_ficha:
            st.subheader("🔍 Detalle (Ficha del Cliente)")
            
            if not filtered_data.empty:
                options = range(len(filtered_data))
                def get_label(i):
                    val = filtered_data.iloc[i, 0]
                    return f"Registro: {val}"
                
                selected_rec_idx = st.selectbox("Selecciona un cliente para ver detalles:", options, format_func=get_label)
                
                if selected_rec_idx is not None:
                    record = filtered_data.iloc[selected_rec_idx]
                
                with st.container(border=True):
                    st.markdown(f"### 📋 Ficha de: {record.iloc[0]}")
                    
                    # Robust ID for movement
                    row_id_val = record.get('id')

                    # --- DETAILS ---
                    st.markdown("---")

                    for col, val in record.items():
                        if col.lower() in ['status final', 'id', '🗑️']: continue 
                        st.markdown(f"**{col}**")
                        val_str = str(val) if val is not None else ""
                        low_col = col.lower()
                        
                        if is_checkbox_col(col, data):
                            is_checked = (val_str == 'checked')
                            new_val = st.checkbox("Marcado", value=is_checked, key=f"chk_f_{col}_{selected_rec_idx}")
                            if new_val != is_checked:
                                db.update_cell(selected_table, row_id_col, row_id_val, col, 'checked' if new_val else '')
                                st.rerun()
                            continue

                        is_file_field = any(k in low_col for k in ["foto", "cedula", "rif", "mercantil", "documento", "archivo"])

                        # Improved URL extraction (Airtable format: "file.png (http...)")
                        import re
                        urls = re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', val_str)
                        local_paths = [val_str] if val_str.startswith("uploads") else []
                        
                        all_files = urls + local_paths
                        
                        if all_files:
                            for file_path in all_files:
                                ext = file_path.split('.')[-1].lower().split('?')[0].strip(')')
                                if any(e in ext for e in ["jpg", "jpeg", "png", "webp"]) or "airtable" in file_path:
                                    st.image(file_path, caption=f"Vista previa de {col}", use_container_width=True)
                                    st.markdown(f"🔗 [Ver imagen completa]({file_path})")
                                elif "pdf" in ext:
                                    st.markdown(f"📄 [Abrir PDF en pestaña nueva]({file_path})")
                                    if file_path.startswith("uploads"):
                                        with open(file_path, "rb") as f:
                                            st.download_button(f"📥 Descargar {os.path.basename(file_path)}", f, key=f"dl_{file_path}_{col}")
                                else:
                                    st.markdown(f"📎 [Archivo detectado]({file_path})")
                        elif is_file_field:
                            st.write("⚠️ Sin archivo cargado.")
                        else:
                            st.info(val_str)

                        # Option to Update (only if it's a designated file field)
                        if is_file_field:
                            new_file = st.file_uploader(f"Actualizar {col}", type=["jpg", "png", "jpeg", "pdf"], key=f"up_{col}_{selected_rec_idx}")
                            if new_file:
                                if st.button(f"💾 Guardar Nuevo {file_path if 'file_path' in locals() else col}", key=f"btn_{col}_{selected_rec_idx}"):
                                    saved_path = db.save_uploaded_file(new_file)
                                    db.update_cell(selected_table, row_id_col, row_id_val, col, saved_path)
                                    st.success(f"¡{col} actualizado!")
                                    st.rerun()
            else:
                st.info("👆 Selecciona una fila en la tabla de arriba para ver toda su información aquí verticalmente.")

