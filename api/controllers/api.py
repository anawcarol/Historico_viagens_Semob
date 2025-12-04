from flask import Flask, jsonify, request
from flask_restx import Api, fields
from functools import wraps
from core.services.processamento_service import ProcessamentoService
from config import API_KEY

# Cria a instância do processador (Service Layer)
processador = ProcessamentoService()

# Cria a aplicação Flask
app = Flask(__name__)

# --- Configuração de Segurança ---

# Decorator para verificação da API Key (aplicado nos controllers)
def api_key_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get('X-API-Key')
        if key and key == API_KEY:
            return f(*args, **kwargs)
        api.abort(401, 'Acesso não autorizado. Chave X-API-Key inválida ou ausente.')
    return decorated

# Configuração de autorização para Swagger
authorizations = {
    'apikey': {
        'type': 'apiKey',
        'in': 'header',
        'name': 'X-API-Key'
    }
}

# Configura a API do Flask-RESTX (API Orquestradora)
api = Api(
    app, 
    version='2.0.0', 
    title='API Monitoramento de Ônibus - SEMOB',
    description='API para monitoramento em tempo real de ônibus urbanos',
    doc='/docs/',
    default='Monitoramento',
    default_label='Endpoints de monitoramento de ônibus',
    authorizations=authorizations,
    security='apikey'
)

# --- Definição dos Modelos/Schemas (Usados globalmente pelo Swagger) ---

estatisticas_model = api.model('Estatisticas', {
    'aguardando_partida': fields.Integer(description='Veículos aguardando partida'),
    'chegou_terminal': fields.Integer(description='Veículos que chegaram no terminal'),
    'em_viagem': fields.Integer(description='Veículos em viagem'),
    'finalizadas': fields.Integer(description='Viagens finalizadas'),
    'saiu_terminal': fields.Integer(description='Veículos que saíram do terminal'),
    'total_veiculos': fields.Integer(description='Total de veículos monitorados')
})

veiculos_por_status_model = api.model('VeiculosPorStatus', {
    'AGUARDANDO PARTIDA': fields.List(fields.String, description='Lista de prefixos'),
    'CHEGOU NO TERMINAL': fields.List(fields.String, description='Lista de prefixos'),
    'EM VIAGEM': fields.List(fields.String, description='Lista de prefixos'),
    'SAIU DO TERMINAL': fields.List(fields.String, description='Lista de prefixos'),
    'VIAGEM FINALIZADA': fields.List(fields.String, description='Lista de prefixos')
})

evento_model = api.model('Evento', {
    'tipo': fields.String(description='Tipo do evento'),
    'descricao': fields.String(description='Descrição do evento'),
    'timestamp': fields.String(description='Timestamp do evento (ISO 8601)')
})

viagem_ativa_model = api.model('ViagemAtiva', {
    'prefixo': fields.String(description='Prefixo do veículo'),
    'linha': fields.String(description='Código da linha'),
    'sentido': fields.String(description='Sentido da viagem'),
    'operadora': fields.String(description='Nome da operadora'),
    'partida': fields.String(description='Timestamp da partida (ISO 8601)', required=False),
    'chegada': fields.String(description='Timestamp da chegada (ISO 8601)', required=False),
    'terminal_partida': fields.String(description='Terminal de partida'),
    'terminal_chegada': fields.String(description='Terminal de chegada'),
    'status': fields.String(description='Status atual da viagem'),
    'ultima_atualizacao': fields.String(description='Última atualização (YYYY-MM-DD HH:MM:SS)'),
    'ultima_latitude': fields.Float(description='Última latitude'),
    'ultima_longitude': fields.Float(description='Última longitude'),
    'eventos_recentes': fields.List(fields.Nested(evento_model), description='Eventos recentes')
})

monitoramento_response = api.model('MonitoramentoResponse', {
    'linha': fields.String(description='Código da linha'),
    'timestamp': fields.String(description='Timestamp da consulta (ISO 8601)'),
    'estatisticas': fields.Nested(estatisticas_model, description='Estatísticas da linha'),
    'veiculos_por_status': fields.Nested(veiculos_por_status_model, description='Veículos agrupados por status'),
    'viagens_ativas': fields.List(fields.Nested(viagem_ativa_model), description='Lista de viagens ativas')
})

health_response = api.model('HealthResponse', {
    'status': fields.String(description='Status da API'),
    'message': fields.String(description='Mensagem de status'),
    'timestamp': fields.String(description='Timestamp da verificação (ISO 8601)'),
    'database_connected': fields.Boolean(description='Status da conexão com o banco'),
    'total_veiculos_ativos': fields.Integer(description='Total de veículos ativos'),
    'total_linhas_rastreadas': fields.Integer(description='Total de linhas rastreadas')
})

terminal_detalhe_model = api.model('TerminalDetalhe', {
    'id_area_controle': fields.Integer(description='ID da área de controle (Polígono)'),
    'nm_area_controle': fields.String(description='Nome do terminal'),
    'latitude': fields.Float(description='Latitude central (se for área virtual)'),
    'longitude': fields.Float(description='Longitude central (se for área virtual)'),
    'raio_km': fields.Float(description='Raio de tolerância em km (se for área virtual)')
})

terminal_linha_sentido_response = api.model('TerminalLinhaSentidoResponse', {
    'linha': fields.String(description='Código da linha'),
    'sentido': fields.String(description='Sentido da linha (IDA, VOLTA, CIRCULAR)'),
    'tipo_linha': fields.String(description='Tipo de linha (IDA_VOLTA ou CIRCULAR)'),
    'terminal_partida': fields.Nested(terminal_detalhe_model, description='Detalhes do terminal de partida'),
    'terminal_chegada': fields.Nested(terminal_detalhe_model, description='Detalhes do terminal de chegada')
})

localizacao_detalhe_model = api.model('LocalizacaoDetalhe', {
    'prefixo': fields.String(description='Prefixo do veículo'),
    'linha': fields.String(description='Código da linha'),
    'sentido': fields.String(description='Sentido da posição reportada'),
    'status_atual': fields.String(description='Status atual da viagem'),
    'latitude': fields.Float(description='Última latitude'),
    'longitude': fields.Float(description='Última longitude'),
    'no_terminal_partida': fields.Boolean(description='Está dentro da geofence de Partida?'),
    'no_terminal_chegada': fields.Boolean(description='Está dentro da geofence de Chegada?'),
})

historico_detalhe_model = api.model('HistoricoDetalhe', {
    'prefixo': fields.String(description='Prefixo do veículo'),
    'sentido': fields.String(description='Sentido da viagem'),
    'terminal_partida': fields.String(description='Nome do terminal de partida'),
    'hora_partida': fields.String(description='Hora da partida (ISO 8601)', required=False),
    'terminal_chegada': fields.String(description='Nome do terminal de chegada'),
    'hora_chegada': fields.String(description='Hora da chegada (ISO 8601)', required=False),
    'status_atual': fields.String(description='Status atual da viagem (deve ser FINALIZADA ou AGUARDANDO PARTIDA)')
})


# --- Importação e Registro dos Namespaces (RESOLVE CIRCULAR IMPORT) ---
# Importa os namespaces APÓS todos os modelos serem definidos
from .monitoramento_controller import ns_monitoramento, ns_status_resumido, ns_veiculos
from .historico_controller import ns_historico
from .sistema_controller import ns_sistema, ns_debug

# Adiciona os namespaces à API principal
api.add_namespace(ns_monitoramento)
api.add_namespace(ns_status_resumido)
api.add_namespace(ns_veiculos)
api.add_namespace(ns_historico)
api.add_namespace(ns_sistema)
api.add_namespace(ns_debug)


# --- Rota Raiz (Home) ---
@app.route('/')
def home():
    """Retorna um resumo da API e links para a documentação."""
    return jsonify({
        "message": "API Monitoramento de Ônibus - SEMOB",
        "version": "2.0.0",
        "status": "operacional",
        "documentacao": "http://localhost:5000/docs/",
        "endpoints_principais": {
            "monitoramento_completo": "/monitoramento/<linha>",
            "status_resumido": "/status/<linha>",
            "historico_partida_chegada": "/historico/<linha>",
            "health_check": "/sistema/health",
            "linhas_rastreadas": "/sistema/linhas"
        },
        "exemplo_uso": "Use /monitoramento/2302 (com a chave X-API-Key no header)"
    })