<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/AssetRepository.php';
require_once __DIR__ . '/../src/helpers.php';

$repo = new AssetRepository();
$resumo = $repo->getResumoOperacional();
$flash = consumeFlash();
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>Gestão de Ativos de Subestação — Operação</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #f5f7fa; color: #1f2937; }
        nav a { margin-right: 16px; text-decoration: none; font-weight: bold; color: #0f4c81; }
        .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 20px 0; }
        .card { background: #fff; padding: 18px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }
        .num { font-size: 28px; font-weight: bold; margin-top: 8px; color: #0f4c81; }
        .alert { padding: 12px; border-radius: 6px; background: #e0f2fe; margin-bottom: 16px; }
    </style>
</head>
<body>
    <h1>Gestão de Ativos — Coleta e Operação</h1>
    <nav>
        <a href="index.php">Início</a>
        <a href="ativos.php">Ativos e Criticidade</a>
        <a href="medicoes.php">Registrar Medições</a>
        <a href="notas.php">Notas de Manutenção</a>
    </nav>

    <?php if ($flash): ?>
        <div class="alert"><?= e($flash['message']) ?></div>
    <?php endif; ?>

    <div class="cards">
        <div class="card"><div>Total de Ativos</div><div class="num"><?= $resumo['total_ativos'] ?></div></div>
        <div class="card"><div>Criticidade A</div><div class="num"><?= $resumo['crit_a'] ?></div></div>
        <div class="card"><div>Notas em Aberto</div><div class="num"><?= $resumo['notas_abertas'] ?></div></div>
        <div class="card"><div>Medições Hoje</div><div class="num"><?= $resumo['medicoes_hoje'] ?></div></div>
    </div>

    <p>Utilize os módulos acima para manter o cadastro de ativos, registrar inspeções/ensaios e controlar notas <strong>N1–N6</strong> antes da execução do motor de avaliação em Python.</p>
</body>
</html>