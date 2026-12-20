from __future__ import annotations

import os
from datetime import date, datetime
from typing import Any

import mysql.connector
from mysql.connector.pooling import MySQLConnectionPool


def get_db_config() -> dict[str, Any]:
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "database": os.getenv("DB_NAME", "gestao_ativos_se"),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASS", ""),
        "charset": "utf8mb4",
        "use_unicode": True,
    }


def criar_pool() -> MySQLConnectionPool:
    cfg = get_db_config()
    return MySQLConnectionPool(pool_name="se_pool", pool_size=4, **cfg)


def buscar_ativos_com_criticidade(conn) -> list[dict[str, Any]]:
    sql = """
        SELECT
            a.id_ativo,
            a.tag,
            a.nome_equipamento,
            a.familia_equipamento,
            a.tensao_nominal_kv,
            a.data_fabricacao,
            a.data_energizacao,
            a.vida_util_regulatoria_anos,
            a.vida_util_tecnica_anos,
            a.tipo_contrato,
            a.status_operacional,
            COALESCE(c.nivel_criticidade, 'Z') AS nivel_criticidade
        FROM ativos a
        LEFT JOIN criticidade_ativo c ON c.id_ativo = a.id_ativo
        ORDER BY a.id_ativo
    """
    with conn.cursor(dictionary=True) as cur:
        cur.execute(sql)
        return list(cur.fetchall())


def buscar_ultimas_medicoes_por_ativo(conn, id_ativo: int) -> list[dict[str, Any]]:
    sql = """
        SELECT
            rm.id_medicao,
            rm.id_ponto,
            rm.data_leitura,
            rm.valor_booleano,
            rm.valor_numerico,
            pmc.codigo_ponto,
            pmc.descricao_ponto,
            pmc.tipo_medicao,
            pmc.peso_condicao,
            pmc.critico_para_operacao,
            pmc.valor_defeito_booleano,
            pmc.limite_normal_min,
            pmc.limite_normal_max,
            pmc.limite_alerta_min,
            pmc.limite_alerta_max,
            pmc.limite_critico_min,
            pmc.limite_critico_max
        FROM registros_medicao rm
        INNER JOIN pontos_medicao_catalogo pmc ON pmc.id_ponto = rm.id_ponto
        INNER JOIN (
            SELECT id_ponto, MAX(data_leitura) AS max_data
            FROM registros_medicao
            WHERE id_ativo = %s
            GROUP BY id_ponto
        ) ult
            ON ult.id_ponto = rm.id_ponto
           AND ult.max_data = rm.data_leitura
        WHERE rm.id_ativo = %s
          AND pmc.ativo_cadastro = 1
        ORDER BY rm.id_medicao DESC
    """
    with conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (id_ativo, id_ativo))
        return list(cur.fetchall())


def buscar_notas_ativo(conn, id_ativo: int) -> list[dict[str, Any]]:
    sql = """
        SELECT
            id_nota,
            numero_nota,
            classe_nota,
            status_nota,
            prioridade,
            houve_parada,
            duracao_parada_horas,
            data_abertura,
            data_encerramento
        FROM notas_manutencao
        WHERE id_ativo = %s
    """
    with conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (id_ativo,))
        return list(cur.fetchall())


def salvar_avaliacao_ativo(conn, avaliacao: dict[str, Any]) -> None:
    sql = """
        INSERT INTO avaliacao_ativos (
            id_ativo,
            data_referencia,
            nota_condicao,
            descricao_condicao,
            indice_saude_pct,
            horizonte_renovacao,
            motivacao_renovacao,
            flag_contingencia_ecr,
            justificativa_resumo,
            calculado_em
        ) VALUES (
            %(id_ativo)s,
            %(data_referencia)s,
            %(nota_condicao)s,
            %(descricao_condicao)s,
            %(indice_saude_pct)s,
            %(horizonte_renovacao)s,
            %(motivacao_renovacao)s,
            %(flag_contingencia_ecr)s,
            %(justificativa_resumo)s,
            %(calculado_em)s
        )
        ON DUPLICATE KEY UPDATE
            nota_condicao = VALUES(nota_condicao),
            descricao_condicao = VALUES(descricao_condicao),
            indice_saude_pct = VALUES(indice_saude_pct),
            horizonte_renovacao = VALUES(horizonte_renovacao),
            motivacao_renovacao = VALUES(motivacao_renovacao),
            flag_contingencia_ecr = VALUES(flag_contingencia_ecr),
            justificativa_resumo = VALUES(justificativa_resumo),
            calculado_em = VALUES(calculado_em)
    """
    with conn.cursor() as cur:
        cur.execute(sql, avaliacao)


def inserir_log_inicio(conn, etapa: str, data_ref: date, inicio: datetime) -> int:
    sql = """
        INSERT INTO logs_processamento (
            etapa_processo, data_referencia, inicio_execucao, status_execucao
        ) VALUES (%s, %s, %s, 'EM_ANDAMENTO')
    """
    with conn.cursor() as cur:
        cur.execute(sql, (etapa, data_ref, inicio))
        return int(cur.lastrowid)


def atualizar_log_fim(
    conn,
    id_log: int,
    fim: datetime,
    status: str,
    total_processados: int,
    total_erros: int,
    mensagem: str,
) -> None:
    sql = """
        UPDATE logs_processamento
        SET fim_execucao = %s,
            status_execucao = %s,
            total_ativos_processados = %s,
            total_erros = %s,
            mensagem_resumo = %s
        WHERE id_log = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (fim, status, total_processados, total_erros, mensagem, id_log))