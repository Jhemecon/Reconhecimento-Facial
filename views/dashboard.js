window.AppViews = window.AppViews || {};

window.AppViews.inicio = () => `
  <section class="page active" id="page-inicio" aria-labelledby="welcomeTitle">
    <div class="welcome-row">
      <div>
        <p class="eyebrow">PROJETO ACADÊMICO · ÁLGEBRA LINEAR II</p>
        <h1 id="welcomeTitle">Olá, seja bem-vindo<span class="accent">.</span></h1>
        <p class="muted welcome-copy">Uma demonstração didática de como conceitos de álgebra linear apoiam um fluxo de verificação de presença.</p>
      </div>
      <a class="button button-primary" href="#reconhecimento" data-page="reconhecimento"><span aria-hidden="true">◎</span> Iniciar demonstração</a>
    </div>

    <div class="notice-banner">
      <span class="notice-icon" aria-hidden="true">✦</span>
      <div><strong>Sistema de Reconhecimento Facial — Álgebra Linear</strong><p>Pipeline real com detecção, alinhamento, normalização, projeção e classificação.</p></div>
    </div>

    <div class="section-heading"><div><h2>Visão geral</h2><p>Métricas carregadas do backend.</p></div><span class="demo-tag">DADOS REAIS</span></div>
    <div class="stats-grid">
      <article class="stat-card"><div class="stat-top"><span>Alunos cadastrados</span><span class="stat-icon violet" aria-hidden="true">♙</span></div><strong id="studentCount">0</strong><small>total no banco</small></article>
      <article class="stat-card"><div class="stat-top"><span>Acessos autorizados</span><span class="stat-icon green" aria-hidden="true">✓</span></div><strong id="authorizedCount">0</strong><small>hoje</small></article>
      <article class="stat-card"><div class="stat-top"><span>Acessos bloqueados</span><span class="stat-icon red" aria-hidden="true">✗</span></div><strong id="blockedCount">0</strong><small>hoje</small></article>
      <article class="stat-card"><div class="stat-top"><span>Similaridade média</span><span class="stat-icon orange" aria-hidden="true">★</span></div><strong id="avgSimilarity">0%</strong><small>acessos autorizados hoje</small></article>
    </div>

    <div class="section-heading section-heading-spaced"><div><h2>Acesso rápido</h2><p>Escolha uma etapa para explorar o fluxo.</p></div></div>
    <div class="quick-grid">
      <a class="quick-card" href="#cadastro" data-page="cadastro"><span class="quick-icon violet" aria-hidden="true">＋</span><span><strong>Cadastrar aluno</strong><small>Dados e rosto de referência</small></span><span class="arrow" aria-hidden="true">↗</span></a>
      <a class="quick-card" href="#reconhecimento" data-page="reconhecimento"><span class="quick-icon blue" aria-hidden="true">◎</span><span><strong>Testar reconhecimento</strong><small>Webcam ou fotografia</small></span><span class="arrow" aria-hidden="true">↗</span></a>
      <a class="quick-card" href="#historico" data-page="historico"><span class="quick-icon amber" aria-hidden="true">▤</span><span><strong>Consultar histórico</strong><small>Acessos autorizados e bloqueados</small></span><span class="arrow" aria-hidden="true">↗</span></a>
      <a class="quick-card" href="#configuracoes" data-page="configuracoes"><span class="quick-icon orange" aria-hidden="true">⚙</span><span>Configurações</span><span class="arrow" aria-hidden="true">↗</span></a>
    </div>

    <div class="math-card">
      <div class="math-symbol" aria-hidden="true">⟨u, v⟩</div>
      <div><span class="eyebrow">CONEXÃO COM A DISCIPLINA</span><h2>Da imagem à representação vetorial</h2><p>Redimensionamento, alinhamento e normalização são transformações lineares; a diagonalização da matriz de covariância produz os eigenfaces e a classificação usa produto interno e projeção ortogonal.</p></div>
      <span class="math-decoration" aria-hidden="true">v ∈ ℝⁿ</span>
    </div>
  </section>
`;
