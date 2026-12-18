from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import date, datetime

try:
    from src_py.db import (
        atualizar_log_fim,
        buscar_ativos_com_criticidade,
        buscar_notas_ativo,
        buscar_ultimas_medicoes_por_ativo,
        criar_pool,
        inserir_log_inicio,
        salvar_avaliacao_ativo,
    )
    from src_py.engine import avaliar_ativo
except ModuleNotFoundError:
    from db import (
        atualizar_log_fim,
        buscar_ativos_com_criticidade,
        buscar_notas_ativo,
        buscar_ultimas_medicoes_por_ativo,
        criar_pool,
        inserir_log_inicio,
        salvar_avaliacao_ativo,
    )
    from engine import avaliar_ativo


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Motor de qualificação de ativos (Condição e Saúde)")
    parser.add_argument(
        "--data-ref",
        type=str,
        default=date.today().isoformat(),
        help="Data de referência no formato YYYY-MM-DD (padrão: hoje)",
    )
    return parser.parse_args()


def executar(data_referencia: date) -> None:
    pool = criar_pool()
    inicio = datetime.now()
    etapa = "ETAPA_4_MOTOR_QUALIFICACAO"

    conn_log = pool.get_connection()
    try:
        id_log = inserir_log_inicio(conn_log, etapa, data_referencia, inicio)
        conn_log.commit()
    finally:
        conn_log.close()

    total_processados = 0
    total_erros = 0
    mensagens_erro: list[str] = []

    conn = pool.get_connection()
    try:
        ativos = buscar_ativos_com_criticidade(conn)
        agora = datetime.now()

        for ativo in ativos:
            tag = ativo.get("tag", f"ID={ativo.get('id_ativo')}")
            try:
                medicoes = buscar_ultimas_medicoes_por_ativo(conn, int(ativo["id_ativo"]))
                notas = buscar_notas_ativo(conn, int(ativo["id_ativo"]))
                resultado = avaliar_ativo(
                    ativo=ativo,
                    ultimas_medicoes=medicoes,
                    notas=notas,
                    data_referencia=data_referencia,
                    calculado_em=agora,
                )
                salvar_avaliacao_ativo(conn, asdict(resultado))
                total_processados += 1
                print(
                    f"[OK] {tag:<12} | Crit={ativo['nivel_criticidade']} "
                    f"| Cond={resultado.nota_condicao} ({resultado.descricao_condicao}) "
                    f"| Saúde={resultado.indice_saude_pct} | Horiz={resultado.horizonte_renovacao}"
                )
            except Exception as exc:
                total_erros += 1
                msg = f"{tag}: {exc}"
                mensagens_erro.append(msg)
                print(f"[ERRO] {msg}")

        conn.commit()
    finally:
        conn.close()

    fim = datetime.now()
    if total_erros == 0:
        status_final = "SUCESSO"
        resumo = f"Avaliação concluída para {total_processados} ativo(s) em {data_referencia.isoformat()}."
    elif total_processados > 0:
        status_final = "SUCESSO_COM_AVISOS"
        resumo = f"Processados {total_processados} com {total_erros} erro(s): " + "; ".join(mensagens_erro)
    else:
        status_final = "ERRO"
        resumo = "Falha total na execução: " + "; ".join(mensagens_erro)

    conn_fim = pool.get_connection()
    try:
        atualizar_log_fim(conn_fim, id_log, fim, status_final, total_processados, total_erros, resumo)
        conn_fim.commit()
    finally:
        conn_fim.close()

    print(f"\nStatus final: {status_final} | {resumo}")


if __name__ == "__main__":
    args = parse_args()
    data_ref = date.fromisoformat(args.data_ref)
    executar(data_ref)