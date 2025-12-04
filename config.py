import os
from dotenv import load_dotenv

load_dotenv()

# --- Configurações Gerais ---
API_KEY = os.getenv("API_KEY")
API_BASE_URL = os.getenv("API_BASE_URL")
USE_DATABASE = os.getenv('USE_DATABASE', 'True').lower() in ('true', '1', 't')

# --- Banco de Dados FONTE (Leitura: dados_mobilidade) ---
# Onde lemos a posição em tempo real e itinerários
DB_SOURCE_CONFIG = {
    'host': os.getenv('DB_SOURCE_HOST'),
    'database': os.getenv('DB_SOURCE_DATABASE'),
    'user': os.getenv('DB_SOURCE_USER'),
    'password': os.getenv('DB_SOURCE_PASSWORD'),
    'port': os.getenv('DB_SOURCE_PORT', '5432')
}

# --- Banco de Dados ALVO (Escrita: bdg) ---
# Onde salvamos o histórico de viagens
DB_TARGET_CONFIG = {
    'host': os.getenv('DB_TARGET_HOST'),
    'database': os.getenv('DB_TARGET_DATABASE'),
    'user': os.getenv('DB_TARGET_USER'),
    'password': os.getenv('DB_TARGET_PASSWORD'),
    'port': os.getenv('DB_TARGET_PORT', '5432')
}