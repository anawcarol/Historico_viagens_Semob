from flask_restx import Namespace, Resource, fields
from datetime import datetime
# Importa o API principal, o decorator de segurança e o processador e o modelo
from .api import api, api_key_required, processador, historico_detalhe_model

# Namespace para o endpoint de histórico de viagens (/historico/)
ns_historico = api.namespace('historico', description='Operações históricas de partidas e chegadas')

# Modelo de resposta agrupada (usando Wildcard field para chaves dinâmicas das linhas)
historico_agrupado_model = api.model('HistoricoAgrupado', {
    '*': fields.List(fields.Nested(historico_detalhe_model), description='Lista de viagens da linha')
})

@ns_historico.route('/geral')
class HistoricoGeral(Resource):
    @api_key_required
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna TODO o histórico consolidado (CSV), agrupado por linha (Inclui viagens em andamento).')
    def get(self):
        """Retorna todo o histórico (Em andamento e Finalizadas)"""
        try:
            historico_bruto = processador.obter_historico_geral_agrupado()
            historico_formatado = {}
            
            for linha, viagens in historico_bruto.items():
                historico_formatado[linha] = []
                for item in viagens:
                    status = "FINALIZADA" if item.get('chegada') and item['chegada'].strip() != "" else "EM VIAGEM"
                    
                    historico_formatado[linha].append({
                        "prefixo": item['prefixo'],
                        "sentido": item['sentido'],
                        "terminal_partida": item['terminal_partida'],
                        "hora_partida": item['partida'],
                        "terminal_chegada": item['terminal_chegada'],
                        "hora_chegada": item['chegada'],
                        "status_atual": status
                    })
            
            return historico_formatado
        except Exception as e:
            api.abort(500, str(e))

@ns_historico.route('/finalizadas')
class HistoricoFinalizadas(Resource):
    @api_key_required
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna APENAS as viagens FINALIZADAS (com chegada registrada), agrupadas por linha.')
    def get(self):
        """Retorna apenas viagens FINALIZADAS (Filtro por chegada preenchida)"""
        try:
            # 1. Busca tudo
            historico_bruto = processador.obter_historico_geral_agrupado()
            historico_filtrado = {}
            
            total_finalizadas = 0
            
            for linha, viagens in historico_bruto.items():
                viagens_da_linha = []
                for item in viagens:
                    # 2. FILTRO: Verifica se tem data de chegada válida
                    tem_chegada = item.get('chegada') and item['chegada'].strip() != ""
                    
                    if tem_chegada:
                        viagens_da_linha.append({
                            "prefixo": item['prefixo'],
                            "sentido": item['sentido'],
                            "terminal_partida": item['terminal_partida'],
                            "hora_partida": item['partida'],
                            "terminal_chegada": item['terminal_chegada'],
                            "hora_chegada": item['chegada'],
                            "status_atual": "FINALIZADA"
                        })
                        total_finalizadas += 1
                
                # Só adiciona a linha na resposta se tiver pelo menos uma viagem finalizada
                if viagens_da_linha:
                    historico_filtrado[linha] = viagens_da_linha
            
            print(f"✅ Histórico Finalizadas: {total_finalizadas} viagens retornadas.")
            return historico_filtrado
            
        except Exception as e:
            print(f"❌ ERRO no histórico finalizadas: {str(e)}")
            api.abort(500, str(e))

@ns_historico.route('/<string:linha>')
@api.doc(params={'linha': 'Código da linha (ex: 2302)'})
class HistoricoLinha(Resource):
    @api_key_required
    @api.marshal_with(historico_detalhe_model, as_list=True) 
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna o histórico de viagens de uma linha específica.')
    def get(self, linha):
        """Retorna o histórico detalhado de partidas e chegadas (CSV)"""
        try:
            historico_csv = processador.obter_historico_consolidado(linha)
            
            historico_formatado = []
            for item in historico_csv:
                status = "FINALIZADA" if item.get('chegada') and item['chegada'].strip() != "" else "EM VIAGEM"

                historico_formatado.append({
                    "prefixo": item['prefixo'],
                    "sentido": item['sentido'],
                    "terminal_partida": item['terminal_partida'],
                    "hora_partida": item['partida'],
                    "terminal_chegada": item['terminal_chegada'],
                    "hora_chegada": item['chegada'],
                    "status_atual": status
                })
            
            return historico_formatado
        except Exception as e:
            api.abort(500, str(e))