window.AppViews = window.AppViews || {};

window.AppViews.historico = () => `
  <section class="page active" id="page-historico" aria-labelledby="historyTitle">
    <div class="page-intro">
      <p class="eyebrow">AUDITORIA</p>
      <h1 id="historyTitle">Histórico de acessos</h1>
      <p class="muted">Tentativas autorizadas e bloqueadas persistidas pelo backend.</p>
    </div>
    <div class="content-card history-card">
      <div class="history-toolbar">
        <div><h2>Registros</h2><p id="historyDescription">Nenhum registro encontrado.</p></div>
        <label class="search-field">
          <span aria-hidden="true">⌕</span>
          <input id="historySearch" type="search" placeholder="Buscar por nome ou matrícula" aria-label="Buscar por nome ou matrícula">
        </label>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Data e horário</th>
              <th>Aluno / matrícula</th>
              <th>Status</th>
              <th>Motivo</th>
              <th>Similaridade</th>
              <th>Presença</th>
            </tr>
          </thead>
          <tbody id="historyTable"></tbody>
        </table>
        <div class="empty-state" id="historyEmpty">
          <span aria-hidden="true">▤</span>
          <strong>Nenhum registro encontrado</strong>
          <p>As verificações autorizadas e bloqueadas aparecerão aqui.</p>
        </div>
      </div>
      <div class="table-footnote"><span aria-hidden="true">ⓘ</span>Os registros vêm de <code>GET /access-attempts</code> e incluem tentativas bloqueadas.</div>
    </div>
  </section>
`;
