# Asteroides cerca de la Tierra

Tablero en Streamlit con datos de la API NeoWs de la NASA: los asteroides que pasaron cerca de la Tierra en las últimas 4 semanas, con su tamaño, velocidad y distancia.

## Cómo correrlo

1. Saca una llave gratis en https://api.nasa.gov
2. Copia `secrets.toml.ejemplo` a `.streamlit/secrets.toml` y pon tu llave
3. `pip install -r requirements.txt`
4. `streamlit run app.py`

El archivo `.streamlit/secrets.toml` no se sube al repo (está en el `.gitignore`).
