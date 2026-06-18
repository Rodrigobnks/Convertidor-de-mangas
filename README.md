# PDF Manga a EPUB / Kindle

App de Streamlit para convertir PDFs de manga en EPUB optimizado para Kindle.

## Archivos importantes

- `app.py`: aplicación principal.
- `requirements.txt`: librerías necesarias.
- `.streamlit/config.toml`: configuración de Streamlit para permitir PDFs más grandes.

## Deploy

1. Sube estos archivos a un repositorio de GitHub.
2. Entra a Streamlit Community Cloud.
3. Crea una app nueva desde ese repositorio.
4. Usa `app.py` como archivo principal.

## Nota sobre AZW3

La conversión a AZW3 requiere Calibre / ebook-convert. En Streamlit Cloud normalmente no estará disponible.
La conversión EPUB sí debe funcionar.
