USE gestao_ativos_se;

-- ============================================================================
-- 1. CATÁLOGO DE PONTOS DE MEDIÇÃO POR FAMÍLIA DE EQUIPAMENTO
-- ============================================================================

INSERT INTO pontos_medicao_catalogo (
    familia_equipamento, codigo_ponto, descricao_ponto, tipo_medicao,
    unidade_medida, peso_condicao, critico_para_operacao, valor_defeito_booleano,
    limite_normal_min, limite_normal_max, limite_alerta_min, limite_alerta_max,
    limite_critico_min, limite_critico_max, ativo_cadastro
) VALUES
-- Transformador de Potência
('TRANSFORMADOR_POTENCIA', 'TRF_VAZ_OLEO', 'Vazamento ativo de óleo isolante no tanque ou radiadores', 'BOOLEANO',
 NULL, 2.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('TRANSFORMADOR_POTENCIA', 'TRF_BUCHHOLZ', 'Atuação ou alarme de gás/óleo no relé Buchholz', 'BOOLEANO',
 NULL, 3.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('TRANSFORMADOR_POTENCIA', 'TRF_RUIDO_COMUT', 'Ruído anormal no comutador de derivação sob carga (OLTC)', 'BOOLEANO',
 NULL, 2.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('TRANSFORMADOR_POTENCIA', 'TRF_H2_PPM', 'Concentração de Hidrogênio (H2) na cromatografia (DGA)', 'NUMERICO',
 'ppm', 2.00, 1, NULL, 0.0000, 100.0000, 100.0001, 300.0000, 300.0001, 99999.0000, 1),
('TRANSFORMADOR_POTENCIA', 'TRF_C2H4_PPM', 'Concentração de Etileno (C2H4) na cromatografia (DGA)', 'NUMERICO',
 'ppm', 2.50, 1, NULL, 0.0000, 50.0000, 50.0001, 150.0000, 150.0001, 99999.0000, 1),

-- Disjuntor
('DISJUNTOR', 'DJ_BAIXA_PRESSAO', 'Alarme ou bloqueio por baixa pressão de gás SF6 / ar comprimido', 'BOOLEANO',
 NULL, 2.50, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('DISJUNTOR', 'DJ_VAZ_MECANISMO', 'Vazamento de óleo/fluido no comando ou falha de mola', 'BOOLEANO',
 NULL, 2.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('DISJUNTOR', 'DJ_RES_CONTATO', 'Resistência de contato dos polos principais', 'NUMERICO',
 'uOhm', 1.80, 1, NULL, 0.0000, 60.0000, 60.0001, 100.0000, 100.0001, 99999.0000, 1),
('DISJUNTOR', 'DJ_TEMPO_ABERT', 'Tempo de abertura do polo (média/discrepância)', 'NUMERICO',
 'ms', 1.80, 1, NULL, 15.0000, 45.0000, 45.0001, 60.0000, 60.0001, 99999.0000, 1),

-- Seccionadora
('SECCIONADORA', 'SEC_TRAVAMENTO', 'Falha de acionamento motorizado ou desalinhamento de lâminas', 'BOOLEANO',
 NULL, 1.80, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('SECCIONADORA', 'SEC_AQUEC_CONT', 'Aquecimento excessivo em contatos principais / terminais', 'BOOLEANO',
 NULL, 2.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),

-- Relé de Proteção
('RELE_PROTECAO', 'REL_FALHA_SELF', 'Alarme de falha interna / watchdog / perda de comunicação IEC/GOOSE', 'BOOLEANO',
 NULL, 2.50, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('RELE_PROTECAO', 'REL_TEMP_PAINEL', 'Temperatura interna do cubículo/painel de proteção', 'NUMERICO',
 '°C', 1.20, 0, NULL, 10.0000, 40.0000, 40.0001, 55.0000, 55.0001, 120.0000, 1),

-- Banco de Baterias
('BANCO_BATERIAS', 'BAT_VAZ_SULF', 'Vazamento de eletrólito, sulfatação severa ou trinca de vaso', 'BOOLEANO',
 NULL, 2.00, 1, 'SIM', NULL, NULL, NULL, NULL, NULL, NULL, 1),
('BANCO_BATERIAS', 'BAT_TENSAO_FLUT', 'Tensão total do banco em flutuação (sistema 125 Vcc)', 'NUMERICO',
 'V', 2.00, 1, NULL, 132.0000, 138.0000, 126.0000, 131.9999, 0.0000, 125.9999, 1);

-- ============================================================================
-- 2. SUBESTAÇÃO MODELO, BAYS E ATIVOS INICIAIS
-- ============================================================================

INSERT INTO subestacoes (codigo_ons, nome, regional, uf, cidade, ativo_cadastro)
VALUES ('SE_MOD_138', 'Subestação Modelo 138/13,8 kV', 'Regional Noroeste', 'SP', 'Pereira Barreto', 1);

SET @id_se = LAST_INSERT_ID();

INSERT INTO bays (id_subestacao, codigo_bay, descricao, tensao_nominal_kv, topologia_barramento, ativo_cadastro)
VALUES
(@id_se, 'BAY_TR01', 'Bay Transformador TR-01 138/13,8 kV', 138.00, 'Barra Dupla', 1),
(@id_se, 'BAY_LT01', 'Bay Linha de Transmissão LT-01 138 kV', 138.00, 'Barra Dupla', 1),
(@id_se, 'BAY_SA01', 'Bay Serviços Auxiliares CC 125 V', 13.80, 'Barra Simples', 1);

SELECT id_bay INTO @id_bay_tr FROM bays WHERE codigo_bay = 'BAY_TR01' LIMIT 1;
SELECT id_bay INTO @id_bay_lt FROM bays WHERE codigo_bay = 'BAY_LT01' LIMIT 1;
SELECT id_bay INTO @id_bay_sa FROM bays WHERE codigo_bay = 'BAY_SA01' LIMIT 1;

INSERT INTO ativos (
    id_bay, tag, nome_equipamento, familia_equipamento, tensao_nominal_kv,
    fabricante, modelo, numero_serie, data_fabricacao, data_energizacao,
    vida_util_regulatoria_anos, vida_util_tecnica_anos, tipo_contrato, status_operacional
) VALUES
(@id_bay_tr, 'TR-01', 'Transformador de Potência TR-01 25 MVA', 'TRANSFORMADOR_POTENCIA', 138.00,
 'WEG', 'TR-25MVA-138', 'SN-TR01-2004', '2004-03-15', '2004-08-20',
 30.00, 35.00, 'Contrato 059', 'EM_OPERACAO'),

(@id_bay_lt, 'DJ-141', 'Disjuntor SF6 DJ-141 138 kV', 'DISJUNTOR', 138.00,
 'ABB', 'LTB-145D1', 'SN-DJ141-2015', '2015-01-10', '2015-06-01',
 30.00, 30.00, 'Licitado', 'EM_OPERACAO'),

(@id_bay_lt, 'SC-141A', 'Seccionadora de Barra SC-141A 138 kV', 'SECCIONADORA', 138.00,
 'Siemens', '3AS1-145', 'SN-SC141A-1998', '1998-05-20', '1998-11-10',
 30.00, 32.00, 'Contrato 059', 'EM_OPERACAO'),

(@id_bay_lt, 'REL-87L-01', 'Relé Diferencial de Linha REL-87L-01', 'RELE_PROTECAO', 138.00,
 'SEL', 'SEL-411L', 'SN-REL87L-2021', '2021-02-18', '2021-07-12',
 15.00, 18.00, 'Licitado', 'EM_OPERACAO'),

(@id_bay_sa, 'BAT-125V-01', 'Banco de Baterias Chumbo-Ácido 125 Vcc', 'BANCO_BATERIAS', 13.80,
 'C&D Technologies', 'LCR-125V-200AH', 'SN-BAT01-2019', '2019-09-01', '2019-12-05',
 10.00, 12.00, 'Contrato 059', 'EM_OPERACAO');

-- ============================================================================
-- 3. CRITICIDADE INICIAL DOS ATIVOS
-- ============================================================================

INSERT INTO criticidade_ativo (id_ativo, nivel_criticidade, criterio_impacto, data_definicao)
SELECT id_ativo, 'A', 'Ativo crítico de transformação / interligação principal', CURDATE()
FROM ativos WHERE tag IN ('TR-01', 'DJ-141', 'REL-87L-01', 'BAT-125V-01')
UNION ALL
SELECT id_ativo, 'B', 'Seccionadora associada a bay de linha com manobra programada', CURDATE()
FROM ativos WHERE tag = 'SC-141A';

-- ============================================================================
-- 4. MEDIÇÕES INICIAIS E NOTA DE MANUTENÇÃO DE EXEMPLO
-- ============================================================================

SELECT id_ativo INTO @id_tr01 FROM ativos WHERE tag = 'TR-01' LIMIT 1;
SELECT id_ativo INTO @id_dj141 FROM ativos WHERE tag = 'DJ-141' LIMIT 1;
SELECT id_ativo INTO @id_sc141a FROM ativos WHERE tag = 'SC-141A' LIMIT 1;
SELECT id_ativo INTO @id_rel01 FROM ativos WHERE tag = 'REL-87L-01' LIMIT 1;
SELECT id_ativo INTO @id_bat01 FROM ativos WHERE tag = 'BAT-125V-01' LIMIT 1;

SELECT id_ponto INTO @p_tr_vaz FROM pontos_medicao_catalogo WHERE codigo_ponto = 'TRF_VAZ_OLEO' LIMIT 1;
SELECT id_ponto INTO @p_tr_h2 FROM pontos_medicao_catalogo WHERE codigo_ponto = 'TRF_H2_PPM' LIMIT 1;
SELECT id_ponto INTO @p_dj_res FROM pontos_medicao_catalogo WHERE codigo_ponto = 'DJ_RES_CONTATO' LIMIT 1;
SELECT id_ponto INTO @p_sc_aq FROM pontos_medicao_catalogo WHERE codigo_ponto = 'SEC_AQUEC_CONT' LIMIT 1;
SELECT id_ponto INTO @p_rel_f FROM pontos_medicao_catalogo WHERE codigo_ponto = 'REL_FALHA_SELF' LIMIT 1;
SELECT id_ponto INTO @p_bat_v FROM pontos_medicao_catalogo WHERE codigo_ponto = 'BAT_VAZ_SULF' LIMIT 1;

INSERT INTO registros_medicao (
    id_ativo, id_ponto, data_leitura, valor_booleano, valor_numerico, origem_coleta, responsavel, observacao
) VALUES
(@id_tr01, @p_tr_vaz, NOW() - INTERVAL 3 DAY, 'NAO', NULL, 'INSPECAO_CAMPO', 'Equipe O&M', 'Sem vazamento visível'),
(@id_tr01, @p_tr_h2, NOW() - INTERVAL 15 DAY, NULL, 185.0000, 'ENSAIO_LABORATORIO', 'Lab DGA', 'H2 em faixa de alerta moderado'),
(@id_dj141, @p_dj_res, NOW() - INTERVAL 7 DAY, NULL, 38.5000, 'INSPECAO_CAMPO', 'Equipe Manutenção', 'Resistência de contato normal'),
(@id_sc141a, @p_sc_aq, NOW() - INTERVAL 2 DAY, 'SIM', NULL, 'INSPECAO_CAMPO', 'Termografia', 'Ponto quente detectado em contato móvel fase B'),
(@id_rel01, @p_rel_f, NOW() - INTERVAL 1 DAY, 'NAO', NULL, 'TELEMETRIA', 'SCADA', 'Sem alarmes internos'),
(@id_bat01, @p_bat_v, NOW() - INTERVAL 1 DAY, 'NAO', NULL, 'INSPECAO_CAMPO', 'Equipe O&M', 'Elementos íntegros');

INSERT INTO notas_manutencao (
    numero_nota, id_ativo, classe_nota, status_nota, prioridade,
    descricao_problema, houve_parada, duracao_parada_horas, data_abertura, data_desejada_conclusao
) VALUES (
    'NOTA-2026-0001',
    @id_sc141a,
    'N4',
    'ABERTA',
    'ALTA',
    'Aquecimento em contato da seccionadora SC-141A identificado em inspeção termográfica; programar limpeza e reaperto.',
    0,
    0.00,
    NOW() - INTERVAL 2 DAY,
    CURDATE() + INTERVAL 10 DAY
);