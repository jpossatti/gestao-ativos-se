<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/AssetRepository.php';
require_once __DIR__ . '/../src/helpers.php';

$repo = new AssetRepository();

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $acao = $_POST['acao'] ?? 'criar';
    try {
        if ($acao === 'encerrar') {
            $repo->encerrarNota(
                (int) $_POST['id_nota'],
                (string) ($_POST['diagnostico_causa'] ?? 'Encerrado após execução'),
                (float) ($_POST['duracao_parada_horas'] ?? 0)
            );
            redirectWithFlash('notas.php', 'success', 'Nota encerrada com sucesso.');
        } else {
            $repo->criarNota($_POST);
            redirectWithFlash('notas.php', 'success', 'Nota de manutenção aberta com sucesso.');
        }
    } catch (Throwable $e) {
        redirectWithFlash('notas.php', 'error', 'Erro na operação de nota: ' . $e->getMessage());
    }
}

$ativos = $repo->listarAtivos();
$notas = $repo->listarNotas();
$flash = consumeFlash();
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>Notas de Manutenção</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #f5f7fa; color: #1f2937; }
        nav { margin-bottom: 18px; }
        nav a { margin-right: 16px; text-decoration: none; font-weight: bold; color: #0f4c81; }
        form, table { background: #fff; padding: 18px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); margin-bottom: 24px; }
        .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
        label { display: block; font-size: 13px; font-weight: bold; margin-bottom: 4px; }
        input, select, textarea { width: 100%; padding: 8px; box-sizing: border-box; }
        button { margin-top: 14px; padding: 8px 14px; background: #0f4c81; color: #fff; border: 0; border-radius: 4px; cursor: pointer; }
        .btn-fechar { margin-top: 0; background: #15803d; font-size: 12px; }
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

    <h2>Notas de Manutenção (N1 a N6)</h2>
    <?php if ($flash): ?><div class="flash"><?= e($flash['message']) ?></div><?php endif; ?>

    <form method="post">
        <input type="hidden" name="acao" value="criar">
        <div class="grid">
            <div>
                <label>Número da Nota *</label>
                <input type="text" name="numero_nota" required placeholder="Ex: NOTA-2026-0002">
            </div>
            <div>
                <label>Ativo *</label>
                <select name="id_ativo" required>
                    <?php foreach ($ativos as $a): ?>
                        <option value="<?= (int) $a['id_ativo'] ?>"><?= e($a['tag'] . ' - ' . $a['nome_equipamento']) ?></option>
                    <?php endforeach; ?>
                </select>
            </div>
            <div>
                <label>Classe da Nota *</label>
                <select name="classe_nota" required>
                    <option value="N1">N1 - Preventiva / Periódica</option>
                    <option value="N2">N2 - Corretiva</option>
                    <option value="N4">N4 - Manutenção por Condição</option>
                    <option value="N5">N5 - Estudo / Garantia</option>
                    <option value="N6">N6 - Substituição / Renovação</option>
                </select>
            </div>
            <div>
                <label>Prioridade *</label>
                <select name="prioridade" required>
                    <option value="BAIXA">BAIXA</option>
                    <option value="MEDIA">MEDIA</option>
                    <option value="ALTA">ALTA</option>
                    <option value="EMERGENCIAL">EMERGENCIAL</option>
                </select>
            </div>
            <div>
                <label>Data/Hora de Abertura *</label>
                <input type="datetime-local" name="data_abertura" value="<?= date('Y-m-d\TH:i') ?>" required>
            </div>
            <div>
                <label>Indisponibilidade / Parada</label>
                <select name="houve_parada">
                    <option value="0">Não houve parada</option>
                    <option value="1">Houve parada</option>
                </select>
            </div>
            <div>
                <label>Duração da Parada (horas)</label>
                <input type="number" step="0.01" name="duracao_parada_horas" value="0.00">
            </div>
            <div style="grid-column: span 2;">
                <label>Descrição do Problema / Serviço *</label>
                <input type="text" name="descricao_problema" required placeholder="Descreva a ocorrência ou serviço programado">
            </div>
        </div>
        <button type="submit">Abrir Nota</button>
    </form>

    <table>
        <thead>
            <tr>
                <th>Nota</th>
                <th>TAG</th>
                <th>Classe</th>
                <th>Status</th>
                <th>Parada (h)</th>
                <th>Descrição</th>
                <th>Ação</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($notas as $n): ?>
                <tr>
                    <td><strong><?= e($n['numero_nota']) ?></strong></td>
                    <td><strong><?= e($n['tag']) ?></strong></td>
                    <td><?= e($n['classe_nota']) ?></td>
                    <td><?= e($n['status_nota']) ?></td>
                    <td><?= e((string) $n['duracao_parada_horas']) ?></td>
                    <td><?= e($n['descricao_problema']) ?></td>
                    <td>
                        <?php if ($n['status_nota'] !== 'ENCERRADA' && $n['status_nota'] !== 'CANCELADA'): ?>
                            <form method="post" style="display:inline; box-shadow:none; padding:0; margin:0;">
                                <input type="hidden" name="acao" value="encerrar">
                                <input type="hidden" name="id_nota" value="<?= (int) $n['id_nota'] ?>">
                                <input type="hidden" name="diagnostico_causa" value="Serviço executado e validado em campo">
                                <input type="hidden" name="duracao_parada_horas" value="<?= e((string) $n['duracao_parada_horas']) ?>">
                                <button type="submit" class="btn-fechar">Encerrar</button>
                            </form>
                        <?php else: ?>
                            -
                        <?php endif; ?>
                    </td>
                </tr>
            <?php endforeach; ?>
        </tbody>
    </table>
</body>
</html>