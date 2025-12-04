from flask_restx import Namespace, Resource
from datetime import datetime
# Importa o API principal, as dependências e os modelos do api.py
from .api import (
    api, 
    api_key_required, 
    processador, 
    monitoramento_response, 
    estatisticas_model,
    veiculos_por_status_model
)

# Namespace para o endpoint principal de monitoramento (/monitoramento/)
ns_monitoramento = api.namespace('monitoramento', description='Operações de monitoramento em tempo real')

@ns_monitoramento.route('/<string:linha>')
@api.doc(params={'linha': 'Código da linha (ex: 2302)'})
class MonitoramentoLinha(Resource):
    @api_key_required
    @api.marshal_with(monitoramento_response)
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna o monitoramento completo da linha especificada, incluindo estatísticas e viagens ativas.')
    def get(self, linha):
        """Retorna o monitoramento COMPLETO no formato padronizado"""
        try:
            # 1. Processa as últimas posições do banco para atualizar o estado dos veículos em memória
            processador.processar_posicoes_linha(linha)
            
            # 2. Obtém os dados formatados
            estatisticas = processador.obter_estatisticas_linha(linha)
            viagens_ativas = processador.obter_viagens_ativas_json(linha)
            
            response_data = {
                "linha": linha,
                "timestamp": datetime.now().isoformat(),
                "estatisticas": estatisticas['estatisticas'],
                "veiculos_por_status": estatisticas['veiculos_por_status'],
                "viagens_ativas": viagens_ativas
            }
            
            print(f"✅ Monitoramento da linha {linha}: {len(viagens_ativas)} viagens ativas")
            return response_data
            
        except Exception as e:
            print(f"❌ ERRO no monitoramento da linha {linha}: {str(e)}")
            api.abort(500, str(e))

# Namespace para endpoints de status resumido (/status/)
ns_status_resumido = api.namespace('status', description='Estatísticas rápidas por status da linha')

@ns_status_resumido.route('/<string:linha>')
@api.doc(params={'linha': 'Código da linha (ex: 2302)'})
class StatusLinha(Resource):
    @api_key_required
    @api.marshal_with(estatisticas_model, skip_none=True) # Usa o modelo de estatísticas
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna apenas as estatísticas de status (AGUARDANDO_PARTIDA, EM_VIAGEM, etc.) da linha.')
    def get(self, linha):
        """Retorna apenas as estatísticas de status da linha"""
        try:
            processador.processar_posicoes_linha(linha)
            estatisticas = processador.obter_estatisticas_linha(linha)
            
            return {
                "linha": linha,
                "timestamp": datetime.now().isoformat(),
                "estatisticas": estatisticas['estatisticas']
            }
        except Exception as e:
            api.abort(500, str(e))

# Namespace para veículos por status (/veiculos/)
ns_veiculos = api.namespace('veiculos', description='Lista de veículos filtrados por status')

@ns_veiculos.route('/<string:linha>/<string:status>')
@api.doc(params={
    'linha': 'Código da linha (ex: 2302)',
    'status': 'Status do veículo (AGUARDANDO_PARTIDA, EM_VIAGEM, CHEGOU_TERMINAL, etc.)'
})
class VeiculosPorStatus(Resource):
    @api_key_required
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna a lista de veículos de uma linha que estão em um status específico.')
    def get(self, linha, status):
        """Retorna veículos de uma linha filtrados por status"""
        try:
            processador.processar_posicoes_linha(linha)
            historico = processador.obter_historico_json(linha)
            
            status_upper = status.upper().replace('_', ' ')
            veiculos_filtrados = [v for v in historico if v['status_atual'] == status_upper]
            
            return {
                "linha": linha,
                "status": status_upper,
                "timestamp": datetime.now().isoformat(),
                "total_veiculos": len(veiculos_filtrados),
                "veiculos": veiculos_filtrados
            }
        except Exception as e:
            api.abort(500, str(e))