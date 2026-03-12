# Guia de Despliegue - Ewinet Telecom

Para que puedas usar el programa desde tu teléfono y compartirlo con tu equipo, sigue estos pasos.

## Opción B: Despliegue en la Nube (Streamlit Cloud)
Esta es la mejor opción para entrar desde el teléfono con datos móviles desde cualquier lugar.

### 1. Preparar los archivos
He creado un archivo llamado `requirements.txt` en tu carpeta. Este archivo le dice a internet qué programas necesita para funcionar.

### 2. Subir a GitHub
1. Crea una cuenta en [GitHub](https://github.com/) si no tienes una.
2. Crea un nuevo "Repositorio" llamado `ventas-ewinet`.
3. Sube todos los archivos de la carpeta `airtable_clone` a ese repositorio.
   > [!WARNING]
   > Al subirlo a GitHub, el archivo `data.db` será la versión inicial. Si quieres que los datos se guarden de forma permanente para todo el equipo, te recomiendo contactarme para conectar una base de datos externa (como Supabase), ya que Streamlit Cloud borra los cambios en archivos locales al reiniciarse.

### 3. Conectar con Streamlit Cloud
1. Entra en [share.streamlit.io](https://share.streamlit.io/).
2. Haz clic en **"New app"**.
3. Selecciona tu repositorio `ventas-ewinet` y el archivo `app.py`.
4. ¡Listo! Te dará una URL (ej: `ewinet-ventas.streamlit.app`) que puedes abrir en tu teléfono.

---

## Mover a la Carpeta Compartida
Para que el equipo de ventas trabaje en la red local:
1. Copia la carpeta `airtable_clone` completa a la carpeta de ventas de la empresa.
2. Cada usuario que quiera usarlo en su PC debe tener Python instalado y correr:
   ```bash
   pip install streamlit pandas
   streamlit run app.py
   ```
3. Si lo corres tú en tu PC principal, los demás pueden entrar usando tu IP (ej: `http://192.168.1.50:8501`).

> [!TIP]
> Si prefieres que yo haga la conexión a una base de datos profesional para que no se pierdan datos en la nube, ¡avísame!
