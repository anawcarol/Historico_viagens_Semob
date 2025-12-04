# queries/sql_queries.py

# --- CONSULTAS DE LINHA E OPERADORA ---

# [NOVA] Query para listar linhas que tiveram atividade recente (última 1 hora)
# Isso evita processar linhas que não estão rodando no momento.
LINHAS_ATIVAS = """
SELECT DISTINCT cd_linha 
FROM dados_mobilidade.tab_ultima_posicao 
WHERE dataregistro > NOW() - INTERVAL '1 hour'
ORDER BY cd_linha
"""

# Query para obter sentidos disponíveis da linha
SENTIDOS_LINHA = """
SELECT DISTINCT lin_sentido
FROM dados_mobilidade.tab_itinerario ti
JOIN dados_mobilidade.tab_linha tl ON ti.id_linha = tl.id_linha
WHERE tl.cd_linha = %s
    AND (ti.dt_fim_vigencia IS NULL OR ti.dt_fim_vigencia > CURRENT_DATE)
ORDER BY lin_sentido
"""

# Query para obter o nome da operadora
NOME_OPERADORA = """
SELECT nm_operadora 
FROM dados_mobilidade.tab_operadora 
WHERE id_operadora = %s
LIMIT 1
"""

# --- CONSULTAS DE POSIÇÃO ---

# Query para obter últimas posições da linha
ULTIMAS_POSICOES = """
SELECT 
    id_ultimaposicao,
    id_operadora,
    prefixo,
    datalocal,
    velocidade,
    cd_linha,
    direcao,
    latitude,
    longitude,
    dataregistro,
    imei,
    sentido
FROM dados_mobilidade.tab_ultima_posicao
WHERE cd_linha = %s
ORDER BY dataregistro DESC
LIMIT 100
"""

# --- CONSULTAS DE TERMINAIS E GEOLOCALIZAÇÃO ---

# Query para obter terminal de PARTIDA (StartPoint do itinerário)
TERMINAL_PARTIDA = """
SELECT 
    tl.cd_linha,
    ti.id_itinerario,
    ti.lin_sentido,
    ST_StartPoint(ti.geo_linhas_lin) as geom_ponto_partida,
    ST_X(ST_StartPoint(ti.geo_linhas_lin)) as longitude,
    ST_Y(ST_StartPoint(ti.geo_linhas_lin)) as latitude,
    tac.id_area_controle,
    tac.nm_area_controle,
    tac.geom_poly
FROM dados_mobilidade.tab_itinerario ti
JOIN dados_mobilidade.tab_linha tl ON ti.id_linha = tl.id_linha
LEFT JOIN LATERAL (
    SELECT id_area_controle, nm_area_controle, geom_poly
    FROM dados_mobilidade.tab_area_controle sub_tac
    WHERE ST_DWithin(sub_tac.geom_poly, ST_StartPoint(ti.geo_linhas_lin), 0.003) 
    ORDER BY ST_Distance(sub_tac.geom_poly, ST_StartPoint(ti.geo_linhas_lin)) ASC
    LIMIT 1
) tac ON true
WHERE tl.cd_linha = %s
    AND ti.lin_sentido = %s
    AND (ti.dt_fim_vigencia IS NULL OR ti.dt_fim_vigencia > CURRENT_DATE)
ORDER BY ti.dt_inicio_vigencia DESC
LIMIT 1
"""

# Query para obter terminal de CHEGADA (EndPoint do itinerário)
TERMINAL_CHEGADA = """
SELECT 
    tl.cd_linha,
    ti.id_itinerario,
    ti.lin_sentido,
    ST_EndPoint(ti.geo_linhas_lin) as geom_ponto_chegada,
    ST_X(ST_EndPoint(ti.geo_linhas_lin)) as longitude,
    ST_Y(ST_EndPoint(ti.geo_linhas_lin)) as latitude,
    tac.id_area_controle,
    tac.nm_area_controle,
    tac.geom_poly
FROM dados_mobilidade.tab_itinerario ti
JOIN dados_mobilidade.tab_linha tl ON ti.id_linha = tl.id_linha
LEFT JOIN LATERAL (
    SELECT id_area_controle, nm_area_controle, geom_poly
    FROM dados_mobilidade.tab_area_controle sub_tac
    WHERE ST_DWithin(sub_tac.geom_poly, ST_EndPoint(ti.geo_linhas_lin), 0.003)
    ORDER BY ST_Distance(sub_tac.geom_poly, ST_EndPoint(ti.geo_linhas_lin)) ASC
    LIMIT 1
) tac ON true
WHERE tl.cd_linha = %s
    AND ti.lin_sentido = %s
    AND (ti.dt_fim_vigencia IS NULL OR ti.dt_fim_vigencia > CURRENT_DATE)
ORDER BY ti.dt_inicio_vigencia DESC
LIMIT 1
"""

# Query para obter coordenadas de início e fim do itinerário (para fallback)
COORDENADAS_ITINERARIO = """
SELECT 
    tl.cd_linha,
    ti.id_itinerario,
    ti.lin_sentido,
    ST_X(ST_StartPoint(ti.geo_linhas_lin)) as longitude_inicio,
    ST_Y(ST_StartPoint(ti.geo_linhas_lin)) as latitude_inicio,
    ST_X(ST_EndPoint(ti.geo_linhas_lin)) as longitude_fim,
    ST_Y(ST_EndPoint(ti.geo_linhas_lin)) as latitude_fim
FROM dados_mobilidade.tab_itinerario ti
JOIN dados_mobilidade.tab_linha tl ON ti.id_linha = tl.id_linha
WHERE tl.cd_linha = %s
    AND ti.lin_sentido = %s
    AND (ti.dt_fim_vigencia IS NULL OR ti.dt_fim_vigencia > CURRENT_DATE)
ORDER BY ti.dt_inicio_vigencia DESC
LIMIT 1
"""

# Query para encontrar o terminal mais próximo
TERMINAL_MAIS_PROXIMO = """
SELECT 
    id_area_controle,
    nm_area_controle,
    ST_Distance(
        ST_SetSRID(ST_MakePoint(%s, %s), 4326),
        ST_Centroid(geom_poly)
    ) as distancia
FROM dados_mobilidade.tab_area_controle
WHERE geom_poly IS NOT NULL 
    AND ST_IsValid(geom_poly)
ORDER BY distancia
LIMIT 1
"""

# Query para verificar se a coordenada está dentro da área de controle
DENTRO_TERMINAL = """
SELECT COUNT(*) as dentro
FROM dados_mobilidade.tab_area_controle 
WHERE id_area_controle = %s 
AND ST_DWithin(geom_poly, ST_SetSRID(ST_MakePoint(%s, %s), 4326), 0.003)
"""