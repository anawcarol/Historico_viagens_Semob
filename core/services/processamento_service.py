from datetime import datetime
from typing import Dict
from core.services.geolocalizacao_service import GeolocalizacaoService
from core.repositories.historico_repo import HistoricoRepository
from core.models.dominio import StatusViagem, HistoricoViagem

class ProcessamentoService:
    def __init__(self):
        self.historico_viagens: Dict[str, HistoricoViagem] = {}
        self.geo_service = GeolocalizacaoService()
        self.historico_repo = HistoricoRepository()
        self.terminais_linhas = {}
        if not self.geo_service.conectar_banco():
            print("⚠️  Não foi possível conectar ao banco.")

    def _carregar_terminais_linha(self, linha: str):
        if linha not in self.terminais_linhas:
            self.terminais_linhas[linha] = self.geo_service.obter_info_terminais_linha(linha)

    def processar_posicoes_linha(self, linha: str):
        try:
            self._carregar_terminais_linha(linha)
            posicoes = self.obter_ultimas_posicoes(linha)
            if not posicoes: return

            prefixos_encontrados_agora = set()
            for posicao in posicoes:
                self._processar_onibus(posicao)
                prefixos_encontrados_agora.add(posicao['prefixo'])
            
            self._limpar_veiculos_inativos(linha, prefixos_encontrados_agora)
        except Exception as e:
            print(f"❌ Erro ao processar linha {linha}: {e}")

    def obter_ultimas_posicoes(self, linha: str) -> list:
        return self.geo_service.obter_ultimas_posicoes_linha(linha)

    def _persistir_estado_viagem(self, viagem: HistoricoViagem):
        """Salva o estado atual da viagem no CSV (Cria ou Atualiza)."""
        if viagem.partida:
            dados = {
                'prefixo': viagem.prefixo,
                'linha': viagem.cd_linha,
                'sentido': "IDA" if viagem.sentido == '0' else ("VOLTA" if viagem.sentido == '1' else viagem.sentido),
                'operadora': viagem.operadora,
                'partida': viagem.partida.isoformat(),
                'chegada': viagem.chegada.isoformat() if viagem.chegada else "",
                'terminal_partida': viagem.terminal_partida,
                'terminal_chegada': viagem.terminal_chegada,
                'latitude_partida': viagem.latitude_partida,
                'longitude_partida': viagem.longitude_partida,
                'latitude_chegada': viagem.latitude_chegada,
                'longitude_chegada': viagem.longitude_chegada,
                'total_registros': viagem.total_registros # [NOVO] Passa o contador
            }
            self.historico_repo.salvar_viagem(dados)

    def _limpar_veiculos_inativos(self, linha: str, ativos_agora: set):
        chaves_remover = []
        for chave, viagem in self.historico_viagens.items():
            if viagem.cd_linha == linha:
                if viagem.prefixo not in ativos_agora and viagem.veiculo_ativo:
                    if viagem.partida:
                        self._persistir_estado_viagem(viagem)
                    viagem.veiculo_ativo = False
                    viagem.status = StatusViagem.FINALIZADA
                
                if not viagem.veiculo_ativo:
                    chaves_remover.append(chave)
        for k in chaves_remover:
            del self.historico_viagens[k]

    def _processar_onibus(self, posicao: dict) -> str:
        prefixo = posicao['prefixo']
        linha = posicao['cd_linha']
        sentido_gps = posicao['sentido']
        chave = f"{prefixo}_{sentido_gps}_{linha}"
        
        self._verificar_troca_sentido(prefixo, linha, chave)

        esta_partida = self.verificar_terminal(posicao, 'partida')
        esta_chegada = self.verificar_terminal(posicao, 'chegada')
        
        if chave not in self.historico_viagens:
            return self._iniciar_nova_viagem(chave, posicao, esta_partida, esta_chegada)
        else:
            return self._atualizar_viagem_existente(chave, posicao, esta_partida, esta_chegada)

    def _verificar_troca_sentido(self, prefixo, linha, chave_atual):
        for chave_antiga, viagem in list(self.historico_viagens.items()):
            if (viagem.prefixo == prefixo and 
                viagem.cd_linha == linha and 
                viagem.veiculo_ativo and 
                chave_antiga != chave_atual):
                
                if not viagem.chegada:
                    viagem.chegada = datetime.now()
                    if viagem.ultima_posicao:
                        viagem.latitude_chegada = viagem.ultima_posicao.get('latitude')
                        viagem.longitude_chegada = viagem.ultima_posicao.get('longitude')
                    viagem.status = StatusViagem.FINALIZADA
                
                if viagem.partida:
                    self._persistir_estado_viagem(viagem)
                
                viagem.veiculo_ativo = False

    def _iniciar_nova_viagem(self, chave: str, posicao: dict, no_start: bool, no_end: bool) -> str:
        viagem = HistoricoViagem(posicao['prefixo'], posicao['cd_linha'], posicao['sentido'])
        viagem.ultima_posicao = posicao
        viagem.ultima_atualizacao = datetime.now()
        viagem.operadora = posicao.get('nm_operadora', 'Desconhecida')
        
        info_term = self._get_info_terminal(posicao['cd_linha'], posicao['sentido'])
        if info_term:
            if info_term['partida']: viagem.terminal_partida = info_term['partida']['nm_area_controle']
            if info_term['chegada']: viagem.terminal_chegada = info_term['chegada']['nm_area_controle']

        if no_start:
            viagem.status = StatusViagem.AGUARDANDO_PARTIDA
            viagem.esta_no_terminal_partida = True
        elif no_end:
            viagem.status = StatusViagem.CHEGOU_TERMINAL
            viagem.chegada = datetime.now()
        else:
            viagem.status = StatusViagem.EM_VIAGEM
            
        self.historico_viagens[chave] = viagem
        return viagem.status

    def _atualizar_viagem_existente(self, chave: str, posicao: dict, no_start: bool, no_end: bool) -> str:
        viagem = self.historico_viagens[chave]
        viagem.ultima_posicao = posicao
        viagem.ultima_atualizacao = datetime.now()
        viagem.veiculo_ativo = True
        status_ant = viagem.status
        
        # 1. PARTIDA
        if status_ant == StatusViagem.AGUARDANDO_PARTIDA and not no_start:
            viagem.partida = datetime.now()
            viagem.latitude_partida = posicao.get('latitude')
            viagem.longitude_partida = posicao.get('longitude')
            viagem.status = StatusViagem.SAIU_TERMINAL
            viagem.esta_no_terminal_partida = False
            
            sentido_fmt = "IDA" if viagem.sentido == '0' else ("VOLTA" if viagem.sentido == '1' else viagem.sentido)
            msg_partida = f"Veículo {viagem.prefixo} | Linha {viagem.cd_linha} | Sentido {sentido_fmt} | Iniciou às {viagem.partida.strftime('%H:%M:%S')}"
            viagem.adicionar_evento("PARTIDA", msg_partida)
            self._persistir_estado_viagem(viagem)
            
        # 2. EM VIAGEM
        elif status_ant == StatusViagem.SAIU_TERMINAL and not no_start and not no_end:
            viagem.status = StatusViagem.EM_VIAGEM
            
        # 3. CHEGADA
        elif status_ant == StatusViagem.EM_VIAGEM and no_end:
            tempo_decorrido = (datetime.now() - viagem.partida).total_seconds() if viagem.partida else 9999
            
            if no_start and tempo_decorrido < 600:
                pass 
                
            elif viagem.partida: 
                viagem.chegada = datetime.now()
                viagem.latitude_chegada = posicao.get('latitude')
                viagem.longitude_chegada = posicao.get('longitude')
                viagem.status = StatusViagem.CHEGOU_TERMINAL
                viagem.esta_no_terminal_chegada = True
                
                sentido_fmt = "IDA" if viagem.sentido == '0' else ("VOLTA" if viagem.sentido == '1' else viagem.sentido)
                msg_chegada = f"Veículo {viagem.prefixo} | Linha {viagem.cd_linha} | Sentido {sentido_fmt} | Chegou às {viagem.chegada.strftime('%H:%M:%S')}"
                viagem.adicionar_evento("CHEGADA", msg_chegada)
                self._persistir_estado_viagem(viagem)
            else:
                viagem.status = StatusViagem.CHEGOU_TERMINAL
                viagem.chegada = datetime.now()

        # 4. RESET
        elif status_ant == StatusViagem.EM_VIAGEM and no_start:
            viagem.partida = None
            viagem.chegada = None
            viagem.status = StatusViagem.AGUARDANDO_PARTIDA
            viagem.esta_no_terminal_partida = True

        # 5. REINÍCIO
        elif status_ant in [StatusViagem.CHEGOU_TERMINAL, StatusViagem.FINALIZADA] and no_start:
             if viagem.partida:
                 self._persistir_estado_viagem(viagem)
             
             viagem.partida = None
             viagem.chegada = None
             viagem.status = StatusViagem.AGUARDANDO_PARTIDA
             viagem.esta_no_terminal_partida = True
             viagem.total_registros = 0 # Reinicia contador para nova viagem

        viagem.adicionar_registro_monitoramento(posicao)
        return viagem.status

    def _get_info_terminal(self, linha, sentido):
        if linha in self.terminais_linhas and sentido in self.terminais_linhas[linha]:
            return self.terminais_linhas[linha][sentido]
        return None

    def verificar_terminal(self, posicao: dict, tipo: str) -> bool:
        info = self._get_info_terminal(posicao['cd_linha'], posicao['sentido'])
        if not info: return False
        terminal = info.get(tipo)
        if not terminal: return False
        
        if terminal.get('raio_km') is not None:
            return self.geo_service.verificar_se_dentro_area_virtual(
                posicao['latitude'], posicao['longitude'], terminal
            )
        else:
            return self.geo_service.verificar_se_dentro_terminal(
                posicao['latitude'], posicao['longitude'], terminal.get('id_area_controle')
            )

    # --- Métodos de API ---
    def obter_historico_consolidado(self, linha: str) -> list:
        return self.historico_repo.obter_historico_linha(linha)
    
    def obter_historico_geral_agrupado(self) -> dict:
        return self.historico_repo.obter_historico_agrupado()

    def obter_historico_json(self, linha: str = None) -> list:
        dados = []
        for v in self.historico_viagens.values():
            if linha and v.cd_linha != linha: continue
            if not v.veiculo_ativo: continue
            dados.append({
                'prefixo': v.prefixo, 'linha': v.cd_linha, 'sentido': v.sentido,
                'partida': v.partida.isoformat() if v.partida else None,
                'chegada': v.chegada.isoformat() if v.chegada else None,
                'terminal_partida': v.terminal_partida,
                'terminal_chegada': v.terminal_chegada,
                'status_atual': v.status
            })
        return dados

    def obter_estatisticas_linha(self, linha: str) -> dict:
        stats = {'aguardando_partida': 0, 'em_viagem': 0, 'chegou_terminal': 0, 
                 'saiu_terminal': 0, 'finalizadas': 0, 'total_veiculos': 0}
        veiculos_status = {k: [] for k in [StatusViagem.AGUARDANDO_PARTIDA, StatusViagem.EM_VIAGEM, 
                                           StatusViagem.CHEGOU_TERMINAL, StatusViagem.SAIU_TERMINAL, StatusViagem.FINALIZADA]}
        
        for v in self.historico_viagens.values():
            if v.cd_linha == linha and v.veiculo_ativo:
                stats['total_veiculos'] += 1
                key = v.status
                if key in stats: stats[key.lower().replace(' ', '_')] += 1 
                if key in veiculos_status: veiculos_status[key].append(v.prefixo)
                
        model_stats = {
            'aguardando_partida': stats.get('aguardando_partida', 0),
            'em_viagem': stats.get('em_viagem', 0),
            'chegou_terminal': stats.get('chegou_no_terminal', 0) + stats.get('chegou_terminal', 0),
            'saiu_terminal': stats.get('saiu_do_terminal', 0) + stats.get('saiu_terminal', 0),
            'finalizadas': stats.get('viagem_finalizada', 0) + stats.get('finalizadas', 0),
            'total_veiculos': stats['total_veiculos']
        }
        return {'linha': linha, 'estatisticas': model_stats, 'veiculos_por_status': veiculos_status}
    
    def obter_viagens_ativas_json(self, linha: str = None) -> list:
        dados = []
        for v in self.historico_viagens.values():
            if linha and v.cd_linha != linha: continue
            if not v.veiculo_ativo: continue
            dados.append({
                'prefixo': v.prefixo, 'linha': v.cd_linha, 'sentido': v.sentido,
                'operadora': v.operadora,
                'partida': v.partida.isoformat() if v.partida else None,
                'chegada': v.chegada.isoformat() if v.chegada else None,
                'terminal_partida': v.terminal_partida,
                'terminal_chegada': v.terminal_chegada,
                'status': v.status,
                'ultima_atualizacao': v.ultima_atualizacao.strftime("%Y-%m-%d %H:%M:%S"),
                'ultima_latitude': v.ultima_posicao['latitude'],
                'ultima_longitude': v.ultima_posicao['longitude'],
                'eventos_recentes': v.obter_eventos_recentes_json()
            })
        return dados
        
    def obter_linhas_rastreadas(self) -> list:
        return sorted(list(set(v.cd_linha for v in self.historico_viagens.values() if v.veiculo_ativo)))