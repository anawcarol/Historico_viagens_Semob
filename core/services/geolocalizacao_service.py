from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
from core.repositories.geolocalizacao_repo import GeolocalizacaoRepository

class GeolocalizacaoService:
    """Lógica de negócio para geolocalização e terminais."""
    def __init__(self):
        self.repo = GeolocalizacaoRepository()
    
    def conectar_banco(self):
        return self.repo.conectar_banco()

    def verificar_conexao(self):
        return self.repo.verificar_conexao()
    
    def listar_linhas_ativas(self):
        """Retorna a lista de linhas para monitorar"""
        return self.repo.listar_linhas_ativas()

    def identificar_tipo_linha(self, linha: str):
        if not self.verificar_conexao():
            return "DESCONHECIDO"
        
        sentidos = self.repo.obter_sentidos_disponiveis(linha)
        
        if not sentidos:
            return "DESCONHECIDO"
        
        if 'CIRCULAR' in sentidos:
            return "CIRCULAR"
        elif len(sentidos) == 1:
            return "CIRCULAR"
        elif 'IDA' in sentidos and 'VOLTA' in sentidos:
            return "IDA_VOLTA"
        else:
            return "DESCONHECIDO"

    def obter_ultimas_posicoes_linha(self, linha: str) -> list:
        resultados = self.repo.obter_ultimas_posicoes_linha(linha)
        
        posicoes_validas = []
        for resultado in resultados:
            posicao = {
                'prefixo': resultado['prefixo'],
                'cd_linha': resultado['cd_linha'],
                'sentido': resultado['sentido'],
                'latitude': float(resultado['latitude']) if resultado['latitude'] else None,
                'longitude': float(resultado['longitude']) if resultado['longitude'] else None,
                'datalocal': resultado['datalocal'],
                'velocidade': resultado['velocidade'],
                'direcao': resultado['direcao'],
                'nm_operadora': self.repo.obter_nome_operadora(resultado['id_operadora']),
                'dataregistro': resultado['dataregistro']
            }
            if posicao['latitude'] and posicao['longitude'] and posicao.get('datalocal'):
                posicoes_validas.append(posicao)
            
        return posicoes_validas
    
    def verificar_se_dentro_terminal(self, latitude: float, longitude: float, id_area_controle: int):
        return self.repo.verificar_se_dentro_terminal(latitude, longitude, id_area_controle)

    def criar_area_controle_virtual(self, latitude: float, longitude: float, nome: str, raio_km: float = 0.6):
        return {
            'id_area_controle': hash(f"{latitude}_{longitude}_{nome}") % 100000,
            'nm_area_controle': nome,
            'latitude': latitude,
            'longitude': longitude,
            'raio_km': raio_km
        }
    
    def verificar_se_dentro_area_virtual(self, lat_onibus: float, lon_onibus: float, area_virtual: dict) -> bool:
        if not area_virtual or 'raio_km' not in area_virtual:
            return False
        distancia = self._calcular_distancia(lat_onibus, lon_onibus, area_virtual['latitude'], area_virtual['longitude'])
        return distancia <= area_virtual['raio_km']
    
    def _calcular_distancia(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        return R * c
    
    def obter_info_terminais_linha(self, linha: str):
        if not self.verificar_conexao():
            return {}
            
        tipo_linha = self.identificar_tipo_linha(linha)
        terminais = {}
        
        sentidos_busca = ['IDA', 'VOLTA', 'CIRCULAR']
        
        for sentido in sentidos_busca:
            if tipo_linha == "IDA_VOLTA" and sentido == "CIRCULAR": continue
            if tipo_linha == "CIRCULAR" and sentido in ["IDA", "VOLTA"]: continue

            partida = self.repo.obter_terminal_partida(linha, sentido)
            chegada = self.repo.obter_terminal_chegada(linha, sentido)
            coordenadas = self.repo.obter_coordenadas_itinerario(linha, sentido)
            
            partida_final = None
            if partida and partida.get('id_area_controle'):
                partida_final = {k: v for k, v in partida.items() if k not in ['geom_poly', 'geom_ponto_partida']}
                partida_final['raio_km'] = None 
            elif coordenadas:
                partida_final = self.criar_area_controle_virtual(
                    coordenadas['latitude_inicio'], coordenadas['longitude_inicio'],
                    f"Virtual Partida {sentido}", 0.6
                )

            chegada_final = None
            if chegada and chegada.get('id_area_controle'):
                chegada_final = {k: v for k, v in chegada.items() if k not in ['geom_poly', 'geom_ponto_chegada']}
                chegada_final['raio_km'] = None
            elif coordenadas:
                chegada_final = self.criar_area_controle_virtual(
                    coordenadas['latitude_fim'], coordenadas['longitude_fim'],
                    f"Virtual Chegada {sentido}", 0.6
                )

            if partida_final or chegada_final:
                terminais[sentido] = {
                    'partida': partida_final,
                    'chegada': chegada_final,
                    'tipo_linha': tipo_linha
                }

        if 'IDA' in terminais: terminais['0'] = terminais['IDA']
        if 'VOLTA' in terminais: terminais['1'] = terminais['VOLTA']
        if 'CIRCULAR' in terminais:
            terminais['0'] = terminais['CIRCULAR']
            terminais['1'] = terminais['CIRCULAR']
            terminais['IDA'] = terminais['CIRCULAR']
            terminais['VOLTA'] = terminais['CIRCULAR']

        return terminais