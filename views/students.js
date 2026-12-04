window.AppViews = window.AppViews || {};

window.AppViews.cadastro = () => `
  <section class="page active" id="page-cadastro" aria-labelledby="registerTitle">
    <div class="page-intro">
      <p class="eyebrow">GESTÃO DE ALUNOS</p>
      <h1 id="registerTitle">Cadastro de alunos</h1>
      <p class="muted">Cadastre o aluno e, opcionalmente, a imagem de referência para a biometria.</p>
    </div>
    <div class="content-card form-card">
      <div class="card-heading"><div><h2>Informações do aluno</h2><p>Os dados são persistidos no banco do backend.</p></div><span class="demo-tag">BACKEND</span></div>
      <form id="studentForm">
        <div class="form-grid">
          <label class="field field-wide">Nome completo<input type="text" name="name" autocomplete="name" placeholder="Ex.: Ana Souza" required maxlength="100"></label>
          <label class="field">Matrícula<input type="text" name="code" placeholder="Ex.: 2024001" required maxlength="30"></label>
          <label class="field">Turma <input type="text" name="class_id" placeholder="Ex.: Ciência da Computação" maxlength="100"></label>
          <div class="field image-field">
            <span class="field-label">Imagem de referência <span class="optional">(opcional)</span></span>
            <label class="upload-box" for="studentImage">
              <span class="upload-symbol" aria-hidden="true">↑</span><span><strong>Escolher uma imagem</strong><small>JPG ou PNG · usada para registrar o rosto</small></span>
              <input id="studentImage" name="image" type="file" accept="image/png,image/jpeg">
            </label>
            <div class="image-preview" id="studentPreview" hidden></div>
          </div>
        </div>
        <div class="form-disclaimer"><span aria-hidden="true">ⓘ</span>Se uma imagem for selecionada, o rosto é cadastrado logo após a criação do aluno.</div>
        <div class="form-actions"><button class="button button-primary" type="submit">Adicionar aluno</button></div>
      </form>
    </div>
    <div class="content-card list-card">
      <div class="card-heading"><div><h2>Alunos cadastrados</h2><p id="studentListDescription">Nenhum aluno cadastrado.</p></div><span class="count-pill" id="studentListCount">0</span></div>
      <div class="student-list" id="studentList"><div class="empty-state compact-empty"><span aria-hidden="true">♙</span><p>Os alunos aparecerão aqui.</p></div></div>
      <input id="faceUpdateInput" type="file" accept="image/png,image/jpeg" hidden>
    </div>
  </section>
`;
