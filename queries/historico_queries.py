# queries/historico_queries.py

# Query de UPSERT com COORDENADAS e TOTAL REGISTROS
UPSERT_VIAGEM = """
INSERT INTO sentido_viagem.tab_historico_viagens (
    prefixo_veiculo,
    cd_linha,
    sentido,
    operadora,
    dt_partida,
    dt_chegada,
    terminal_partida,
    terminal_chegada,
    duracao_viagem,
    status_viagem,
    latitude_partida,
    longitude_partida,
    latitude_chegada,
    longitude_chegada,
    total_registros_monitoramento
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT ON CONSTRAINT uk_viagem_unica DO UPDATE SET
    dt_chegada = EXCLUDED.dt_chegada,
    status_viagem = EXCLUDED.status_viagem,
    duracao_viagem = EXCLUDED.duracao_viagem,
    terminal_chegada = EXCLUDED.terminal_chegada,
    latitude_chegada = EXCLUDED.latitude_chegada,
    longitude_chegada = EXCLUDED.longitude_chegada,
    total_registros_monitoramento = EXCLUDED.total_registros_monitoramento,
    dt_atualizacao = NOW();
"""

SELECT_HISTORICO_POR_LINHA = """
SELECT 
    prefixo_veiculo as prefixo,
    cd_linha as linha,
    sentido,
    operadora,
    TO_CHAR(dt_partida, 'YYYY-MM-DD"T"HH24:MI:SS') as partida,
    TO_CHAR(dt_chegada, 'YYYY-MM-DD"T"HH24:MI:SS') as chegada,
    terminal_partida,
    terminal_chegada,
    duracao_viagem as duracao_minutos,
    status_viagem as status_atual,
    latitude_partida,
    longitude_partida,
    latitude_chegada,
    longitude_chegada,
    total_registros_monitoramento
FROM sentido_viagem.tab_historico_viagens
WHERE cd_linha = %s
ORDER BY dt_partida DESC
LIMIT 1000
"""

SELECT_HISTORICO_GERAL = """
SELECT 
    prefixo_veiculo as prefixo,
    cd_linha as linha,
    sentido,
    operadora,
    TO_CHAR(dt_partida, 'YYYY-MM-DD"T"HH24:MI:SS') as partida,
    TO_CHAR(dt_chegada, 'YYYY-MM-DD"T"HH24:MI:SS') as chegada,
    terminal_partida,
    terminal_chegada,
    duracao_viagem as duracao_minutos,
    status_viagem as status_atual
FROM sentido_viagem.tab_historico_viagens
WHERE dt_partida > NOW() - INTERVAL '24 hours'
ORDER BY dt_partida DESC
"""