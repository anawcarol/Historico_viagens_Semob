from flask_restx import Namespace, Resource, fields
from datetime import datetime
# Importa o API principal, o decorator de segurança, o processador e os modelos
from .api import api, api_key_required, processador, health_response, terminal_detalhe_model, terminal_linha_sentido_response, localizacao_detalhe_model

# Namespace para as operações de sistema (/sistema/)
ns_sistema = api.namespace('sistema', description='Operações de status e saúde do sistema')

# Namespace para as operações de debug (/debug/)
ns_debug = api.namespace('debug', description='Endpoints para depuração de terminais e dados internos')

# --- Rotas de Debug ---

@ns_debug.route('/localizacao/<string:linha>')
@api.doc(params={'linha': 'Código da linha (ex: 2302)'})
class DebugLocalizacao(Resource):
    @api_key_required
    @api.marshal_with(localizacao_detalhe_model, as_list=True)
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Força o processamento e retorna a lista de todos os veículos, indicando se cada um está no Terminal de Partida ou Chegada (Verificação de Geofence).')
    def get(self, linha):
        """Retorna a localização e status de geofence de todos os veículos da linha"""
        try:
            # 1. Força o carregamento de terminais (se ainda não estiverem na memória)
            processador._carregar_terminais_linha(linha)
            
            veiculos_debug = []
            
            # 2. Obtém as últimas posições brutas diretamente do banco para a linha
            posicoes = processador.obter_ultimas_posicoes(linha)
            
            # 3. Itera sobre as posições brutas para testar a geofence
            for posicao in posicoes:
                lat = posicao.get('latitude')
                lon = posicao.get('longitude')
                prefixo = posicao['prefixo']
                sentido_posicao = posicao['sentido']
                
                if lat is None or lon is None:
                    continue # Ignora posições sem coordenadas
                
                # Mapeamento do sentido '0'
                if sentido_posicao == "0" and linha in processador.terminais_linhas:
                    sentido_posicao = "IDA" # Simplificação para debug
                elif sentido_posicao == "1":
                    sentido_posicao = "VOLTA"
                
                # Recupera o status atual do objeto HistoricoViagem (se existir)
                chave = f"{prefixo}_{posicao['sentido']}_{linha}"
                viagem_ativa = processador.historico_viagens.get(chave)
                
                # Verifica a geofence usando o método público correto
                esta_partida = processador.verificar_terminal(posicao, 'partida')
                esta_chegada = processador.verificar_terminal(posicao, 'chegada')

                veiculos_debug.append({
                    'prefixo': prefixo,
                    'linha': linha,
                    'sentido': sentido_posicao,
                    'status_atual': viagem_ativa.status if viagem_ativa and viagem_ativa.veiculo_ativo else 'INATIVO/NOVO',
                    'latitude': lat,
                    'longitude': lon,
                    'no_terminal_partida': esta_partida,
                    'no_terminal_chegada': esta_chegada,
                })

            return veiculos_debug
            
        except Exception as e:
            print(f"❌ Erro no debug de localização: {str(e)}")
            api.abort(500, str(e))

@ns_debug.route('/terminais/<string:linha>/<string:sentido>')
@api.doc(params={'linha': 'Código da linha (ex: 2302)', 'sentido': 'Sentido da linha (IDA, VOLTA, 0 ou 1)'})
class DebugTerminalSentido(Resource):
    @api_key_required
    @api.marshal_with(terminal_linha_sentido_response)
    @api.response(200, 'Sucesso')
    @api.response(404, 'Sentido não encontrado')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna as delimitações exatas dos terminais de partida e chegada para uma linha e sentido específicos.')
    def get(self, linha, sentido):
        """Retorna as delimitações de Partida e Chegada de uma Linha por Sentido"""
        try:
            processador._carregar_terminais_linha(linha)
            sentido_upper = sentido.upper().replace('_', ' ')
            
            mapeamento_linha = processador.terminais_linhas.get(linha, {})
            info_sentido = mapeamento_linha.get(sentido_upper)
            if not info_sentido:
                info_sentido = mapeamento_linha.get(sentido)
            
            if not info_sentido:
                api.abort(404, f"Sentido '{sentido}' ou Linha '{linha}' não encontrado.")
            
            partida = info_sentido.get('partida', {})
            chegada = info_sentido.get('chegada', {})
            
            if partida and 'geom_poly' in partida: del partida['geom_poly']
            if chegada and 'geom_poly' in chegada: del chegada['geom_poly']

            return {
                "linha": linha,
                "sentido": sentido,
                "tipo_linha": info_sentido.get('tipo_linha', 'DESCONHECIDO'),
                "terminal_partida": partida,
                "terminal_chegada": chegada
            }
        except Exception as e:
            print(f"❌ Erro ao depurar terminais: {str(e)}")
            api.abort(500, str(e))

# --- Rotas Existentes ---

@ns_sistema.route('/health')
class HealthCheck(Resource):
    @api_key_required
    @api.marshal_with(health_response)
    @api.response(200, 'API saudável')
    @api.response(500, 'API com problemas')
    @api.doc(description='Verifica o status operacional da API, conexão com o banco de dados e o estado do monitoramento.')
    def get(self):
        """Endpoint para verificar se a API está funcionando"""
        try:
            db_status = processador.geo_service.verificar_conexao()
            return {
                "status": "healthy", 
                "message": "API funcionando",
                "timestamp": datetime.now().isoformat(),
                "database_connected": db_status,
                "total_veiculos_ativos": len([v for v in processador.historico_viagens.values() if v.veiculo_ativo]),
                "total_linhas_rastreadas": len(processador.obter_linhas_rastreadas())
            }
        except Exception as e:
            api.abort(500, f"Erro interno ao verificar saúde: {str(e)}")

@ns_sistema.route('/linhas')
class LinhasRastreadas(Resource):
    @api_key_required
    @api.response(200, 'Sucesso')
    @api.response(500, 'Erro interno')
    @api.doc(description='Retorna a lista de todas as linhas de ônibus que estão atualmente sendo rastreadas e mantidas em memória.')
    def get(self):
        """Retorna a lista de linhas que estão sendo rastreadas"""
        try:
            linhas = processador.obter_linhas_rastreadas()
            return {
                "timestamp": datetime.now().isoformat(),
                "total_linhas": len(linhas),
                "linhas": linhas
            }
        except Exception as e:
            api.abort(500, str(e))