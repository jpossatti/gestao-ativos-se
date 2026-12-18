#!/usr/bin/env python3
"""
Gerador Autônomo de Dados Sintéticos — Projeto Mini-CMA (ISO 55000)
Alinhado exatamente ao esquema relacional `gestao_ativos_se` (criacao_bd.sql).

Ordem de inserção respeitando chaves estrangeiras:
  1. subestacoes -> 2. bays -> 3. ativos -> 4. criticidade_ativo
  5. pontos_medicao_catalogo -> 6. registros_medicao & 7. notas_manutencao
  8. avaliacao_ativos & 9. logs_processamento

Modos de execução:
  1. Incremental (padrão):
     python seed_generator.py --modo incrementar --qtd 20
  2. Reset com trava de segurança:
     python seed_generator.py --modo reset --confirmar --qtd 25
  3. Reprodutível com semente fixa:
     python seed_generator.py --modo incrementar --qtd 10 --seed 42
"""

import argparse
import os
import random
import re
import sys
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

import mysql.connector

# ==============================================================================
# CONFIGURAÇÃO DE CONEXÃO COM O BANCO DE DADOS
# ==============================================================================
DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "gestao_ativos_se"),
}

# ==============================================================================
# CATÁLOGOS DE DOMÍNIO (SUBESTAÇÕES PORTUGUESAS, FAMÍLIAS E DEFEITOS)
# ==============================================================================
SUBESTACOES_PORTUGAL: List[Dict[str, object]] = [
    {"codigo_ons": "PT-POR-230", "nome": "SE Porto 230/138 kV", "regional": "Norte PT", "uf": "PT", "cidade": "Porto", "tensao_alta": 230.0, "tensao_media": 138.0},
    {"codigo_ons": "PT-COI-138", "nome": "SE Coimbra 138/69 kV", "regional": "Centro PT", "uf": "PT", "cidade": "Coimbra", "tensao_alta": 138.0, "tensao_media": 69.0},
    {"codigo_ons": "PT-BRA-138", "nome": "SE Braga 138/13,8 kV", "regional": "Norte PT", "uf": "PT", "cidade": "Braga", "tensao_alta": 138.0, "tensao_media": 13.8},
    {"codigo_ons": "PT-AVE-230", "nome": "SE Aveiro 230/69 kV", "regional": "Centro PT", "uf": "PT", "cidade": "Aveiro", "tensao_alta": 230.0, "tensao_media": 69.0},
    {"codigo_ons": "PT-EVO-138", "nome": "SE Évora 138/13,8 kV", "regional": "Sul PT", "uf": "PT", "cidade": "Évora", "tensao_alta": 138.0, "tensao_media": 13.8},
    {"codigo_ons": "PT-FAR-138", "nome": "SE Faro 138/69 kV", "regional": "Sul PT", "uf": "PT", "cidade": "Faro", "tensao_alta": 138.0, "tensao_media": 69.0},
]

FAMILIAS_CONFIG: Dict[str, Dict[str, object]] = {
    "DISJUNTOR": {
        "prefixo": "DJ",
        "vida_util": 30.0,
        "fabricantes": [("ABB", "LTB 145D1"), ("Siemens", "3AP1 FG"), ("GE Grid", "GL312")],
        "ponto": ("DJ_RES_CONTATO", "Resistência de Contato Principal", "uOhm", (28.0, 58.0), (110.0, 210.0)),
    },
    "SECCIONADORA": {
        "prefixo": "SEC",
        "vida_util": 30.0,
        "fabricantes": [("Hapam", "SSB II 145"), ("Coelme", "VR2D"), ("Siemens", "3DS2")],
        "ponto": ("SEC_AQUEC_CONT", "Delta-T Termográfico nos Contatos", "°C", (4.0, 16.0), (34.0, 68.0)),
    },
    "TRANSFORMADOR_POTENCIA": {
        "prefixo": "TR",
        "vida_util": 35.0,
        "fabricantes": [("WEG", "TF-40MVA"), ("Efacec", "TP-60MVA"), ("Hitachi Energy", "TR-50MVA")],
        "ponto": ("TRF_H2_PPM", "Gás Hidrogênio Dissolvido (DGA H2)", "ppm", (15.0, 75.0), (165.0, 420.0)),
    },
    "RELE_PROTECAO": {
        "prefixo": "REL",
        "vida_util": 15.0,
        "fabricantes": [("SEL", "SEL-411L"), ("Siemens", "SIPROTEC 7SL87"), ("ABB", "REL670")],
        "ponto": ("REL_TEMP_CPU", "Temperatura Interna da Unidade CPU", "°C", (32.0, 48.0), (68.0, 82.0)),
    },
    "BANCO_BATERIAS": {
        "prefixo": "BAT",
        "vida_util": 10.0,
        "fabricantes": [("Saft", "SBM 125V"), ("Tudor", "OPzS 125V"), ("Enersys", "PowerSafe 125V")],
        "ponto": ("BAT_IMP_INT", "Impedância Interna Média dos Elementos", "mOhm", (1.2, 2.8), (5.5, 9.8)),
    },
}

DEFEITOS_OM: Dict[str, List[Tuple[str, str, str]]] = {
    "DISJUNTOR": [
        ("N2", "ALTA", "Anomalia no tempo de abertura da bobina de trip 1."),
        ("N4", "EMERGENCIAL", "Queda de pressão de gás SF6 no polo central com alarme ativo."),
        ("N1", "MEDIA", "Inspeção e lubrificação preventiva do mecanismo de mola."),
    ],
    "SECCIONADORA": [
        ("N4", "EMERGENCIAL", "Ponto quente severo identificado na pinça fixa fase B via termografia."),
        ("N2", "ALTA", "Desalinhamento mecânico no acoplamento de manobra motorizada."),
        ("N1", "MEDIA", "Reaperto de conexões de aterramento da estrutura."),
    ],
    "TRANSFORMADOR_POTENCIA": [
        ("N4", "EMERGENCIAL", "Evolução acelerada de gases combustíveis (H2/C2H2) na análise cromatográfica."),
        ("N2", "ALTA", "Vazamento ativo de óleo isolante na gaxeta do radiador 2."),
        ("N1", "MEDIA", "Substituição de sílica-gel saturada no conservador de óleo."),
    ],
    "RELE_PROTECAO": [
        ("N2", "ALTA", "Falha intermitente na porta óptica de teleproteção (canal 87L)."),
        ("N4", "EMERGENCIAL", "Alarme de supervisão interna de fonte auxiliar DC no IED."),
        ("N1", "BAIXA", "Atualização de ajuste de oscilografia e sincronismo IRIG-B."),
    ],
    "BANCO_BATERIAS": [
        ("N4", "EMERGENCIAL", "Desvio crítico de tensão de flutuação em 3 vasos do banco 125Vcc."),
        ("N2", "ALTA", "Sulfatação incipiente nos bornes intercelulares do ramo positivo."),
        ("N1", "MEDIA", "Teste de capacidade e limpeza preventiva das conexões."),
    ],
}

# Perfis probabilísticos para garantir diversidade realista de cenários ISO 55000
PERFIS_SAUDE = [
    ("NORMAL", 0.45),
    ("ENVELHECIMENTO_PIRA", 0.20),
    ("DEGRADACAO_PREDITIVA", 0.15),
    ("PASSIVO_OM", 0.10),
    ("FIM_VIDA_UTIL", 0.10),
]


# ==============================================================================
# FUNÇÕES AUXILIARES DE BANCO E GERAÇÃO
# ==============================================================================
def escolher_perfil(rng: random.Random) -> str:
    r = rng.random()
    acumulado = 0.0
    for perfil, prob in PERFIS_SAUDE:
        acumulado += prob
        if r <= acumulado:
            return perfil
    return "NORMAL"


def obter_colunas_tabela(cursor, tabela: str) -> set:
    cursor.execute(f"SHOW COLUMNS FROM `{tabela}`")
    return {row["Field"] for row in cursor.fetchall()}


def inserir_dinamico(cursor, tabela: str, dados: Dict[str, object], colunas_validas: set) -> int:
    filtrados = {k: v for k, v in dados.items() if k in colunas_validas}
    colunas_sql = ", ".join(f"`{k}`" for k in filtrados.keys())
    placeholders = ", ".join(["%s"] * len(filtrados))
    sql = f"INSERT INTO `{tabela}` ({colunas_sql}) VALUES ({placeholders})"
    cursor.execute(sql, list(filtrados.values()))
    return cursor.lastrowid


def garantir_subestacoes_e_bays(cursor) -> Dict[str, List[int]]:
    """1. Insere subestações portuguesas e 2. insere bays vinculados a id_subestacao."""
    colunas_se = obter_colunas_tabela(cursor, "subestacoes")
    colunas_bays = obter_colunas_tabela(cursor, "bays")

    cursor.execute("SELECT id_subestacao, codigo_ons, nome FROM subestacoes")
    existentes_se = cursor.fetchall()
    mapa_id_se: Dict[str, int] = {}
    for row in existentes_se:
        if row["nome"]:
            mapa_id_se[row["nome"]] = row["id_subestacao"]
        if row["codigo_ons"]:
            mapa_id_se[row["codigo_ons"]] = row["id_subestacao"]

    mapa_bays: Dict[str, List[int]] = {str(se["nome"]): [] for se in SUBESTACOES_PORTUGAL}

    for se in SUBESTACOES_PORTUGAL:
        nome_se = str(se["nome"])
        cod_ons = str(se["codigo_ons"])
        if nome_se in mapa_id_se:
            id_se = mapa_id_se[nome_se]
        elif cod_ons in mapa_id_se:
            id_se = mapa_id_se[cod_ons]
        else:
            payload_se = {
                "codigo_ons": cod_ons,
                "nome": nome_se,
                "regional": se["regional"],
                "uf": se["uf"],
                "cidade": se["cidade"],
                "ativo_cadastro": 1,
            }
            id_se = inserir_dinamico(cursor, "subestacoes", payload_se, colunas_se)
            mapa_id_se[nome_se] = id_se

        cursor.execute("SELECT id_bay FROM bays WHERE id_subestacao = %s", (id_se,))
        bays_se = [row["id_bay"] for row in cursor.fetchall()]

        if not bays_se:
            cidade_slug = str(se["cidade"]).upper()[:3]
            vaos = [
                (f"BAY-{cidade_slug}-LT01", "Vão de Linha de Transmissão 01", se["tensao_alta"], "Barra Dupla"),
                (f"BAY-{cidade_slug}-TR01", "Vão de Transformação Principal 01", se["tensao_alta"], "Barra Principal e Transferência"),
                (f"BAY-{cidade_slug}-SA01", "Vão de Serviços Auxiliares", se["tensao_media"], "Barra Simples"),
            ]
            for cod_bay, desc_bay, tensao_kv, topologia in vaos:
                payload_bay = {
                    "id_subestacao": id_se,
                    "codigo_bay": cod_bay,
                    "descricao": desc_bay,
                    "tensao_nominal_kv": tensao_kv,
                    "topologia_barramento": topologia,
                    "ativo_cadastro": 1,
                }
                id_bay = inserir_dinamico(cursor, "bays", payload_bay, colunas_bays)
                bays_se.append(id_bay)

        mapa_bays[nome_se] = bays_se

    return mapa_bays


def garantir_catalogo_pontos(cursor) -> Dict[str, int]:
    """Garante pontos de medição numéricos no catálogo alinhados à família e CHECK constraint."""
    colunas = obter_colunas_tabela(cursor, "pontos_medicao_catalogo")
    cursor.execute("SELECT id_ponto, codigo_ponto FROM pontos_medicao_catalogo")
    mapa = {row["codigo_ponto"]: row["id_ponto"] for row in cursor.fetchall()}

    for familia, cfg in FAMILIAS_CONFIG.items():
        codigo, descricao, unidade, faixa_ok, faixa_crit = cfg["ponto"]
        if codigo not in mapa:
            payload = {
                "familia_equipamento": familia,
                "codigo_ponto": codigo,
                "descricao_ponto": descricao,
                "tipo_medicao": "NUMERICO",
                "unidade_medida": unidade,
                "peso_condicao": 1.00,
                "critico_para_operacao": 1,
                "limite_normal_min": faixa_ok[0],
                "limite_normal_max": faixa_ok[1],
                "limite_alerta_min": faixa_ok[1],
                "limite_alerta_max": round(faixa_crit[0] * 0.95, 2),
                "limite_critico_min": faixa_crit[0],
                "limite_critico_max": faixa_crit[1],
                "ativo_cadastro": 1,
            }
            mapa[codigo] = inserir_dinamico(cursor, "pontos_medicao_catalogo", payload, colunas)

    return mapa


def obter_proximos_indices(cursor) -> Tuple[Dict[str, int], int]:
    """Lê tags e números de nota existentes para evitar qualquer colisão no modo incremental."""
    cursor.execute("SELECT tag FROM ativos")
    max_por_prefixo = {str(cfg["prefixo"]): 100 for cfg in FAMILIAS_CONFIG.values()}
    for row in cursor.fetchall():
        tag = row["tag"] or ""
        m = re.match(r"^([A-Z]+)-(\d+)", tag)
        if m and m.group(1) in max_por_prefixo:
            num = int(m.group(2))
            if num >= max_por_prefixo[m.group(1)]:
                max_por_prefixo[m.group(1)] = num + 1

    cursor.execute("SELECT numero_nota FROM notas_manutencao")
    max_nota = 1
    for row in cursor.fetchall():
        nn = row["numero_nota"] or ""
        m = re.search(r"(\d+)$", nn)
        if m:
            val = int(m.group(1))
            if val >= max_nota:
                max_nota = val + 1

    return max_por_prefixo, max_nota


def resetar_banco(cursor):
    """Limpa tabelas na ordem inversa das foreign keys e reinicia AUTO_INCREMENT."""
    tabelas_ordem = [
        "logs_processamento",
        "avaliacao_ativos",
        "registros_medicao",
        "notas_manutencao",
        "criticidade_ativo",
        "ativos",
        "bays",
        "subestacoes",
    ]
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    try:
        for tabela in tabelas_ordem:
            cursor.execute(f"TRUNCATE TABLE `{tabela}`")
    finally:
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")


# ==============================================================================
# MOTOR DE AVALIAÇÃO (RECALCULA AVALIACAO_ATIVOS PARA TODO O BANCO)
# ==============================================================================
def recalcular_avaliacoes_iso55000(cursor):
    """Consolida `avaliacao_ativos` e registra execução em `logs_processamento`."""
    colunas_av = obter_colunas_tabela(cursor, "avaliacao_ativos")
    colunas_log = obter_colunas_tabela(cursor, "logs_processamento")

    cursor.execute("""
        SELECT a.id_ativo, a.tag, a.familia_equipamento, a.data_energizacao,
               a.vida_util_regulatoria_anos,
               COALESCE(c.nivel_criticidade, 'B') AS nivel_criticidade
        FROM ativos a
        LEFT JOIN criticidade_ativo c ON a.id_ativo = c.id_ativo
    """)
    ativos = cursor.fetchall()

    hoje = date.today()
    agora = datetime.now()
    erros = 0

    for at in ativos:
        try:
            id_ativo = at["id_ativo"]
            vida_util = float(at["vida_util_regulatoria_anos"] or 30.0)
            data_energ = at["data_energizacao"] or date(hoje.year - 10, 1, 1)
            if isinstance(data_energ, datetime):
                data_energ = data_energ.date()

            idade_anos = round(max(0.5, (hoje - data_energ).days / 365.25), 1)
            consumo_vida_pct = round((idade_anos / vida_util) * 100.0, 1) if vida_util > 0 else 0.0

            cursor.execute("""
                SELECT p.codigo_ponto, r.valor_numerico
                FROM registros_medicao r
                JOIN pontos_medicao_catalogo p ON r.id_ponto = p.id_ponto
                WHERE r.id_ativo = %s
                ORDER BY r.data_leitura DESC, r.id_medicao DESC
            """, (id_ativo,))
            leituras = cursor.fetchall()
            ultimas: Dict[str, float] = {}
            for lt in leituras:
                cod = lt["codigo_ponto"]
                if cod not in ultimas and lt["valor_numerico"] is not None:
                    ultimas[cod] = float(lt["valor_numerico"])

            gatilhos: List[str] = []
            for cod, val in ultimas.items():
                if cod == "TRF_H2_PPM" and val > 150.0:
                    gatilhos.append("Crítico em TRF_H2_PPM")
                elif cod == "DJ_RES_CONTATO" and val > 100.0:
                    gatilhos.append("Crítico em DJ_RES_CONTATO")
                elif cod == "SEC_AQUEC_CONT" and val > 30.0:
                    gatilhos.append("Crítico em SEC_AQUEC_CONT")
                elif cod == "REL_TEMP_CPU" and val > 65.0:
                    gatilhos.append("Crítico em REL_TEMP_CPU")
                elif cod == "BAT_IMP_INT" and val > 5.0:
                    gatilhos.append("Crítico em BAT_IMP_INT")

            cursor.execute("""
                SELECT numero_nota, prioridade
                FROM notas_manutencao
                WHERE id_ativo = %s AND status_nota IN ('ABERTA', 'EM_EXECUCAO', 'AGUARDANDO_PROGRAMACAO')
            """, (id_ativo,))
            for n in cursor.fetchall():
                if (n["prioridade"] or "").upper() in ("ALTA", "EMERGENCIAL"):
                    gatilhos.append(f"Nota aberta ({n['numero_nota']})")

            if gatilhos:
                nota_cond = 1
                desc_cond = "Crítico / risco relevante à operação"
                horizonte = "0-2 ANOS"
                saude_pct = round(max(15.0, min(95.0, 66.0 - (consumo_vida_pct * 0.34) - (len(gatilhos) * 7.5))), 2)
                origem = " | ".join(gatilhos)
            else:
                nota_cond = 5
                desc_cond = "Normal / dentro dos padrões"
                if consumo_vida_pct >= 85.0:
                    horizonte = "0-2 ANOS"
                elif consumo_vida_pct >= 60.0:
                    horizonte = "5-10 ANOS"
                else:
                    horizonte = "> 10 ANOS"
                saude_pct = round(max(45.0, min(98.0, 100.0 - (consumo_vida_pct * 0.45))), 2)
                origem = "Medições normais e sem anomalias críticas"

            motivacao = "MANUTENCAO_VIDA" if consumo_vida_pct >= 85.0 else "MELHORIA"
            flag_ecr = 1 if (at["nivel_criticidade"] == "A" and nota_cond == 1) else 0
            justificativa = f"{origem} | Idade {idade_anos:.1f}a / Vida {vida_util:.1f}a ({consumo_vida_pct:.0f}%)"[:250]

            cursor.execute("DELETE FROM avaliacao_ativos WHERE id_ativo = %s AND data_referencia = %s", (id_ativo, hoje))
            payload_av = {
                "id_ativo": id_ativo,
                "data_referencia": hoje,
                "nota_condicao": nota_cond,
                "descricao_condicao": desc_cond,
                "indice_saude_pct": saude_pct,
                "horizonte_renovacao": horizonte,
                "motivacao_renovacao": motivacao,
                "flag_contingencia_ecr": flag_ecr,
                "justificativa_resumo": justificativa,
                "calculado_em": agora,
            }
            inserir_dinamico(cursor, "avaliacao_ativos", payload_av, colunas_av)
        except Exception:
            erros += 1
            raise

    payload_log = {
        "etapa_processo": "SEED_GENERATOR_AVALIACAO",
        "data_referencia": hoje,
        "inicio_execucao": agora,
        "fim_execucao": datetime.now(),
        "status_execucao": "SUCESSO" if erros == 0 else "SUCESSO_COM_AVISOS",
        "total_ativos_processados": len(ativos),
        "total_erros": erros,
        "mensagem_resumo": f"Avaliação consolidada para {len(ativos)} ativos.",
    }
    inserir_dinamico(cursor, "logs_processamento", payload_log, colunas_log)


# ==============================================================================
# ROTINA PRINCIPAL DE GERAÇÃO DE LOTES
# ==============================================================================
def gerar_lote_ativos(qtd: int, modo: str, seed: Optional[int]):
    rng = random.Random(seed)
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    try:
        if modo == "reset":
            print("[INFO] Executando RESET controlado das tabelas...")
            resetar_banco(cursor)

        colunas_ativos = obter_colunas_tabela(cursor, "ativos")
        colunas_crit = obter_colunas_tabela(cursor, "criticidade_ativo")
        colunas_med = obter_colunas_tabela(cursor, "registros_medicao")
        colunas_notas = obter_colunas_tabela(cursor, "notas_manutencao")

        mapa_bays = garantir_subestacoes_e_bays(cursor)
        mapa_pontos = garantir_catalogo_pontos(cursor)
        prox_por_prefixo, prox_nota = obter_proximos_indices(cursor)

        familias_lista = list(FAMILIAS_CONFIG.keys())
        hoje = date.today()
        agora = datetime.now()
        resumo_perfis: Dict[str, int] = {}

        for i in range(qtd):
            familia = familias_lista[i % len(familias_lista)] if qtd >= 5 else rng.choice(familias_lista)
            cfg = FAMILIAS_CONFIG[familia]
            prefixo = str(cfg["prefixo"])
            vida_util = float(cfg["vida_util"])
            fabricante, modelo = rng.choice(cfg["fabricantes"])

            se_info = rng.choice(SUBESTACOES_PORTUGAL)
            nome_se = str(se_info["nome"])
            cidade_sigla = str(se_info["cidade"]).upper()[:3]
            id_bay = rng.choice(mapa_bays[nome_se])

            seq = prox_por_prefixo[prefixo]
            prox_por_prefixo[prefixo] += 1
            tag = f"{prefixo}-{seq}-{cidade_sigla}"

            perfil = escolher_perfil(rng)
            resumo_perfis[perfil] = resumo_perfis.get(perfil, 0) + 1

            if perfil == "FIM_VIDA_UTIL":
                fator_idade = rng.uniform(0.86, 0.98)
            elif perfil == "ENVELHECIMENTO_PIRA":
                fator_idade = rng.uniform(0.63, 0.82)
            else:
                fator_idade = rng.uniform(0.12, 0.58)

            dias_idade = int(vida_util * fator_idade * 365.25)
            data_energizacao = hoje - timedelta(days=dias_idade)
            tensao_kv = se_info["tensao_alta"] if familia != "BANCO_BATERIAS" else 0.125

            payload_ativo = {
                "id_bay": id_bay,
                "tag": tag,
                "nome_equipamento": f"{familia.replace('_', ' ').title()} {tag}",
                "familia_equipamento": familia,
                "tensao_nominal_kv": tensao_kv,
                "fabricante": fabricante,
                "modelo": modelo,
                "numero_serie": f"SN-{cidade_sigla}-{seq:04d}",
                "data_fabricacao": data_energizacao - timedelta(days=180),
                "data_energizacao": data_energizacao,
                "vida_util_regulatoria_anos": vida_util,
                "vida_util_tecnica_anos": vida_util,
                "tipo_contrato": "Licitado",
                "status_operacional": "EM_OPERACAO",
                "observacoes": f"Gerado automaticamente para {nome_se} (perfil {perfil}).",
            }
            id_ativo = inserir_dinamico(cursor, "ativos", payload_ativo, colunas_ativos)

            nivel_crit = rng.choices(["A", "B", "C"], weights=[0.55, 0.35, 0.10], k=1)[0]
            payload_crit = {
                "id_ativo": id_ativo,
                "nivel_criticidade": nivel_crit,
                "criterio_impacto": f"Impacto sistêmico classe {nivel_crit} em {nome_se}",
                "data_definicao": hoje,
            }
            inserir_dinamico(cursor, "criticidade_ativo", payload_crit, colunas_crit)

            cod_ponto, _, _, faixa_ok, faixa_crit = cfg["ponto"]
            id_ponto = mapa_pontos[cod_ponto]
            qtd_leituras = rng.randint(4, 7)

            for idx_lt in range(qtd_leituras):
                dias_atras = (qtd_leituras - 1 - idx_lt) * rng.randint(35, 65)
                data_leitura = agora - timedelta(days=dias_atras)
                eh_ultima = idx_lt == (qtd_leituras - 1)

                if eh_ultima and perfil in ("DEGRADACAO_PREDITIVA", "FIM_VIDA_UTIL"):
                    valor = round(rng.uniform(faixa_crit[0], faixa_crit[1]), 2)
                elif not eh_ultima and perfil in ("DEGRADACAO_PREDITIVA", "FIM_VIDA_UTIL"):
                    progresso = (idx_lt + 1) / qtd_leituras
                    base = faixa_ok[0] + (faixa_crit[0] - faixa_ok[0]) * progresso
                    valor = round(base * rng.uniform(0.92, 1.05), 2)
                else:
                    valor = round(rng.uniform(faixa_ok[0], faixa_ok[1]), 2)

                payload_med = {
                    "id_ativo": id_ativo,
                    "id_ponto": id_ponto,
                    "data_leitura": data_leitura,
                    "valor_numerico": valor,
                    "origem_coleta": "TELEMETRIA",
                    "responsavel": "SEED_AUTO",
                    "observacao": f"Leitura gerada ({perfil})",
                }
                inserir_dinamico(cursor, "registros_medicao", payload_med, colunas_med)

            if rng.random() < 0.45:
                classe_h, prio_h, desc_h = rng.choice(DEFEITOS_OM[familia])
                num_nota_h = f"NOTA-2025-{prox_nota:04d}"
                prox_nota += 1
                abertura_h = agora - timedelta(days=rng.randint(120, 320))
                payload_nh = {
                    "numero_nota": num_nota_h,
                    "id_ativo": id_ativo,
                    "classe_nota": classe_h,
                    "status_nota": "ENCERRADA",
                    "prioridade": prio_h,
                    "descricao_problema": desc_h,
                    "houve_parada": 0,
                    "duracao_parada_horas": 0.0,
                    "data_abertura": abertura_h,
                    "data_encerramento": abertura_h + timedelta(days=rng.randint(3, 15)),
                }
                inserir_dinamico(cursor, "notas_manutencao", payload_nh, colunas_notas)

            if perfil == "PASSIVO_OM" or (perfil in ("DEGRADACAO_PREDITIVA", "FIM_VIDA_UTIL") and rng.random() < 0.60):
                opcoes_crit = [d for d in DEFEITOS_OM[familia] if d[1] in ("ALTA", "EMERGENCIAL")]
                classe_a, prio_a, desc_a = rng.choice(opcoes_crit)
                num_nota_a = f"NOTA-2026-{prox_nota:04d}"
                prox_nota += 1
                payload_na = {
                    "numero_nota": num_nota_a,
                    "id_ativo": id_ativo,
                    "classe_nota": classe_a,
                    "status_nota": "ABERTA",
                    "prioridade": prio_a,
                    "descricao_problema": desc_a,
                    "houve_parada": 0,
                    "duracao_parada_horas": 0.0,
                    "data_abertura": agora - timedelta(days=rng.randint(5, 60)),
                }
                inserir_dinamico(cursor, "notas_manutencao", payload_na, colunas_notas)

        recalcular_avaliacoes_iso55000(cursor)
        conn.commit()
        print(f"[SUCESSO] Modo '{modo}': {qtd} novos ativos gerados nas subestações portuguesas.")
        print(f"[PERFIS] Distribuição deste lote: {resumo_perfis}")
        print("[POWER BI] Basta clicar em 'Atualizar' no Power BI Desktop para carregar os novos dados.")

    except Exception as exc:
        conn.rollback()
        print(f"[ERRO] Falha durante a geração de dados: {exc}", file=sys.stderr)
        raise
    finally:
        cursor.close()
        conn.close()


def main():
    parser = argparse.ArgumentParser(
        description="Gerador Autônomo de Dados Sintéticos — Mini-CMA (ISO 55000)"
    )
    parser.add_argument(
        "--modo",
        choices=["incrementar", "reset"],
        default="incrementar",
        help="Modo de operação: 'incrementar' (padrão, soma novos registros) ou 'reset' (limpa e recria).",
    )
    parser.add_argument(
        "--qtd",
        type=int,
        default=15,
        help="Quantidade de novos ativos a serem gerados nesta execução (padrão: 15).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Semente numérica opcional para reproduzir exatamente o mesmo sorteio.",
    )
    parser.add_argument(
        "--confirmar",
        action="store_true",
        help="Obrigatório junto com --modo reset para confirmar a limpeza das tabelas.",
    )

    args = parser.parse_args()

    if args.modo == "reset" and not args.confirmar:
        print(
            "[BLOQUEADO] Para executar '--modo reset' e apagar os dados atuais, "
            "adicione explicitamente a flag '--confirmar'.",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.qtd <= 0:
        print("[ERRO] O parâmetro '--qtd' deve ser maior que zero.", file=sys.stderr)
        sys.exit(1)

    gerar_lote_ativos(qtd=args.qtd, modo=args.modo, seed=args.seed)


if __name__ == "__main__":
    main()