# Documentação Técnica - Sistema de Monitoramento de Ônibus SEMOB

## 1. Visão Geral da Arquitetura

O **Monitoramento de Ônibus SEMOB** implementa uma arquitetura híbrida que combina princípios do padrão **MVC (Model-View-Controller)** com um **motor de processamento assíncrono em tempo real**. O sistema foi projetado para alta performance com separação clara entre leitura (PostgreSQL) e escrita (CSV/Memória), garantindo escalabilidade e confiabilidade no processamento de dados GPS da frota de ônibus.

### 1.1 Princípios Arquiteturais

- **Separação de Responsabilidades**: Divisão clara entre coleta, processamento e apresentação de dados
- **Processamento em Tempo Real**: Thread dedicada para monitoramento contínuo sem bloquear a API
- **Persistência Híbrida**: Dados quentes em memória RAM, dados atuais em CSV, histórico em arquivos diários
- **Desacoplamento**: Consultas SQL separadas da lógica de negócio, serviços independentes

## 2. Estrutura de Diretórios Detalhada

```
HISTORICO_POSICOES_SEMOB/
├── api/                           # Camada de apresentação e endpoints HTTP
│   └── controllers/               # Controladores REST com documentação Swagger
│       ├── __init__.py            # Inicialização do módulo de controllers
│       ├── monitoramento_controller.py  # Endpoints de monitoramento em tempo real
│       └── historico_controller.py      # Endpoints de consulta histórica
│
├── core/                          # Núcleo da aplicação (lógica de negócio)
│   ├── models/                    # Modelos de domínio e objetos de negócio
│   │   ├── __init__.py
│   │   ├── estado_viagem.py      # Estados: PARTIDA, VIAGEM, CHEGADA
│   │   ├── onibus.py             # Entidade Ônibus com atributos e comportamentos
│   │   └── viagem.py             # Entidade Viagem com histórico de eventos
│   │
│   ├── repositories/              # Camada de acesso a dados (Data Access Layer)
│   │   ├── __init__.py
│   │   ├── geolocalizacao_repo.py    # Repository para dados GPS e PostGIS
│   │   └── historico_repo.py         # Repository para manipulação de arquivos CSV
│   │
│   └── services/                  # Serviços de aplicação e orquestração
│       ├── __init__.py
│       ├── processamento_service.py   # Orquestrador principal do fluxo
│       └── geolocalizacao_service.py  # Serviço especializado em cálculos geoespaciais
│
├── queries/                       # Consultas SQL desacopladas
│   ├── __init__.py
│   └── sql_queries.py            # Todas as queries do sistema organizadas por funcionalidade
│
├── output/                        # Armazenamento persistente de dados processados
│   ├── linhas/                   # Dados ativos do dia corrente (Hot Data)
│   │   ├── linha_101.csv         # CSV por linha de ônibus (atualizações frequentes)
│   │   └── linha_102.csv
│   │
│   └── historico_diario/         # Arquivos consolidados diários (Cold Data)
│       ├── 2024-01-15_linhas.zip # Backup compactado das linhas do dia
│       └── 2024-01-16_linhas.zip
│
├── config.py                      # Configuração centralizada do sistema
├── main.py                       # Ponto de entrada da aplicação
├── requirements.txt              # Dependências do projeto
└── README.md                     # Documentação do projeto
```

## 3. Componentes Principais

### 3.1 Motor de Execução (`main.py`)

**Responsabilidade**: Gerenciar o ciclo de vida da aplicação e coordenar threads.

```python
# Funcionalidades:
# 1. Inicialização do servidor Flask na thread principal
# 2. Criação e gestão da thread de monitoramento
# 3. Configuração de rotinas periódicas (cron jobs)
# 4. Tratamento de sinais de shutdown (graceful shutdown)
```

**Threads Gerenciadas**:
- **Thread Principal**: Servidor Flask na porta 5000
- **Worker Thread**: Loop infinito de monitoramento GPS (configurável via `config.CYCLE_INTERVAL_SECONDS`)
- **Thread de Manutenção**: Rotinas diárias de backup e limpeza

### 3.2 Camada de Serviço (`core/services/`)

#### **ProcessamentoService**
**Responsabilidade**: Orquestrar o fluxo completo de processamento de viagens.

```python
class ProcessamentoService:
    # Atributos principais:
    - historico_viagens: Dict[str, Viagem]  # Estado global em memória
    - estado_linhas: Dict[str, List[Onibus]]  # Status atual por linha
    
    # Métodos principais:
    - processar_ciclo()                # Executa um ciclo completo de processamento
    - atualizar_estado_viagem()        # Máquina de estados: PARTIDA → VIAGEM → CHEGADA
    - detectar_eventos()               # Identifica partidas, chegadas e anomalias
    - persistir_evento()               # Decide quando e como persistir dados
```

#### **GeolocalizacaoService**
**Responsabilidade**: Processamento de dados geoespaciais e cálculos de proximidade.

```python
class GeolocalizacaoService:
    # Funcionalidades:
    - calcular_distancia_ponto_poligono()  # Verifica se ponto está dentro de terminal
    - identificar_terminal_proximo()       # Localiza terminal mais próximo do ônibus
    - calcular_distancia_virtual()         # Distância para áreas sem polígono físico
    - validar_trajeto()                   # Verifica consistência do trajeto percorrido
```

### 3.3 Camada de Persistência (`core/repositories/`)

#### **GeolocalizacaoRepo**
**Responsabilidade**: Abstrair acesso ao banco PostgreSQL/PostGIS.

```python
class GeolocalizacaoRepo:
    # Métodos de leitura:
    - buscar_posicoes_recentes()      # Última posição de todos os ônibus ativos
    - obter_poligonos_terminais()     # Geometrias dos terminais (PostGIS)
    - consultar_itinerario_linha()    # Trajeto oficial da linha
    
    # Conexão:
    - Usa psycopg2 para conexões pooladas
    - Timeout configurável para queries longas
    - Reconexão automática em falhas
```

#### **HistoricoRepo**
**Responsabilidade**: Gerenciar operações de I/O em arquivos CSV.

```python
class HistoricoRepo:
    # Estratégia de escrita:
    - Operações de Upsert (Update/Insert) por linha de ônibus
    - Locking por arquivo para evitar corrupção
    - Buffer em memória para escrita em lote
    
    # Métodos principais:
    - salvar_evento_viagem()          # Persiste evento no CSV apropriado
    - buscar_historico_linha()        # Consulta histórica por linha e data
    - consolidar_diario()             # Cria backup diário compactado
    - realizar_fechamento_diario()    # Rotina de meia-noite
```

### 3.4 Camada de Apresentação (`api/controllers/`)

#### **MonitoramentoController**
**Responsabilidade**: Fornecer endpoints REST para dados em tempo real.

```python
# Endpoints disponíveis:
GET  /api/v1/monitoramento/tempo-real
    → Retorna status atual de toda frota (memória RAM)
    
GET  /api/v1/monitoramento/linha/{codigo_linha}
    → Status específico por linha
    
GET  /api/v1/monitoramento/onibus/{id_onibus}
    → Histórico de viagens de um ônibus específico
    
# Características:
- Resposta em < 50ms (dados em memória)
- Paginação para grandes volumes
- Filtros por status, linha, terminal
```

#### **HistoricoController**
**Responsabilidade**: Fornecer endpoints REST para dados históricos.

```python
# Endpoints disponíveis:
GET  /api/v1/historico/viagens
    → Lista de viagens concluídas com filtros temporais
    
GET  /api/v1/historico/relatorio/diario
    → Relatório consolidado por dia
    
GET  /api/v1/historico/exportar/{data_inicio}/{data_fim}
    → Exportação em CSV para análise externa
    
# Características:
- Consulta em arquivos CSV (offline)
- Cache de consultas frequentes
- Suporte a grandes intervalos temporais
```

## 4. Fluxo de Dados Detalhado

### 4.1 Ciclo de Processamento (Background Thread)

```mermaid
sequenceDiagram
    participant W as Worker Thread
    participant PS as ProcessamentoService
    participant GS as GeolocalizacaoService
    participant GR as GeolocalizacaoRepo
    participant DB as PostgreSQL
    participant HR as HistoricoRepo
    participant FS as Sistema de Arquivos

    W->>PS: Inicia novo ciclo (config.CYCLE_INTERVAL_SECONDS)
    PS->>GS: Solicita posições GPS atualizadas
    GS->>GR: Busca posições brutas
    GR->>DB: Executa query SQL (queries/posicoes_recentes.sql)
    DB-->>GR: Retorna posições GPS
    GR-->>GS: Retorna dados processados
    GS-->>PS: Retorna posições com contexto geográfico
    
    loop Para cada posição processada
        PS->>PS: Atualiza máquina de estados
        alt Estado alterado (PARTIDA/CHEGADA)
            PS->>HR: Persiste evento
            HR->>FS: Upsert no CSV da linha
            HR->>PS: Confirma persistência
        end
        PS->>PS: Atualiza histórico_viagens (memória)
    end
    
    PS-->>W: Ciclo concluído
    W->>W: Aguarda próximo ciclo
```

### 4.2 Fluxo de Requisição API

```mermaid
sequenceDiagram
    participant C as Cliente
    participant API as Servidor Flask
    participant MC as MonitoramentoController
    participant HC as HistoricoController
    participant PS as ProcessamentoService
    participant HR as HistoricoRepo

    C->>API: GET /api/v1/monitoramento/tempo-real
    API->>MC: Roteia requisição
    MC->>PS: Consulta estado em memória
    PS-->>MC: Retorna dicionário historico_viagens
    MC-->>API: Serializa para JSON
    API-->>C: Retorna resposta (200 OK)

    C->>API: GET /api/v1/historico/viagens?data=2024-01-15
    API->>HC: Roteia requisição
    HC->>HR: Busca em arquivos CSV
    HR->>FS: Lê arquivo consolidado
    FS-->>HR: Retorna dados históricos
    HR-->>HC: Retorna lista de viagens
    HC-->>API: Serializa para JSON
    API-->>C: Retorna resposta (200 OK)
```

## 5. Decisões de Design e Justificativas

### 5.1 Persistência em CSV

**Problema**: Escrita constante em banco relacional para dados de log causaria:
- Alto I/O no banco principal
- Latência aumentada
- Custo de transações constante

**Solução**: Sistema híbrido com:
- **Memória RAM**: Estado atual (rápido acesso)
- **CSV/Dia**: Dados do dia corrente (append-only)
- **CSV/Histórico**: Backup diário compactado

**Vantagens**:
- Auditoria visual imediata
- Facilidade de debug durante desenvolvimento
- Independência do banco de dados principal
- Baixo overhead de I/O

### 5.2 Separação de Queries SQL

**Problema**: SQL embutido no código Python dificulta:
- Manutenção de queries complexas
- Otimização independente
- Reuso entre diferentes serviços

**Solução**: Arquivo dedicado `queries/sql_queries.py`

```python
# Exemplo de organização:
SQL_QUERIES = {
    "posicoes_recentes": """
        SELECT id_onibus, linha, latitude, longitude, 
               velocidade, timestamp_gps, direcao
        FROM tab_ultima_posicao
        WHERE timestamp_gps > NOW() - INTERVAL '5 minutes'
        AND ativo = true
        ORDER BY linha, timestamp_gps DESC
    """,
    
    "poligonos_terminais": """
        SELECT id_terminal, nome, ST_AsText(geometria) as wkt
        FROM tab_terminais
        WHERE ativo = true
    """,
    
    "itinerario_linha": """
        -- Query complexa com joins e funções PostGIS
    """
}
```

### 5.3 Estado em Memória (RAM)

**Problema**: Consultas frequentes ao banco/arquivo para dados em tempo real causariam:
- Latência alta (> 500ms)
- Carga excessiva no banco
- Escalabilidade limitada

**Solução**: Dicionário global `historico_viagens` em memória

**Características**:
- Atualizado a cada ciclo (configurável)
- Estrutura otimizada para acesso O(1)
- Thread-safe com locks apenas durante atualizações
- Snapshot automático em caso de restart

### 5.4 Estratégia de Upsert em CSV

**Implementação**:

```python
def upsert_viagem_csv(linha_id, viagem_data):
    """
    Estratégia:
    1. Ler arquivo CSV completo da linha
    2. Buscar viagem existente pelo ID
    3. Se existir: atualizar campos
    4. Se não existir: adicionar nova linha
    5. Escrever arquivo completo (atomicidade)
    
    Otimizações:
    - Buffer de escrita em lote
    - Backup antes de sobrescrever
    - Index em memória para buscas rápidas
    """
```

## 6. Rotinas de Manutenção

### 6.1 Fechamento Diário Automático

**Horário**: 23:59:59 todos os dias

**Ações**:
1. **Consolidação**: Agrega todos os CSVs do dia em arquivo único
2. **Compactação**: Zip com compressão máxima
3. **Movimentação**: `output/linhas/` → `output/historico_diario/`
4. **Limpeza**: Remove arquivos antigos (> 30 dias)
5. **Log**: Registra operação com métricas

### 6.2 Health Check e Auto-recuperação

**Monitoramentos**:
- Conexão PostgreSQL (reconexão automática)
- Espaço em disco (alerta em < 10%)
- Consumo de memória (restart controlado)
- Latência de ciclo (alerta se > threshold)

## 7. Configurações e Parâmetros

### `config.py` - Principais Parâmetros

```python
# Banco de Dados
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'database': 'semob_gps',
    'user': os.getenv('DB_USER'),
    'password': os.getenv('DB_PASSWORD'),
    'connect_timeout': 10,
    'keepalives_idle': 5
}

# Intervalos de Processamento
CYCLE_INTERVAL_SECONDS = 30  # Tempo entre ciclos de monitoramento
GPS_FRESHNESS_THRESHOLD = 300  # Posições consideradas válidas (5 minutos)

# Configurações de Arquivos
CSV_ENCODING = 'utf-8'
CSV_DELIMITER = ','
MAX_CSV_SIZE_MB = 100  # Tamanho máximo antes de split
RETENTION_DAYS = 30  # Dias para manter histórico

# API
API_HOST = '0.0.0.0'
API_PORT = 5000
API_DEBUG = os.getenv('FLASK_ENV') == 'development'
API_THREADS = 4  # Workers do Flask
```

## 8. Métricas e Monitoramento

### 8.1 Métricas Coletadas

```python
METRICAS = {
    'ciclos_processados': 0,
    'posicoes_processadas': 0,
    'eventos_detectados': {'partidas': 0, 'chegadas': 0},
    'latencia_media_ciclo': 0.0,
    'erros_por_tipo': {},
    'tamanho_historico_memoria': 0,
    'arquivos_csv_ativos': 0
}
```

### 8.2 Endpoints de Saúde

```
GET /health
→ Status 200: {"status": "healthy", "timestamp": "...", "metrics": {...}}

GET /metrics
→ Métricas detalhadas em formato Prometheus

GET /system/info
→ Informações do sistema: versão, uptime, recursos
```

## 9. Considerações de Implantação

### 9.1 Requisitos Mínimos

- **Python**: 3.8+
- **PostgreSQL**: 12+ com extensão PostGIS
- **Memória RAM**: 2GB mínimo (depende do tamanho da frota)
- **Armazenamento**: 10GB + crescimento diário estimado
- **Sistema Operacional**: Linux recomendado

### 9.2 Deployment

```bash
# Instalação
pip install -r requirements.txt

# Configuração
export DB_HOST="localhost"
export DB_USER="semob_user"
export FLASK_ENV="production"

# Execução
python main.py

# Ou como serviço systemd
sudo systemctl start semob-monitoramento
```

## 10. Roadmap e Melhorias Futuras

### Fase 1 (Atual)
- [x] Processamento em tempo real básico
- [x] Persistência CSV
- [x] API REST básica

### Fase 2 (Planejado)
- [ ] Cache Redis para consultas frequentes
- [ ] Dashboard Web em tempo real
- [ ] Alertas por SMS/Email para anomalias
- [ ] Integração com sistemas de bilhetagem

### Fase 3 (Futuro)
- [ ] Machine Learning para previsão de chegada
- [ ] Análise de otimização de rotas
- [ ] Relatórios avançados de performance

---

**Última Atualização**: Janeiro 2024  
**Versão do Sistema**: 1.2.0  
**Responsável Técnico**: Equipe SEMOB - Desenvolvimento