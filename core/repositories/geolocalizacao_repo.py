# core/repositories/geolocalizacao_repo.py
import psycopg2
from psycopg2.extras import RealDictCursor
from config import DB_SOURCE_CONFIG  # <--- IMPORTANTE: Usa config de LEITURA
import time
from queries.sql_queries import *

class GeolocalizacaoRepository:
    """Gerencia a leitura de dados brutos (Posição, Linhas, Terminais)."""
    def __init__(self):
        self.conn = None
        self.connected = False
    
    def conectar_banco(self):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Usa a configuração do banco FONTE (dados_mobilidade)
                self.conn = psycopg2.connect(**DB_SOURCE_CONFIG, cursor_factory=RealDictCursor)
                self.conn.autocommit = True
                self.connected = True
                print("✅ Conectado ao banco FONTE (dados_mobilidade)")
                return True
            except Exception as e:
                print(f"❌ Tentativa {attempt + 1}/{max_retries} - Erro conexão FONTE: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
        self.connected = False
        return False
    
    def verificar_conexao(self):
        try:
            if not self.connected or (self.conn and self.conn.closed):
                return self.conectar_banco()
            return True
        except Exception as e:
            self.connected = False
            return self.conectar_banco()

    # --- MÉTODOS DE CONSULTA (Mantidos iguais, apenas contexto de conexão mudou) ---

    def listar_linhas_ativas(self):
        if not self.verificar_conexao(): return []
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(LINHAS_ATIVAS)
                return [r['cd_linha'] for r in cursor.fetchall()]
        except Exception as e:
            print(f"❌ Erro listar linhas: {e}")
            return []

    def obter_sentidos_disponiveis(self, linha: str):
        if not self.verificar_conexao(): return []
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(SENTIDOS_LINHA, (linha,))
                return [r['lin_sentido'] for r in cursor.fetchall()]
        except: return []

    def obter_nome_operadora(self, id_operadora: int) -> str:
        if not id_operadora or not self.verificar_conexao(): return "Operadora não identificada"
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(NOME_OPERADORA, (id_operadora,))
                res = cursor.fetchone()
                return res['nm_operadora'] if res else "Desconhecida"
        except: return "Desconhecida"

    def obter_ultimas_posicoes_linha(self, linha: str) -> list:
        if not self.verificar_conexao(): return []
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(ULTIMAS_POSICOES, (linha,))
                return cursor.fetchall()
        except Exception as e:
            print(f"❌ Erro posições: {e}")
            return []

    def obter_terminal_partida(self, linha: str, sentido: str):
        if not self.verificar_conexao(): return None
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(TERMINAL_PARTIDA, (linha, sentido))
                return cursor.fetchone()
        except: return None
    
    def obter_terminal_chegada(self, linha: str, sentido: str):
        if not self.verificar_conexao(): return None
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(TERMINAL_CHEGADA, (linha, sentido))
                return cursor.fetchone()
        except: return None
    
    def obter_coordenadas_itinerario(self, linha: str, sentido: str):
        if not self.verificar_conexao(): return None
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(COORDENADAS_ITINERARIO, (linha, sentido))
                return cursor.fetchone()
        except: return None
    
    def verificar_se_dentro_terminal(self, latitude: float, longitude: float, id_area_controle: int):
        if not id_area_controle or not self.verificar_conexao(): return False
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(DENTRO_TERMINAL, (id_area_controle, longitude, latitude))
                res = cursor.fetchone()
                return res['dentro'] > 0 if res else False
        except: return False