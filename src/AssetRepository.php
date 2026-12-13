<?php
declare(strict_types=1);

require_once __DIR__ . '/../config/database.php';

class AssetRepository
{
    private PDO $db;

    public function __construct()
    {
        $this->db = getDbConnection();
    }

    public function getResumoOperacional(): array
    {
        $totalAtivos = (int) $this->db->query("SELECT COUNT(*) FROM ativos")->fetchColumn();
        $critA = (int) $this->db->query("SELECT COUNT(*) FROM criticidade_ativo WHERE nivel_criticidade = 'A'")->fetchColumn();
        $notasAbertas = (int) $this->db->query("SELECT COUNT(*) FROM notas_manutencao WHERE status_nota IN ('ABERTA', 'EM_EXECUCAO', 'AGUARDANDO_PROGRAMACAO')")->fetchColumn();
        $medicoesHoje = (int) $this->db->query("SELECT COUNT(*) FROM registros_medicao WHERE DATE(data_leitura) = CURDATE()")->fetchColumn();

        return [
            'total_ativos'  => $totalAtivos,
            'crit_a'        => $critA,
            'notas_abertas' => $notasAbertas,
            'medicoes_hoje' => $medicoesHoje,
        ];
    }

    public function listarBays(): array
    {
        $sql = "SELECT b.id_bay, b.codigo_bay, b.descricao, b.tensao_nominal_kv,
                       s.codigo_ons, s.nome AS nome_subestacao
                FROM bays b
                INNER JOIN subestacoes s ON s.id_subestacao = b.id_subestacao
                WHERE b.ativo_cadastro = 1
                ORDER BY s.nome, b.codigo_bay";
        return $this->db->query($sql)->fetchAll();
    }

    public function listarAtivos(): array
    {
        $sql = "SELECT a.id_ativo, a.tag, a.nome_equipamento, a.familia_equipamento,
                       a.tensao_nominal_kv, a.fabricante, a.data_energizacao,
                       a.vida_util_regulatoria_anos, a.status_operacional,
                       b.codigo_bay, s.codigo_ons,
                       COALESCE(c.nivel_criticidade, 'Z') AS nivel_criticidade
                FROM ativos a
                INNER JOIN bays b ON b.id_bay = a.id_bay
                INNER JOIN subestacoes s ON s.id_subestacao = b.id_subestacao
                LEFT JOIN criticidade_ativo c ON c.id_ativo = a.id_ativo
                ORDER BY a.tag";
        return $this->db->query($sql)->fetchAll();
    }

    public function criarAtivo(array $dados): int
    {
        $this->db->beginTransaction();
        try {
            $stmt = $this->db->prepare("
                INSERT INTO ativos (
                    id_bay, tag, nome_equipamento, familia_equipamento, tensao_nominal_kv,
                    fabricante, modelo, numero_serie, data_fabricacao, data_energizacao,
                    vida_util_regulatoria_anos, tipo_contrato, status_operacional, observacoes
                ) VALUES (
                    :id_bay, :tag, :nome_equipamento, :familia_equipamento, :tensao_nominal_kv,
                    :fabricante, :modelo, :numero_serie, :data_fabricacao, :data_energizacao,
                    :vida_util_regulatoria_anos, :tipo_contrato, :status_operacional, :observacoes
                )
            ");

            $stmt->execute([
                ':id_bay'                     => (int) $dados['id_bay'],
                ':tag'                        => strtoupper(trim($dados['tag'])),
                ':nome_equipamento'           => trim($dados['nome_equipamento']),
                ':familia_equipamento'        => $dados['familia_equipamento'],
                ':tensao_nominal_kv'          => $dados['tensao_nominal_kv'] !== '' ? (float) $dados['tensao_nominal_kv'] : null,
                ':fabricante'                 => $dados['fabricante'] !== '' ? trim($dados['fabricante']) : null,
                ':modelo'                     => $dados['modelo'] !== '' ? trim($dados['modelo']) : null,
                ':numero_serie'               => $dados['numero_serie'] !== '' ? trim($dados['numero_serie']) : null,
                ':data_fabricacao'            => $dados['data_fabricacao'] !== '' ? $dados['data_fabricacao'] : null,
                ':data_energizacao'           => $dados['data_energizacao'] !== '' ? $dados['data_energizacao'] : null,
                ':vida_util_regulatoria_anos' => $dados['vida_util_regulatoria_anos'] !== '' ? (float) $dados['vida_util_regulatoria_anos'] : 30.00,
                ':tipo_contrato'              => $dados['tipo_contrato'] !== '' ? trim($dados['tipo_contrato']) : null,
                ':status_operacional'         => $dados['status_operacional'],
                ':observacoes'                => $dados['observacoes'] !== '' ? trim($dados['observacoes']) : null,
            ]);

            $idAtivo = (int) $this->db->lastInsertId();

            $stmtCrit = $this->db->prepare("
                INSERT INTO criticidade_ativo (id_ativo, nivel_criticidade, criterio_impacto, data_definicao)
                VALUES (:id_ativo, :nivel, :criterio, CURDATE())
            ");
            $stmtCrit->execute([
                ':id_ativo' => $idAtivo,
                ':nivel'    => $dados['nivel_criticidade'],
                ':criterio' => $dados['criterio_impacto'] !== '' ? trim($dados['criterio_impacto']) : 'Definição cadastral inicial',
            ]);

            $this->db->commit();
            return $idAtivo;
        } catch (Throwable $e) {
            $this->db->rollBack();
            throw $e;
        }
    }

    public function listarPontosPorFamilia(string $familia): array
    {
        $stmt = $this->db->prepare("
            SELECT id_ponto, codigo_ponto, descricao_ponto, tipo_medicao,
                   unidade_medida, critico_para_operacao,
                   limite_normal_min, limite_normal_max,
                   limite_alerta_min, limite_alerta_max,
                   limite_critico_min, limite_critico_max
            FROM pontos_medicao_catalogo
            WHERE familia_equipamento = :familia AND ativo_cadastro = 1
            ORDER BY codigo_ponto
        ");
        $stmt->execute([':familia' => $familia]);
        return $stmt->fetchAll();
    }

    public function registrarMedicao(array $dados): void
    {
        $stmtPonto = $this->db->prepare("SELECT tipo_medicao FROM pontos_medicao_catalogo WHERE id_ponto = :id_ponto");
        $stmtPonto->execute([':id_ponto' => (int) $dados['id_ponto']]);
        $tipo = $stmtPonto->fetchColumn();

        if (!$tipo) {
            throw new InvalidArgumentException('Ponto de medição inválido.');
        }

        $valorBooleano = null;
        $valorNumerico = null;

        if ($tipo === 'BOOLEANO') {
            $val = strtoupper(trim((string) ($dados['valor_booleano'] ?? '')));
            if (!in_array($val, ['SIM', 'NAO'], true)) {
                throw new InvalidArgumentException('Para medição booleana, informe SIM ou NAO.');
            }
            $valorBooleano = $val;
        } else {
            if ($dados['valor_numerico'] === '' || !is_numeric($dados['valor_numerico'])) {
                throw new InvalidArgumentException('Para medição numérica, informe um valor válido.');
            }
            $valorNumerico = (float) $dados['valor_numerico'];
        }

        $stmt = $this->db->prepare("
            INSERT INTO registros_medicao (
                id_ativo, id_ponto, data_leitura, valor_booleano, valor_numerico,
                origem_coleta, responsavel, observacao
            ) VALUES (
                :id_ativo, :id_ponto, :data_leitura, :valor_booleano, :valor_numerico,
                :origem_coleta, :responsavel, :observacao
            )
        ");

        $stmt->execute([
            ':id_ativo'       => (int) $dados['id_ativo'],
            ':id_ponto'       => (int) $dados['id_ponto'],
            ':data_leitura'   => str_replace('T', ' ', $dados['data_leitura']) . ':00',
            ':valor_booleano' => $valorBooleano,
            ':valor_numerico' => $valorNumerico,
            ':origem_coleta'  => $dados['origem_coleta'] !== '' ? trim($dados['origem_coleta']) : 'INSPECAO_CAMPO',
            ':responsavel'    => $dados['responsavel'] !== '' ? trim($dados['responsavel']) : null,
            ':observacao'     => $dados['observacao'] !== '' ? trim($dados['observacao']) : null,
        ]);
    }

    public function listarUltimasMedicoes(int $limite = 20): array
    {
        $sql = "SELECT r.id_medicao, r.data_leitura, r.valor_booleano, r.valor_numerico,
                       r.origem_coleta, r.responsavel,
                       a.tag, p.codigo_ponto, p.descricao_ponto, p.tipo_medicao, p.unidade_medida
                FROM registros_medicao r
                INNER JOIN ativos a ON a.id_ativo = r.id_ativo
                INNER JOIN pontos_medicao_catalogo p ON p.id_ponto = r.id_ponto
                ORDER BY r.data_leitura DESC, r.id_medicao DESC
                LIMIT :limite";
        $stmt = $this->db->prepare($sql);
        $stmt->bindValue(':limite', $limite, PDO::PARAM_INT);
        $stmt->execute();
        return $stmt->fetchAll();
    }

    public function listarNotas(): array
    {
        $sql = "SELECT n.id_nota, n.numero_nota, n.classe_nota, n.status_nota, n.prioridade,
                       n.descricao_problema, n.houve_parada, n.duracao_parada_horas,
                       n.data_abertura, n.data_encerramento,
                       a.tag, a.nome_equipamento
                FROM notas_manutencao n
                INNER JOIN ativos a ON a.id_ativo = n.id_ativo
                ORDER BY FIELD(n.status_nota, 'ABERTA', 'EM_EXECUCAO', 'AGUARDANDO_PROGRAMACAO', 'ENCERRADA', 'CANCELADA'),
                         n.data_abertura DESC";
        return $this->db->query($sql)->fetchAll();
    }

    public function criarNota(array $dados): void
    {
        $houveParada = !empty($dados['houve_parada']) ? 1 : 0;
        $duracaoParada = $houveParada ? max(0.0, (float) ($dados['duracao_parada_horas'] ?? 0)) : 0.0;

        $stmt = $this->db->prepare("
            INSERT INTO notas_manutencao (
                numero_nota, id_ativo, classe_nota, status_nota, prioridade,
                descricao_problema, houve_parada, duracao_parada_horas,
                data_abertura, data_desejada_conclusao
            ) VALUES (
                :numero_nota, :id_ativo, :classe_nota, 'ABERTA', :prioridade,
                :descricao_problema, :houve_parada, :duracao_parada_horas,
                :data_abertura, :data_desejada_conclusao
            )
        ");

        $stmt->execute([
            ':numero_nota'              => strtoupper(trim($dados['numero_nota'])),
            ':id_ativo'                 => (int) $dados['id_ativo'],
            ':classe_nota'              => $dados['classe_nota'],
            ':prioridade'               => $dados['prioridade'],
            ':descricao_problema'       => trim($dados['descricao_problema']),
            ':houve_parada'             => $houveParada,
            ':duracao_parada_horas'     => $duracaoParada,
            ':data_abertura'            => str_replace('T', ' ', $dados['data_abertura']) . ':00',
            ':data_desejada_conclusao'  => $dados['data_desejada_conclusao'] !== '' ? $dados['data_desejada_conclusao'] : null,
        ]);
    }

    public function encerrarNota(int $idNota, string $diagnosticoCausa, float $duracaoParadaHoras): void
    {
        $stmt = $this->db->prepare("
            UPDATE notas_manutencao
            SET status_nota = 'ENCERRADA',
                diagnostico_causa = :diagnostico,
                duracao_parada_horas = GREATEST(duracao_parada_horas, :duracao),
                data_encerramento = NOW()
            WHERE id_nota = :id_nota
        ");
        $stmt->execute([
            ':diagnostico' => trim($diagnosticoCausa),
            ':duracao'     => max(0.0, $duracaoParadaHoras),
            ':id_nota'     => $idNota,
        ]);
    }
}