# English Camp: actividad online + test

## En tu computadora (Python 3.10+)
    pip install -r requirements.txt
    streamlit run app.py

- Actividad: http://localhost:8501/activity
- Test:      http://localhost:8501/test
- Profesores: http://localhost:8501/teachers  (clave inicial: camp2026)

Alumnos en la misma red Wi-Fi: usen la "Network URL" que muestra la terminal.

## En internet (Streamlit Community Cloud)
1. Sube esta carpeta a un repositorio de GitHub.
2. En share.streamlit.io crea la app apuntando a `app.py`.
3. En Settings > Secrets pega el contenido de `.streamlit/secrets.toml.example` con tus datos.

IMPORTANTE: en la nube el archivo SQLite se borra cuando la app se reinicia.
Para no perder respuestas, crea una base Postgres (Supabase o Neon), define
DATABASE_URL en Secrets y quita el "#" de psycopg2-binary en requirements.txt.
Las tablas se crean solas.

## Uso
- Calificar en la app: Teachers > Calificar.
- Calificar en papel: Teachers > Imprimir / Exportar > PDF en blanco, o respuestas en PDF.
- Cambiar banner, colores, frases, palabras y rúbrica: Teachers > Diseño > Guardar.
