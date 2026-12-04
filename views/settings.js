window.AppViews = window.AppViews || {};

window.AppViews.configuracoes = () => `
  <section class="page active" id="page-configuracoes" aria-labelledby="settingsTitle">
    <div class="page-intro"><p class="eyebrow">CONFIGURAÇÕES</p><h1 id="settingsTitle">Configurações do sistema</h1></div>
    <div class="content-card settings-card">
      <div class="card-heading"><div><h2>Reconhecimento facial</h2><p>Preferências persistidas em <code>GET/PUT /settings</code>.</p></div><span class="demo-tag">PERSISTENTE</span></div>
      <div class="setting-row">
        <span>Limiar de similaridade</span>
        <input type="range" id="thresholdSlider" min="0" max="1" step="0.01" value="0.6">
        <span id="thresholdValue">0.60</span>
      </div>
      <div class="setting-row">
        <span>Modo de reconhecimento</span>
        <select id="recognitionMode">
          <option value="sface">SFace (deep learning)</option>
          <option value="eigenfaces">Eigenfaces (PCA)</option>
        </select>
      </div>
      <div class="setting-row">
        <span>Componentes Eigenfaces</span>
        <input type="number" id="componentsInput" min="1" max="512" step="1" value="20">
      </div>
      <div class="setting-row">
        <span>Exibir detalhes matemáticos</span>
        <label class="checkbox-checkbox">
          <input type="checkbox" id="showMathDetails" checked>
          <span>Eigenvalues, coeficientes e erro de reconstrução</span>
        </label>
      </div>
      <div class="form-actions"><button class="button button-primary" id="saveSettings" type="button">Salvar configurações</button></div>
      <p id="settingsStatus" class="muted" role="status" aria-live="polite"></p>
    </div>
    <div class="content-card settings-card">
      <div class="card-heading"><div><h2>Informações</h2></div>
      <p>O limiar padrão é 0.60 sobre similaridade de cosseno de embeddings L2-normalizados.</p>
      <p>A vivacidade bloqueia apenas quando EAR &lt; 0.25; o MAR é informativo.</p>
      <p>O modo Eigenfaces exige pelo menos duas imagens faciais cadastradas.</p>
    </div>
  </section>
`;
