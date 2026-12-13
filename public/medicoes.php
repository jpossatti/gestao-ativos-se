<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/AssetRepository.php';
require_once __DIR__ . '/../src/helpers.php';

$repo = new AssetRepository();

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    try {
        $repo->registrarMedicao($_POST);
        redirectWithFlash('medicoes.php', 'success', 'Medição registrada com sucesso.');
    } catch (Throwable $e) {
        redirectWithFlash('medicoes.php', 'error', 'Erro ao registrar medição: ' . $e->getMessage());
    }
}

$ativos = $repo->listarAtivos();
$ativoSelecionadoId = isset($_GET['id_ativo']) ? (int) $_GET['id_ativo'] : (int) ($ativos[0]['id_ativo'] ?? 0);
$ativoSelecionado = null;

foreach ($ativos as $a) {
    if ((int) $a['id_ativo'] === $ativoSelecionadoId) {
        $ativoSelecionado = $a;
        break;
    }
}
if (!$ativoSelecionado && !empty($ativos)) {
    $ativoSelecionado = $ativos[0];
    $ativoSelecionadoId = (int) $ativoSelecionado['id_ativo'];
}

$pontos = $ativoSelecionado ? $repo->listarPontosPorFamilia($ativoSelecionado['familia_equipamento']) : [];
$ultimas = $repo->listarUltimasMedicoes(15);
$flash = consumeFlash();
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>Registrar Medições</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #f5f7fa; color: #1f2937; }
        nav { margin-bottom: 18px; }
        nav a { margin-right: 16px; text-decoration: none; font-weight: bold; color: #0f4c81; }
        form, table { background: #fff; padding: 18px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); margin-bottom: 24px; }
        .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
        label { display: block; font-size: 13px; font-weight: bold; margin-bottom: 4px; }
        input, select { width: 100%; padding: 8px; box-sizing: border-box; }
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

    <h2>Registro de Inspeção e Medição</h2>
    <?php if ($flash): ?><div class="flash"><?= e($flash['message']) ?></div><?php endif; ?>

    <form method="get" style="margin-bottom: 12px;">
        <label>Selecione o Ativo (filtra os pontos da família automaticamente)</label>
        <select name="id_ativo" onchange="this.form.submit()">
            <?php foreach ($ativos as $a): ?>
                <option value="<?= (int) $a['id_ativo'] ?>" <?= (int) $a['id_ativo'] === $ativoSelecionadoId ? 'selected' : '' ?>>
                    <?= e($a['tag'] . ' - ' . $a['nome_equipamento'] . ' [' . $a['familia_equipamento'] . ']') ?>
                </option>
            <?php endforeach; ?>
        </select>
    </form>

    <form method="post">
        <input type="hidden" name="id_ativo" value="<?= $ativoSelecionadoId ?>">
        <div class="grid">
            <div>
                <label>Ponto de Medição *</label>
                <select name="id_ponto" id="id_ponto" required onchange="ajustarCampoValor()">
                    <?php foreach ($pontos as $p): ?>
                        <option value="<?= (int) $p['id_ponto'] ?>" data-tipo="<?= e($p['tipo_medicao']) ?>">
                            <?= e($p['codigo_ponto'] . ' - ' . $p['descricao_ponto'] . ($p['unidade_medida'] ? ' (' . $p['unidade_medida'] . ')' : '')) ?>
                        </option>
                    <?php endforeach; ?>
                </select>
            </div>
            <div>
                <label>Data e Hora da Leitura *</label>
                <input type="datetime-local" name="data_leitura" value="<?= date('Y-m-d\TH:i') ?>" required>
            </div>
            <div>
                <label>Origem da Coleta</label>
                <select name="origem_coleta">
                    <option value="INSPECAO_CAMPO">INSPECAO_CAMPO</option>
                    <option value="ENSAIO_LABORATORIO">ENSAIO_LABORATORIO</option>
                    <option value="TELEMETRIA">TELEMETRIA</option>
                </select>
            </div>
            <div id="campo_booleano">
                <label>Resultado (SIM / NAO)</label>
                <select name="valor_booleano">
                    <option value="NAO">NAO</option>
                    <option value="SIM">SIM</option>
                </select>
            </div>
            <div id="campo_numerico">
                <label>Valor Numérico</label>
                <input type="number" step="0.0001" name="valor_numerico" placeholder="Ex: 185.00">
            </div>
            <div>
                <label>Responsável</label>
                <input type="text" name="responsavel" placeholder="Nome / Equipe">
            </div>
        </div>
        <button type="submit">Registrar Medição</button>
    </form>

    <h3>Últimas Medições Registradas</h3>
    <table>
        <thead>
            <tr>
                <th>Data/Hora</th>
                <th>TAG</th>
                <th>Ponto</th>
                <th>Valor</th>
                <th>Origem</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($ultimas as $m): ?>
                <tr>
                    <td><?= e($m['data_leitura']) ?></td>
                    <td><strong><?= e($m['tag']) ?></strong></td>
                    <td><?= e($m['codigo_ponto'] . ' - ' . $m['descricao_ponto']) ?></td>
                    <td>
                        <?php if ($m['tipo_medicao'] === 'BOOLEANO'): ?>
                            <?= e($m['valor_booleano']) ?>
                        <?php else: ?>
                            <?= e((string) $m['valor_numerico'] . ($m['unidade_medida'] ? ' ' . $m['unidade_medida'] : '')) ?>
                        <?php endif; ?>
                    </td>
                    <td><?= e($m['origem_coleta'] ?? '-') ?></td>
                </tr>
            <?php endforeach; ?>
        </tbody>
    </table>

    <script>
        function ajustarCampoValor() {
            const sel = document.getElementById('id_ponto');
            const opt = sel.options[sel.selectedIndex];
            const tipo = opt ? opt.getAttribute('data-tipo') : 'BOOLEANO';
            document.getElementById('campo_booleano').style.display = (tipo === 'BOOLEANO') ? 'block' : 'none';
            document.getElementById('campo_numerico').style.display = (tipo === 'NUMERICO') ? 'block' : 'none';
        }
        ajustarCampoValor();
    </script>
</body>
</html>