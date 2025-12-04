import psycopg2
from psycopg2.extras import RealDictCursor
from config import DB_TARGET_CONFIG
from datetime import datetime
from queries.historico_queries import (
    UPSERT_VIAGEM, 
    SELECT_HISTORICO_POR_LINHA, 
    SELECT_HISTORICO_GERAL
)

class HistoricoRepository:
    def __init__(self):
        self.config = DB_TARGET_CONFIG

    def _get_connection(self):
        try:
            conn = psycopg2.connect(**self.config)
            conn.autocommit = True
            return conn
        except Exception as e:
            print(f"❌ Erro conexão banco HISTÓRICO: {e}")
            return None

    def salvar_viagem(self, dados_viagem: dict):
        if not dados_viagem.get('partida') or not dados_viagem.get('linha'):
            return

        conn = self._get_connection()
        if not conn: return

        try:
            chegada_val = dados_viagem.get('chegada')
            if not chegada_val or chegada_val.strip() == "":
                chegada_val = None
                status = "EM VIAGEM"
            else:
                status = "FINALIZADA"

            duracao = 0.0
            if chegada_val and dados_viagem.get('partida'):
                try:
                    dt_partida = datetime.fromisoformat(dados_viagem['partida'])
                    dt_chegada = datetime.fromisoformat(chegada_val)
                    duracao = round((dt_chegada - dt_partida).total_seconds() / 60, 2)
                except:
                    pass

            valores = (
                dados_viagem.get('prefixo'),
                dados_viagem.get('linha'),
                dados_viagem.get('sentido'),
                dados_viagem.get('operadora'),
                dados_viagem.get('partida'),
                chegada_val,
                dados_viagem.get('terminal_partida'),
                dados_viagem.get('terminal_chegada'),
                duracao,
                status,
                dados_viagem.get('latitude_partida'),
                dados_viagem.get('longitude_partida'),
                dados_viagem.get('latitude_chegada'),
                dados_viagem.get('longitude_chegada'),
                dados_viagem.get('total_registros', 0) # [NOVO]
            )

            with conn.cursor() as cursor:
                cursor.execute(UPSERT_VIAGEM, valores)

        except Exception as e:
            print(f"❌ Erro ao salvar no banco histórico: {e}")
        finally:
            if conn: conn.close()

    def obter_historico_linha(self, linha: str) -> list:
        conn = self._get_connection()
        if not conn: return []
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(SELECT_HISTORICO_POR_LINHA, (linha,))
                return cursor.fetchall()
        except Exception as e:
            print(f"❌ Erro ao ler histórico linha {linha}: {e}")
            return []
        finally:
            if conn: conn.close()

    def obter_historico_agrupado(self) -> dict:
        conn = self._get_connection()
        if not conn: return {}
        dados_agrupados = {}
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(SELECT_HISTORICO_GERAL)
                resultados = cursor.fetchall()
                for row in resultados:
                    linha = row['linha']
                    if linha not in dados_agrupados:
                        dados_agrupados[linha] = []
                    if row['chegada'] is None: row['chegada'] = ""
                    dados_agrupados[linha].append(row)
            return dados_agrupados
        except Exception as e:
            print(f"❌ Erro ao ler histórico geral: {e}")
            return {}
        finally:
            if conn: conn.close()