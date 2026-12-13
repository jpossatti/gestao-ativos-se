CREATE DATABASE IF NOT EXISTS gestao_ativos_se
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE gestao_ativos_se;

-- ============================================================================
-- 1. HIERARQUIA FÍSICA: SUBESTAÇÕES -> BAYS -> ATIVOS
-- ============================================================================

CREATE TABLE subestacoes (
    id_subestacao INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    codigo_ons VARCHAR(30) NOT NULL UNIQUE,
    nome VARCHAR(120) NOT NULL,
    regional VARCHAR(80) NULL,
    uf CHAR(2) NULL,
    cidade VARCHAR(100) NULL,
    ativo_cadastro TINYINT(1) NOT NULL DEFAULT 1,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE bays (
    id_bay INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_subestacao INT UNSIGNED NOT NULL,
    codigo_bay VARCHAR(40) NOT NULL,
    descricao VARCHAR(150) NOT NULL,
    tensao_nominal_kv DECIMAL(6,2) NOT NULL,
    topologia_barramento VARCHAR(60) NULL, -- Ex: Barra Principal e Transferência, Barra Dupla, Disjuntor e Meio
    ativo_cadastro TINYINT(1) NOT NULL DEFAULT 1,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_bay_subestacao
        FOREIGN KEY (id_subestacao) REFERENCES subestacoes(id_subestacao)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uk_bay_subestacao_codigo (id_subestacao, codigo_bay)
) ENGINE=InnoDB;

CREATE TABLE ativos (
    id_ativo INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_bay INT UNSIGNED NOT NULL,
    tag VARCHAR(60) NOT NULL UNIQUE,
    nome_equipamento VARCHAR(150) NOT NULL,
    familia_equipamento ENUM(
        'TRANSFORMADOR_POTENCIA',
        'DISJUNTOR',
        'SECCIONADORA',
        'TC',
        'TP',
        'RELE_PROTECAO',
        'RETIFICADOR',
        'BANCO_BATERIAS',
        'OUTROS'
    ) NOT NULL,
    tensao_nominal_kv DECIMAL(6,2) NULL,
    fabricante VARCHAR(100) NULL,
    modelo VARCHAR(100) NULL,
    numero_serie VARCHAR(100) NULL,
    data_fabricacao DATE NULL,
    data_energizacao DATE NULL,
    vida_util_regulatoria_anos DECIMAL(5,2) NOT NULL DEFAULT 30.00,
    vida_util_tecnica_anos DECIMAL(5,2) NULL,
    tipo_contrato VARCHAR(80) NULL, -- Ex: Contrato 059, Licitado, RBSE
    status_operacional ENUM(
        'EM_OPERACAO',
        'RESERVA',
        'FORA_DE_OPERACAO',
        'EM_DESATIVACAO',
        'DESATIVADO'
    ) NOT NULL DEFAULT 'EM_OPERACAO',
    observacoes TEXT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_ativo_bay
        FOREIGN KEY (id_bay) REFERENCES bays(id_bay)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_ativo_familia (familia_equipamento),
    INDEX idx_ativo_status (status_operacional)
) ENGINE=InnoDB;

-- ============================================================================
-- 2. CRITICIDADE DO ATIVO (IMPACTO SISTÊMICO / REGULATÓRIO)
-- ============================================================================

CREATE TABLE criticidade_ativo (
    id_criticidade INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_ativo INT UNSIGNED NOT NULL UNIQUE,
    nivel_criticidade ENUM('A', 'B', 'C', 'N', 'Z') NOT NULL DEFAULT 'Z',
    criterio_impacto VARCHAR(255) NULL,
    data_definicao DATE NOT NULL,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_crit_ativo
        FOREIGN KEY (id_ativo) REFERENCES ativos(id_ativo)
        ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_crit_nivel (nivel_criticidade)
) ENGINE=InnoDB;

-- ============================================================================
-- 3. CATÁLOGO DE PONTOS DE MEDIÇÃO E REGISTROS DE INSPEÇÃO
-- ============================================================================

CREATE TABLE pontos_medicao_catalogo (
    id_ponto INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    familia_equipamento ENUM(
        'TRANSFORMADOR_POTENCIA',
        'DISJUNTOR',
        'SECCIONADORA',
        'TC',
        'TP',
        'RELE_PROTECAO',
        'RETIFICADOR',
        'BANCO_BATERIAS',
        'OUTROS'
    ) NOT NULL,
    codigo_ponto VARCHAR(40) NOT NULL UNIQUE,
    descricao_ponto VARCHAR(180) NOT NULL,
    tipo_medicao ENUM('BOOLEANO', 'NUMERICO') NOT NULL,
    unidade_medida VARCHAR(30) NULL, -- Ex: ppm, ms, uOhm, V, °C
    peso_condicao DECIMAL(4,2) NOT NULL DEFAULT 1.00,
    critico_para_operacao TINYINT(1) NOT NULL DEFAULT 0, -- 1 = se falhar, rebaixa fortemente a condição
    -- Para medições BOOLEANO: qual valor indica defeito ('SIM' ou 'NAO')
    valor_defeito_booleano ENUM('SIM', 'NAO') NULL DEFAULT 'SIM',
    -- Para medições NUMERICO: faixas de referência
    limite_normal_min DECIMAL(14,4) NULL,
    limite_normal_max DECIMAL(14,4) NULL,
    limite_alerta_min DECIMAL(14,4) NULL,
    limite_alerta_max DECIMAL(14,4) NULL,
    limite_critico_min DECIMAL(14,4) NULL,
    limite_critico_max DECIMAL(14,4) NULL,
    ativo_cadastro TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT chk_tipo_medicao_config
        CHECK (
            (tipo_medicao = 'BOOLEANO' AND valor_defeito_booleano IS NOT NULL)
            OR
            (tipo_medicao = 'NUMERICO')
        ),
    INDEX idx_ponto_familia (familia_equipamento)
) ENGINE=InnoDB;

CREATE TABLE registros_medicao (
    id_medicao BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_ativo INT UNSIGNED NOT NULL,
    id_ponto INT UNSIGNED NOT NULL,
    data_leitura DATETIME NOT NULL,
    valor_booleano ENUM('SIM', 'NAO') NULL,
    valor_numerico DECIMAL(14,4) NULL,
    origem_coleta VARCHAR(60) NULL, -- Ex: INSPECAO_CAMPO, ENSAIO_LABORATORIO, TELEMETRIA
    responsavel VARCHAR(100) NULL,
    observacao VARCHAR(255) NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_med_ativo
        FOREIGN KEY (id_ativo) REFERENCES ativos(id_ativo)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_med_ponto
        FOREIGN KEY (id_ponto) REFERENCES pontos_medicao_catalogo(id_ponto)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_med_ativo_ponto_data (id_ativo, id_ponto, data_leitura)
) ENGINE=InnoDB;

-- ============================================================================
-- 4. NOTAS DE MANUTENÇÃO E INDISPONIBILIDADE
-- ============================================================================

CREATE TABLE notas_manutencao (
    id_nota BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    numero_nota VARCHAR(40) NOT NULL UNIQUE,
    id_ativo INT UNSIGNED NOT NULL,
    classe_nota ENUM('N1', 'N2', 'N4', 'N5', 'N6') NOT NULL,
    -- N1: Preventiva/Periódica | N2: Corretiva | N4: Condição | N5: Estudo/Garantia | N6: Renovação
    status_nota ENUM('ABERTA', 'EM_EXECUCAO', 'AGUARDANDO_PROGRAMACAO', 'ENCERRADA', 'CANCELADA') NOT NULL DEFAULT 'ABERTA',
    prioridade ENUM('BAIXA', 'MEDIA', 'ALTA', 'EMERGENCIAL') NOT NULL DEFAULT 'MEDIA',
    descricao_problema TEXT NOT NULL,
    diagnostico_causa TEXT NULL,
    houve_parada TINYINT(1) NOT NULL DEFAULT 0,
    duracao_parada_horas DECIMAL(8,2) NOT NULL DEFAULT 0.00,
    data_abertura DATETIME NOT NULL,
    data_desejada_conclusao DATE NULL,
    data_encerramento DATETIME NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_nota_ativo
        FOREIGN KEY (id_ativo) REFERENCES ativos(id_ativo)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_duracao_parada
        CHECK (duracao_parada_horas >= 0),
    INDEX idx_nota_ativo_status (id_ativo, status_nota),
    INDEX idx_nota_classe_data (classe_nota, data_abertura)
) ENGINE=InnoDB;

-- ============================================================================
-- 5. AVALIAÇÃO CONSOLIDADA (CONDIÇÃO + SAÚDE) E AUDITORIA DE EXECUÇÃO
-- ============================================================================

CREATE TABLE avaliacao_ativos (
    id_avaliacao BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_ativo INT UNSIGNED NOT NULL,
    data_referencia DATE NOT NULL,
    -- Matriz de Condição (Curto Prazo / O&M): 0 a 5, 7 (Desativação), 8 (Reserva/Fora), 9 (Sem dados)
    nota_condicao TINYINT NOT NULL,
    descricao_condicao VARCHAR(120) NOT NULL,
    -- Matriz de Saúde (Longo Prazo / PIRA)
    indice_saude_pct DECIMAL(5,2) NULL, -- 0.00 a 100.00 (NULL quando status administrativo/sem dados)
    horizonte_renovacao ENUM('0-2 ANOS', '2-5 ANOS', '5-10 ANOS', '> 10 ANOS', 'NAO_APLICAVEL') NOT NULL,
    motivacao_renovacao ENUM('REFORCO', 'MELHORIA', 'PROVISORIO', 'MANUTENCAO_VIDA', 'NAO_CLASSIFICADO') NOT NULL DEFAULT 'NAO_CLASSIFICADO',
    flag_contingencia_ecr TINYINT(1) NOT NULL DEFAULT 0, -- 1 = exige plano de contingência ou ECR
    justificativa_resumo VARCHAR(255) NULL,
    calculado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_aval_ativo
        FOREIGN KEY (id_ativo) REFERENCES ativos(id_ativo)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_nota_condicao_valida
        CHECK (nota_condicao IN (0, 1, 2, 3, 4, 5, 7, 8, 9)),
    CONSTRAINT chk_indice_saude_range
        CHECK (indice_saude_pct IS NULL OR (indice_saude_pct >= 0.00 AND indice_saude_pct <= 100.00)),
    UNIQUE KEY uk_aval_ativo_data (id_ativo, data_referencia),
    INDEX idx_aval_data_cond_crit (data_referencia, nota_condicao),
    INDEX idx_aval_data_horizonte (data_referencia, horizonte_renovacao)
) ENGINE=InnoDB;

CREATE TABLE logs_processamento (
    id_log BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    etapa_processo VARCHAR(80) NOT NULL,
    data_referencia DATE NOT NULL,
    inicio_execucao DATETIME NOT NULL,
    fim_execucao DATETIME NULL,
    status_execucao ENUM('EM_ANDAMENTO', 'SUCESSO', 'SUCESSO_COM_AVISOS', 'ERRO') NOT NULL DEFAULT 'EM_ANDAMENTO',
    total_ativos_processados INT UNSIGNED NOT NULL DEFAULT 0,
    total_erros INT UNSIGNED NOT NULL DEFAULT 0,
    mensagem_resumo TEXT NULL
) ENGINE=InnoDB;