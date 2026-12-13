<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/AssetRepository.php';
require_once __DIR__ . '/../src/helpers.php';

$repo = new AssetRepository();

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    try {
        $repo->criarAtivo($_POST);
        redirectWithFlash('ativos.php', 'success', 'Ativo e criticidade cadastrados com sucesso.');
    } catch (Throwable $e) {
        redirectWithFlash('ativos.php', 'error', 'Erro ao cadastrar ativo: ' . $e->getMessage());
    }
}

$bays = $repo->listarBays();
$ativos = $repo->listarAtivos();
$flash = consumeFlash();
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>Ativos e Criticidade</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #f5f7fa; color: #1f2937; }
        nav { margin-bottom: 18px; }
        nav a { margin-right: 16px; text-decoration: none; font-weight: bold; color: #0f4c81; }
        form, table { background: #fff; padding: 18px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); margin-bottom: 24px; }
        .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
        label { display: block; font-size: 13px; font-weight: bold; margin-bottom: 4px; }
        input, select, textarea { width: 100%; padding: 8px; box-sizing: border-box; }
        button { margin-top: 14px; padding: 10px 18px; background: #0f4c81; color: #fff; border: 0; border-radius: 4px; cursor: pointer; }
        table { width: 100%; border-collapse: collapse; }
        th, td { border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; font-size: 13px; }
        .flash { padding: 12px; background: #e0f2fe; border-radius: 6px; margin-bottom: 16px; }
    </style>
</head>
<body>
    <nav>
        <a href="index.php">Início</a>
        <a href="ativos.php">Ativos e Criticidade</a>
        <a href="medicoes.php">Registrar Medições</a>
        <a href="notas.php">Notas de Manutenção</a>
    </nav>

    <h2>Cadastro de Ativo e Criticidade</h2>
    <?php if ($flash): ?><div class="flash"><?= e($flash['message']) ?></div><?php endif; ?>

    <form method="post">
        <div class="grid">
            <div>
                <label>Bay / Subestação *</label>
                <select name="id_bay" required>
                    <?php foreach ($bays as $bay): ?>
                        <option value="<?= (int) $bay['id_bay'] ?>">
                            <?= e($bay['codigo_ons'] . ' - ' . $bay['codigo_bay'] . ' (' . $bay['tensao_nominal_kv'] . ' kV)') ?>
                        </option>
                    <?php endforeach; ?>
                </select>
            </div>
            <div>
                <label>TAG do Equipamento *</label>
                <input type="text" name="tag" required placeholder="Ex: TR-02">
            </div>
            <div>
                <label>Nome do Equipamento *</label>
                <input type="text" name="nome_equipamento" required placeholder="Ex: Transformador TR-02 25 MVA">
            </div>
            <div>
                <label>Família *</label>
                <select name="familia_equipamento" required>
                    <option value="TRANSFORMADOR_POTENCIA">TRANSFORMADOR_POTENCIA</option>
                    <option value="DISJUNTOR">DISJUNTOR</option>
                    <option value="SECCIONADORA">SECCIONADORA</option>
                    <option value="TC">TC</option>
                    <option value="TP">TP</option>
                    <option value="RELE_PROTECAO">RELE_PROTECAO</option>
                    <option value="RETIFICADOR">RETIFICADOR</option>
                    <option value="BANCO_BATERIAS">BANCO_BATERIAS</option>
                    <option value="OUTROS">OUTROS</option>
                </select>
            </div>
            <div>
                <label>Criticidade *</label>
                <select name="nivel_criticidade" required>
                    <option value="A">A - Alta</option>
                    <option value="B">B - Média</option>
                    <option value="C">C - Baixa</option>
                    <option value="N">N - Não aplicável</option>
                    <option value="Z">Z - Sem informação</option>
                </select>
            </div>
            <div>
                <label>Status Operacional *</label>
                <select name="status_operacional" required>
                    <option value="EM_OPERACAO">EM_OPERACAO</option>
                    <option value="RESERVA">RESERVA</option>
                    <option value="FORA_DE_OPERACAO">FORA_DE_OPERACAO</option>
                    <option value="EM_DESATIVACAO">EM_DESATIVACAO</option>
                    <option value="DESATIVADO">DESATIVADO</option>
                </select>
            </div>
            <div>
                <label>Tensão Nominal (kV)</label>
                <input type="number" step="0.01" name="tensao_nominal_kv" placeholder="138.00">
            </div>
            <div>
                <label>Data de Energização</label>
                <input type="date" name="data_energizacao">
            </div>
            <div>
                <label>Vida Útil Regulatória (anos)</label>
                <input type="number" step="0.5" name="vida_util_regulatoria_anos" value="30.0">
            </div>
            <div>
                <label>Fabricante</label>
                <input type="text" name="fabricante">
            </div>
            <div>
                <label>Critério de Criticidade</label>
                <input type="text" name="criterio_impacto" placeholder="Ex: Interligação principal sem redundância">
            </div>
            <div>
                <label>Tipo de Contrato</label>
                <input type="text" name="tipo_contrato" placeholder="Ex: Contrato 059 / Licitado">
            </div>
        </div>
        <button type="submit">Salvar Ativo</button>
    </form>

    <table>
        <thead>
            <tr>
                <th>TAG</th>
                <th>Equipamento</th>
                <th>Família</th>
                <th>Bay</th>
                <th>Crit.</th>
                <th>Energização</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($ativos as $ativo): ?>
                <tr>
                    <td><strong><?= e($ativo['tag']) ?></strong></td>
                    <td><?= e($ativo['nome_equipamento']) ?></td>
                    <td><?= e($ativo['familia_equipamento']) ?></td>
                    <td><?= e($ativo['codigo_ons'] . ' / ' . $ativo['codigo_bay']) ?></td>
                    <td><strong><?= e($ativo['nivel_criticidade']) ?></strong></td>
                    <td><?= e($ativo['data_energizacao'] ?? '-') ?></td>
                    <td><?= e($ativo['status_operacional']) ?></td>
                </tr>
            <?php endforeach; ?>
        </tbody>
    </table>
</body>
</html>