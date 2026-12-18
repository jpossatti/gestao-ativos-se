from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any


@dataclass
class ResultadoAvaliacao:
    id_ativo: int
    data_referencia: date
    nota_condicao: int
    descricao_condicao: str
    indice_saude_pct: float | None
    horizonte_renovacao: str
    motivacao_renovacao: str
    flag_contingencia_ecr: int
    justificativa_resumo: str
    calculado_em: datetime


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _classificar_medicao(med: dict[str, Any]) -> tuple[str, float]:
    """
    Classifica uma medição em 'NORMAL', 'ALERTA' ou 'CRITICO'
    e retorna (estado, penalidade_base).
    """
    tipo = (med.get("tipo_medicao") or "").upper()
    peso = _to_float(med.get("peso_condicao")) or 1.0
    critico_op = bool(med.get("critico_para_operacao"))

    if tipo == "BOOLEANO":
        valor = (med.get("valor_booleano") or "").upper()
        defeito = (med.get("valor_defeito_booleano") or "SIM").upper()
        if valor == defeito:
            return ("CRITICO" if critico_op else "ALERTA"), (1.8 * peso if critico_op else 0.8 * peso)
        return "NORMAL", 0.0

    val = _to_float(med.get("valor_numerico"))
    if val is None:
        return "NORMAL", 0.0

    c_min = _to_float(med.get("limite_critico_min"))
    c_max = _to_float(med.get("limite_critico_max"))
    a_min = _to_float(med.get("limite_alerta_min"))
    a_max = _to_float(med.get("limite_alerta_max"))

    fora_critico = (c_min is not None and val < c_min) or (c_max is not None and val > c_max)
    if fora_critico:
        return "CRITICO", 2.2 * peso

    fora_alerta = (a_min is not None and val < a_min) or (a_max is not None and val > a_max)
    if fora_alerta:
        return "ALERTA", 1.0 * peso

    return "NORMAL", 0.0


def calcular_condicao(
    ativo: dict[str, Any],
    ultimas_medicoes: list[dict[str, Any]],
    notas: list[dict[str, Any]],
) -> tuple[int, str, float, list[str]]:
    """
    Calcula a Nota de Condição (curto prazo / O&M):
      - 0 a 5: estado operacional/técnico do ativo
      - 7: em processo de desativação/substituição
      - 8: fora de operação / reserva
      - 9: sem dados suficientes para qualificação
    """
    status_op = (ativo.get("status_operacional") or "").upper()
    motivos: list[str] = []

    if status_op in ("EM_DESATIVACAO", "DESATIVADO"):
        return 7, "Em processo de desativação/substituição", 0.0, ["Status operacional em desativação"]

    if status_op in ("RESERVA", "FORA_DE_OPERACAO"):
        return 8, "Fora de operação / reserva", 0.0, [f"Status operacional: {status_op}"]

    notas_ativas = [
        n for n in notas
        if (n.get("status_nota") or "").upper() in ("ABERTA", "EM_EXECUCAO", "AGUARDANDO_PROGRAMACAO")
    ]
    n2_abertas = [n for n in notas_ativas if (n.get("classe_nota") or "").upper() == "N2"]
    n4_abertas = [n for n in notas_ativas if (n.get("classe_nota") or "").upper() == "N4"]
    emergenciais_abertas = [n for n in notas_ativas if (n.get("prioridade") or "").upper() == "EMERGENCIAL"]

    if not ultimas_medicoes and not notas_ativas:
        return 9, "Sem dados suficientes para qualificação", 1.5, ["Sem medições cadastradas nem notas ativas"]

    penalidade = 0.0
    qtd_criticos = 0
    qtd_alertas = 0

    for med in ultimas_medicoes:
        estado, pen = _classificar_medicao(med)
        penalidade += pen
        if estado == "CRITICO":
            qtd_criticos += 1
            motivos.append(f"Crítico em {med['codigo_ponto']}")
        elif estado == "ALERTA":
            qtd_alertas += 1
            motivos.append(f"Alerta em {med['codigo_ponto']}")

    for n in n2_abertas:
        penalidade += 1.4
        motivos.append(f"Nota N2 aberta ({n['numero_nota']})")

    for n in n4_abertas:
        penalidade += 0.7
        motivos.append(f"Nota N4 aberta ({n['numero_nota']})")

    if emergenciais_abertas or qtd_criticos >= 2 or penalidade >= 4.5:
        nota = 0
        desc = "Inoperante / falha severa ou risco crítico"
    elif qtd_criticos == 1 or penalidade >= 2.5:
        nota = 1
        desc = "Crítico / risco relevante à operação"
    elif penalidade >= 1.5 or len(n2_abertas) >= 1:
        nota = 2
        desc = "Ruim / anomalia funcional relevante"
    elif penalidade >= 0.7 or qtd_alertas >= 1 or len(n4_abertas) >= 1:
        nota = 3
        desc = "Regular / degradação em acompanhamento"
    elif penalidade > 0.0:
        nota = 4
        desc = "Bom / desvio leve pontual"
    else:
        nota = 5
        desc = "Normal / dentro dos padrões"
        motivos.append("Medições normais e sem anomalias críticas")

    return nota, desc, penalidade, motivos


def calcular_saude_e_renovacao(
    ativo: dict[str, Any],
    notas: list[dict[str, Any]],
    nota_condicao: int,
    penalidade_condicao: float,
    data_referencia: date,
) -> tuple[float | None, str, str, int, list[str]]:
    """
    Calcula o Índice de Saúde (0 a 100%) e o Horizonte de Renovação (PIRA):
      - '0-2 ANOS', '2-5 ANOS', '5-10 ANOS', '> 10 ANOS' ou 'NAO_APLICAVEL'
    """
    if nota_condicao in (7, 8, 9):
        return None, "NAO_APLICAVEL", "MANUTENCAO_VIDA", 0, ["Saúde não calculada para status 7/8/9"]

    motivos: list[str] = []

    vida_util = _to_float(ativo.get("vida_util_regulatoria_anos")) or 30.0
    if vida_util <= 0:
        vida_util = 30.0

    data_base = ativo.get("data_energizacao") or ativo.get("data_fabricacao")
    if isinstance(data_base, datetime):
        data_base = data_base.date()

    if isinstance(data_base, date):
        idade_anos = max(0.0, (data_referencia - data_base).days / 365.25)
    else:
        idade_anos = vida_util * 0.5
        motivos.append("Data de energização/fabricação ausente (idade estimada em 50% da vida)")

    perc_vida_consumida = idade_anos / vida_util
    penalidade_idade = min(55.0, max(0.0, perc_vida_consumida * 45.0))
    motivos.append(f"Idade {idade_anos:.1f}a / Vida {vida_util:.1f}a ({perc_vida_consumida * 100:.0f}%)")

    n2_total = [n for n in notas if (n.get("classe_nota") or "").upper() == "N2"]
    horas_parada = sum(_to_float(n.get("duracao_parada_horas")) or 0.0 for n in notas)
    penalidade_falhas = min(25.0, len(n2_total) * 5.0 + min(10.0, horas_parada * 0.25))
    if n2_total:
        motivos.append(f"{len(n2_total)} nota(s) N2 no histórico")

    penalidade_estado = min(25.0, penalidade_condicao * 6.0)

    indice_saude = round(
        max(0.0, min(100.0, 100.0 - (penalidade_idade + penalidade_falhas + penalidade_estado))),
        2,
    )

    if indice_saude < 30.0 or perc_vida_consumida >= 0.95 or nota_condicao <= 1:
        horizonte = "0-2 ANOS"
    elif indice_saude < 50.0 or perc_vida_consumida >= 0.80 or nota_condicao == 2:
        horizonte = "2-5 ANOS"
    elif indice_saude < 75.0 or perc_vida_consumida >= 0.60:
        horizonte = "5-10 ANOS"
    else:
        horizonte = "> 10 ANOS"

    contrato = (ativo.get("tipo_contrato") or "").upper()
    if "REFOR" in contrato:
        motivacao = "REFORCO"
    elif horizonte in ("0-2 ANOS", "2-5 ANOS") and perc_vida_consumida >= 0.75:
        motivacao = "MANUTENCAO_VIDA"
    else:
        motivacao = "MELHORIA"

    crit = (ativo.get("nivel_criticidade") or "Z").upper()
    flag_ecr = 1 if (crit == "A" and (nota_condicao <= 2 or horizonte == "0-2 ANOS")) else 0

    return indice_saude, horizonte, motivacao, flag_ecr, motivos


def avaliar_ativo(
    ativo: dict[str, Any],
    ultimas_medicoes: list[dict[str, Any]],
    notas: list[dict[str, Any]],
    data_referencia: date,
    calculado_em: datetime,
) -> ResultadoAvaliacao:
    nota_cond, desc_cond, pen_cond, motivos_cond = calcular_condicao(ativo, ultimas_medicoes, notas)
    saude_pct, horizonte, motivacao, flag_ecr, motivos_saude = calcular_saude_e_renovacao(
        ativo=ativo,
        notas=notas,
        nota_condicao=nota_cond,
        penalidade_condicao=pen_cond,
        data_referencia=data_referencia,
    )

    resumo_itens = motivos_cond + motivos_saude
    justificativa = " | ".join(resumo_itens)[:255]

    return ResultadoAvaliacao(
        id_ativo=int(ativo["id_ativo"]),
        data_referencia=data_referencia,
        nota_condicao=nota_cond,
        descricao_condicao=desc_cond,
        indice_saude_pct=saude_pct,
        horizonte_renovacao=horizonte,
        motivacao_renovacao=motivacao,
        flag_contingencia_ecr=flag_ecr,
        justificativa_resumo=justificativa,
        calculado_em=calculado_em,
    )