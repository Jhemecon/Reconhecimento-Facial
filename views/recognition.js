window.AppViews = window.AppViews || {};

window.AppViews.reconhecimento = () => `
  <section class="page active" id="page-reconhecimento" aria-labelledby="recognitionTitle">
    <div class="page-intro">
      <p class="eyebrow">VERIFICAÇÃO DE PRESENÇA</p>
      <h1 id="recognitionTitle">Reconhecimento facial</h1>
      <p class="muted">Use a câmera ou uma fotografia para consultar o backend.</p>
    </div>
    <div class="recognition-layout">
      <div class="content-card camera-card">
        <div class="card-heading">
          <div><h2>Captura de imagem</h2><p>Ative a câmera ou selecione uma foto</p></div>
          <span class="camera-status">
            <span class="status-dot status-dot-muted"></span>
            <span id="cameraStatus">Câmera desligada</span>
          </span>
        </div>
        <div class="camera-stage" id="cameraStage">
          <video id="cameraVideo" autoplay playsinline muted hidden></video>
          <div class="camera-placeholder" id="cameraPlaceholder">
            <span class="camera-frame" aria-hidden="true"><span></span></span>
            <strong>A imagem aparecerá aqui</strong>
            <small>A câmera só será solicitada quando você clicar no botão.</small>
          </div>
          <img id="recognitionImagePreview" alt="Pré-visualização da imagem selecionada" hidden>
          <div class="camera-overlay" id="cameraOverlay" hidden>
            <span class="live-dot"></span>PRÉ-VISUALIZAÇÃO
          </div>
        </div>
        <div class="capture-actions">
          <button class="button button-secondary" id="cameraButton" type="button">
            <span aria-hidden="true">◉</span> Ativar câmera
          </button>
          <label class="button button-secondary upload-button" for="recognitionImage">
            ↑ Selecionar imagem
          </label>
          <input id="recognitionImage" type="file" accept="image/png,image/jpeg" hidden>
          <button class="button button-secondary" id="captureButton" type="button">Capturar e reconhecer</button>
          <button class="button button-primary" id="recognizeButton" type="button">Reconhecer</button>
        </div>
        <div class="result-panel" id="recognitionResult" aria-live="polite" hidden>
          <div id="recognitionResultStatus" class="result-status"></div>
          <div id="recognitionResultDetails" class="result-details"></div>
        </div>
      </div>
      <aside class="content-card steps-card">
        <div class="card-heading"><div><h2>Etapas do fluxo</h2><p>Processamento no backend.</p></div>
        <ol class="steps-list">
          <li class="step-done"><span>1</span><div><strong>Captura</strong><small>Webcam ou fotografia</small></div></li>
          <li class="step-active"><span>2</span><div><strong>Vivacidade</strong><small>EAR e MAR</small></div></li>
          <li><span>3</span><div><strong>Representação</strong><small>SFace ou Eigenfaces</small></div></li>
          <li><span>4</span><div><strong>Resultado e auditoria</strong><small>Histórico persistido</small></div></li>
        </ol>
        <div class="integration-note">
          <strong>Modo de reconhecimento</strong>
          <p>Configure SFace ou Eigenfaces na tela de configurações.</p>
        </div>
      </aside>
    </div>
  </section>
`;
