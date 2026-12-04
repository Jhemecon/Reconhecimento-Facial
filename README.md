# Reconhecimento Facial — Protótipo Educacional

Sistema de controle de presença com reconhecimento facial para a disciplina de
Álgebra Linear II. O backend é uma API FastAPI com SQLite; o frontend é uma SPA
em JavaScript puro que consome a API.

O projeto agora integra explicitamente os tópicos da disciplina:

- transformações lineares (redimensionamento, alinhamento e normalização);
- autovalores/autovetores e diagonalização (Eigenfaces/PCA);
- espaços com produto interno (similaridade de cosseno);
- projeção ortogonal, Gram-Schmidt e redução de ruído por reconstrução;
- núcleo, imagem e mudança de base com exemplos executáveis.

---

## 1. Requisitos

- Python 3.10+ (testado com 3.13)
- Dependências de runtime: `requirements.txt`
- Dependências de teste: `requirements-dev.txt`
- Câmera do navegador exige `localhost` ou HTTPS; upload de foto funciona sem câmera.
- Os modelos YuNet, SFace e `face_landmarker.task` são baixados automaticamente
  na primeira execução que precisar do motor facial.

## 2. Instalação

```bash
git clone <repository-url>
cd "Reconhecimento Facial"

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
pip install -r requirements-dev.txt   # necessário para pytest
```

Opcionalmente, baixe os modelos antes de iniciar o servidor:

```bash
python -c "from main_backup import download_models; download_models()"
```

Se o download falhar, o backend levanta um erro claro indicando o modelo e a URL.
Os arquivos ficam em `models/` e não são versionados.

## 3. Execução

O entrypoint documentado é `main:app` (um alias para `main_backup:app`):

```bash
venv/bin/uvicorn main:app --reload
# ou: venv/bin/python main_backup.py
```

A API fica em `http://localhost:8000`. A documentação interativa está em
`http://localhost:8000/docs`.

Para o frontend, sirva a pasta do projeto em `http://localhost:3000` (uma das
origens permitidas pelo CORS):

```bash
python3 -m http.server 3000
```

Abra `http://localhost:3000`. O frontend usa `X-API-Key` em todas as rotas de
dados e envia preflight `OPTIONS` sem chave, conforme o contrato abaixo.

> **Login opcional fora de escopo.** O enunciado permite uma tela de login
> administrativa opcional. Esta entrega mantém apenas a autenticação por
> `X-API-Key` e documenta a decisão; não há tela de login.

## 4. Contrato da API

Todas as rotas de dados exigem o header `X-API-Key`. O valor padrão de
demonstração é `demo-key-change-in-production` (constante `EXPECTED_API_KEY` em
`main_backup.py`). Requisições `OPTIONS` e `GET /health` são públicas.

### Erros

| Código | Significado |
| --- | --- |
| 400 | validação (JSON inválido, imagem inválida, cooldown, limiar fora de faixa) |
| 403 | API key ausente ou inválida |
| 404 | aluno/registro não encontrado |
| 429 | limite de requisições por cliente excedido |
| 422 | corpo de requisição incompatível com o schema |

### Endpoints

| Método | Rota | Corpo / parâmetros | Resposta |
| --- | --- | --- | --- |
| GET | `/health` | — | `{"status": "ok"}` (público) |
| POST | `/students` | JSON `{code, name, class_id}` | aluno criado com `biometric_status: "pending"` |
| GET | `/students` | query opcional `class_id` | lista de alunos |
| GET | `/students/{code}` | — | aluno + `has_embedding` e `has_face_image` |
| POST | `/students/{code}/face` | multipart `file` (JPEG/PNG, ≤ 5 MB) | `{success, face_detected, embedding_generated, biometric_status, class_id, code, message}` |
| POST | `/attendance` | form `code`, `type` (`entry`/`exit`) | `{"message": ...}`; aplica cooldown de 30 s do mesmo tipo |
| GET | `/attendance/{code}` | — | lista `{timestamp, type}` |
| GET | `/report` | query `class_id?`, `start?`, `end?`, `date?` | relatório por aluno com `entry`/`exit` |
| GET | `/report/{class_id}` | query `date?` | compatibilidade com o relatório por turma |
| POST | `/recognize` | multipart `file` (JPEG/PNG, ≤ 5 MB) | resultado do reconhecimento (abaixo) |
| GET | `/access-attempts` | `status?`, `student_code?`, `start?`, `end?`, `limit?`, `offset?` | `{items, total, limit, offset}`, mais recente primeiro |
| GET | `/stats` | — | `{total_students, authorized_today, blocked_today, average_similarity_today, date}` |
| GET | `/settings` | — | configurações persistidas |
| PUT | `/settings` | JSON parcial com `similarity_threshold`, `recognition_mode`, `eigenfaces_components`, `show_math_details` | configurações atualizadas |

#### Resposta de `POST /recognize`

```json
{
  "match": true,
  "status": "authorized",
  "reason": "match",
  "similarity_score": 0.82,
  "student": {"id": 1, "code": "2024001", "name": "Ana Souza"},
  "liveness": {"ear": 0.31, "mar": 0.42},
  "mode": "sface",
  "attendance_marked": true
}
```

Motivos de bloqueio: `no_face`, `liveness_failure` (apenas `EAR < 0.25`),
`no_match` e `insufficient_gallery` (modo Eigenfaces com menos de duas imagens).
O `MAR` é retornado como diagnóstico e **não** bloqueia o reconhecimento.

#### Configurações

`GET /settings` retorna:

```json
{
  "similarity_threshold": 0.6,
  "recognition_mode": "sface",
  "eigenfaces_components": 20,
  "show_math_details": true,
  "min_face": 80,
  "detect_conf_threshold": 0.5
}
```

`PUT /settings` aceita atualização parcial. Valores inválidos retornam HTTP 400.
As configurações são gravadas na tabela `settings` e sobrevivem a reinícios.

## 5. Regras de negócio

- **Melhor correspondência:** o reconhecimento calcula a similaridade de todos
  os embeddings e escolhe o maior score, independentemente da ordem no banco.
  O melhor score é registrado mesmo quando fica abaixo do limiar.
- **Vivacidade:** apenas olhos fechados (`EAR < 0.25`) bloqueiam. Boca fechada
  não bloqueia; o `MAR` é informativo.
- **Cooldown de presença:** entrada após entrada ou saída após saída em menos de
  30 s é rejeitada; transições entrada↔saída são aceitas. A mesma regra vale
  para marcação manual e reconhecimento automático, sem duplicar registros.
- **Auditoria:** toda tentativa (autorizada ou bloqueada) é gravada em
  `access_attempts` com data/hora, aluno (ou `Desconhecido`), motivo e score.

## 6. Álgebra linear no pipeline

Arquivos principais: `core/linear_algebra.py` e `core/eigenfaces.py`.
Os testes correspondentes estão em `tests/test_linear_algebra.py`,
`tests/test_eigenfaces.py` e `tests/test_face_engine.py`.

| Conceito | Implementação | Onde é usado |
| --- | --- | --- |
| Transformação de escala | `scaling_matrix`, `matrix_resize` | pré-processamento para 112×112 |
| Rotação + translação | `rotation_matrix`, `translation_matrix`, `matrix_align` | alinhamento pelos olhos |
| Normalização L2 | `l2_normalize` | embeddings prontos para produto interno |
| Centralização e covariância | `center_data`, `covariance_matrix`, `gram_matrix` | construção da galeria Eigenfaces |
| Polinômio característico / diagonalização | `eigen_decomposition` (`numpy.linalg.eigh`) | autovalores e autovetores |
| Projeção e reconstrução | `project`, `reconstruct` | coeficientes e ruído removido |
| Produto interno | similaridade de cosseno em `core/eigenfaces.py` | decisão de match |
| Gram-Schmidt | `gram_schmidt` | base ortonormal / projeção idempotente |
| Núcleo e imagem | `kernel_image_example` | exemplo executável de transformação |
| Mudança de base | `change_of_basis` | pixel space ↔ eigenface space |

### Eigenfaces

No modo `eigenfaces`, o cadastro facial armazena também a imagem alinhada
112×112 em escala de cinza na tabela `face_images`. A galeria é centralizada,
a matriz de Gram (ou covariância) é diagonalizada, os `k` maiores autovetores
são promovidos a eigenfaces e a consulta é classificada pela distância no
espaço de coeficientes. Quando `show_math_details` está ativo, a resposta inclui
autovalores, coeficientes e erro de reconstrução. Com menos de duas imagens a
resposta é `insufficient_gallery`.

O modo `sface` continua sendo o padrão por ter maior acurácia.

## 7. Testes

```bash
venv/bin/python -m pytest tests -q
```

A suíte usa banco temporário por teste e um motor facial falso determinístico
(`tests/conftest.py`), portanto não exige modelos nem câmera. Ela cobre:

- autenticação, CORS preflight, rate limit e validação de upload;
- cadastro de aluno e rosto, strings de status biométrico;
- reconhecimento autorizado/bloqueado, melhor score, vivacidade e cooldown;
- configurações persistentes, auditoria, estatísticas e relatórios;
- álgebra linear, Eigenfaces, reconstrução e migração de banco.

Verificação manual/automatizada ponta a ponta: cadastre um aluno, envie uma foto
para `/students/{code}/face`, reconheça em `/recognize`, confira
`/access-attempts` e `/stats`, altere o limiar em `/settings` e troque para o
modo `eigenfaces`.

## 8. Estrutura do projeto

```
.
├── api.js                    cliente HTTP compartilhado do frontend
├── app.js                    navegação, câmera e integração das telas
├── main.py                   entrypoint (re-exporta app)
├── main_backup.py            backend FastAPI/SQLite
├── core/
│   ├── face_engine_v2.py     YuNet + SFace + MediaPipe
│   ├── linear_algebra.py     funções puras de álgebra linear
│   └── eigenfaces.py         galeria, projeção e classificação PCA
├── models/                   YuNet, SFace e FaceLandmarker (não versionados)
├── views/                    telas da SPA
├── tests/                    suíte determinística
├── requirements.txt          dependências de runtime
└── requirements-dev.txt      dependências de teste
```

## 9. Limitações conhecidas

- A vivacidade é básica (EAR) e pode ser enganada por uma foto com olhos abertos.
- Eigenfaces usa normalmente uma imagem por aluno; a acurácia é menor que SFace.
- Apenas o recorte alinhado em cinza é armazenado (não a foto original), e o
  banco permanece local e ignorado pelo git.
- O servidor é pensado para um único worker; o motor é compartilhado e
  inicializado de forma lazy.
- A API key é uma constante de demonstração; em produção deve vir de ambiente.
