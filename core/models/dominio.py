from datetime import datetime
from typing import Optional, List

class StatusViagem:
    AGUARDANDO_PARTIDA = "AGUARDANDO PARTIDA"
    EM_VIAGEM = "EM VIAGEM" 
    CHEGOU_TERMINAL = "CHEGOU NO TERMINAL"
    SAIU_TERMINAL = "SAIU DO TERMINAL"
    FINALIZADA = "VIAGEM FINALIZADA"

class EventoViagem:
    def __init__(self, tipo: str, descricao: str, timestamp: datetime):
        self.tipo = tipo
        self.descricao = descricao
        self.timestamp = timestamp

class HistoricoViagem:
    def __init__(self, prefixo: str, cd_linha: str, sentido: str):
        self.prefixo = prefixo
        self.cd_linha = cd_linha
        self.sentido = sentido
        
        # Dados Temporais
        self.partida: Optional[datetime] = None
        self.chegada: Optional[datetime] = None
        
        # Dados de Local
        self.terminal_partida: Optional[str] = None
        self.terminal_chegada: Optional[str] = None
        
        # Coordenadas
        self.latitude_partida: Optional[float] = None
        self.longitude_partida: Optional[float] = None
        self.latitude_chegada: Optional[float] = None
        self.longitude_chegada: Optional[float] = None
        
        # Estado
        self.ultima_posicao: Optional[dict] = None
        self.esta_no_terminal_partida = False
        self.esta_no_terminal_chegada = False
        self.status = StatusViagem.AGUARDANDO_PARTIDA
        self.ultima_atualizacao: Optional[datetime] = None
        self.veiculo_ativo = True
        self.operadora: str = "Operadora não identificada"
        
        # Estatísticas
        self.total_registros: int = 0  # [NOVO] Contador de pings
        
        # Logs
        self.historico_monitoramento: List[dict] = []
        self.eventos_recentes: List[EventoViagem] = []
        
    def adicionar_evento(self, tipo: str, descricao: str):
        evento = EventoViagem(tipo, descricao, datetime.now())
        self.eventos_recentes.append(evento)
        if len(self.eventos_recentes) > 10:
            self.eventos_recentes.pop(0)
        print(f"📝 EVENTO [{tipo}]: {descricao}")
        
    def adicionar_evento_partida(self, terminal: str, posicao: dict):
        self.partida = datetime.now()
        self.status = StatusViagem.SAIU_TERMINAL
        self.esta_no_terminal_partida = False
        descricao = f"Saiu do terminal {terminal}"
        self.adicionar_evento("SAIDA_TERMINAL", descricao)
        
    def adicionar_evento_chegada(self, terminal: str, posicao: dict):
        self.chegada = datetime.now()
        self.status = StatusViagem.CHEGOU_TERMINAL
        self.esta_no_terminal_chegada = True
        descricao = f"Chegou no terminal de destino {terminal}"
        self.adicionar_evento("CHEGADA_TERMINAL", descricao)
    
    def adicionar_registro_monitoramento(self, posicao: dict):
        # Incrementa o contador total
        self.total_registros += 1
        
        registro = {
            'timestamp': datetime.now(),
            'status': self.status,
            'latitude': posicao.get('latitude'),
            'longitude': posicao.get('longitude'),
            'velocidade': posicao.get('velocidade'),
            'sentido': posicao.get('sentido')
        }
        self.historico_monitoramento.append(registro)
        if len(self.historico_monitoramento) > 100:
            self.historico_monitoramento.pop(0)
    
    def obter_eventos_recentes_json(self) -> list:
        return [
            {
                'tipo': evento.tipo,
                'descricao': evento.descricao,
                'timestamp': evento.timestamp.isoformat()
            }
            for evento in self.eventos_recentes
        ]