# Carga do Censo Escolar 2025

Coloque os CSVs oficiais ao lado dos scripts:
- Tabela_Matricula_2025_V2.csv
- Tabela_Curso_Tecnico_2025_V2.csv
- Tabela_Escola_2025_V2.csv

Os CSVs não estavam nos ZIPs fornecidos. Obtenha-os na página oficial do INEP: https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar ou no dataset da disciplina.

## Executar (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Configure o mesmo banco utilizado pela API.
python importar_microdados.py
python importar_cursos.py
python importar_infraestrutura.py
```

A migração SQL da API deve ser aplicada no banco existente para criar também os índices. O importador de infraestrutura adiciona as colunas ausentes de forma idempotente e atualiza as instituições já carregadas por CO_ENTIDADE. Não insere escolas que não aparecem na carga de matrículas; informa quantas linhas da tabela Escola não encontraram vínculo ativo. Os indicadores e resumo abrangem apenas o universo de instituições carregado.

`CENSO_ESTADOS` preserva o filtro original de Nordeste + Sudeste. Para carregar todos os estados, configure `CENSO_ESTADOS=AC,AL,AP,AM,BA,CE,DF,ES,GO,MA,MT,MS,MG,PA,PB,PR,PE,PI,RJ,RN,RS,RO,RR,SC,SP,SE,TO` antes de executar os três scripts. Alterar o filtro não apaga dados anteriormente importados.

A infraestrutura é vinculada por CO_ENTIDADE, não pelo id interno. O CSV deve conter IN_INTERNET, IN_BIBLIOTECA, IN_LABORATORIO_INFORMATICA, IN_QUADRA_ESPORTES, IN_ACESSIBILIDADE_INEXISTENTE, IN_AGUA_POTAVEL e IN_ESGOTO_INEXISTENTE. Acessibilidade é derivada por 1 - IN_ACESSIBILIDADE_INEXISTENTE. Valores desconhecidos permanecem NULL. O script verifica os nomes das colunas antes de atualizar. O cabeçalho real da versão V2 precisa ser confirmado com o arquivo oficial, não fornecido.
