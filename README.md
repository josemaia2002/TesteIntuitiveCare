# IntuitiveCare - Teste entrada

---

## Pré-requisitos

* **Docker** e **Docker Compose** (Essencial)
* **Node.js**

---

##  Guia de Execução Rápida (Docker)


### 1. Subir a Infraestrutura
Na raiz do projeto, execute o comando para construir as imagens e iniciar os serviços (Banco de Dados e Backend):
```

```bash
docker compose -f .devcontainer/docker-compose.yml up -d --build


# Instale as dependências
pip install -r requirements.txt

python src/etl.py

#criar tabelas
docker compose -f .devcontainer/docker-compose.yml exec -T db psql -U user_ans -d ans_database < sql/01_ddl.sql

#carregar dados para o banco
docker compose -f .devcontainer/docker-compose.yml cp dados_processados_ans db:/tmp/

docker compose -f .devcontainer/docker-compose.yml exec db psql -U user_ans -d ans_database -c "\copy operadoras FROM '/tmp/dados_processados_ans/operadoras.csv' WITH CSV HEADER DELIMITER ';' ENCODING 'UTF8'"


docker compose -f .devcontainer/docker-compose.yml exec db psql -U user_ans -d ans_database -c "\copy despesas(reg_ans, ano, trimestre, valor_despesa) FROM '/tmp/dados_processados_ans/despesas.csv' WITH CSV HEADER DELIMITER ';' ENCODING 'UTF8'"

docker compose -f .devcontainer/docker-compose.yml exec db psql -U user_ans -d ans_database -c "\copy despesas_agregadas FROM '/tmp/dados_processados_ans/despesas_agregadas.csv' WITH CSV HEADER DELIMITER ';' ENCODING 'UTF8'"


#  Inicia o servidor (Uvicorn) com Hot-Reload
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload

# Entre na pasta do frontend em outro terminal
cd frontend

# Instale as dependências
npm install

# Inicie o servidor de desenvolvimento
npm run dev

```

# Documentação técnica 

### Integração com API pública 

#### Processamento de arquivos

Optei pelo processamento incremental por arquivo, evitando carregar todo o conjunto de dados em memória. Essa abordagem reduz o consumo de RAM e torna o pipeline mais escalável e robusto, considerando o grande volume dos arquivos da ANS. O custo adicional de I/O é aceitável frente ao ganho de estabilidade e à capacidade de processar arquivos de tamanho variável sem risco de estouro de memória.

#### CNPJs duplicados 

Os registros foram mantidos e associados ao mesmo CNPJ, utilizando o cadastro oficial do CADOP como fonte de referência.
Essa abordagem foi adotada porque alterações de razão social podem ocorrer ao longo do tempo (fusões, rebranding, reorganizações societárias). A exclusão desses registros poderia causar perda de informação histórica. O CNPJ foi tratado como identificador principal da operadora

#### Valores não positivos em ValorDespesas 

Os valores zerados ou negativos foram mantidos no dataset, já que valores negativos ou nulos podem representar ajustes contábeis, estornos ou reclassificações financeiras. A remoção desses registros poderia distorcer análises financeiras agregadas. A decisão foi preservar os dados e permitir que análises posteriores definam filtros específicos, se necessário.

#### Trimestres com formatos inconsistentes

O trimestre foi padronizado durante a extração, sendo inferido diretamente do nome do arquivo (ex.: 1T2023, 2T2023), garantindo consistência no formato. A padronização na etapa de ETL evita inconsistências sem depender da formatação interna dos arquivos, garantindo uniformidade temporal para análises e agregações.

### Transformação e validação dos dados

#### Validação de CNPJ

Verificação de formato (14 dígitos numéricos)
Validação dos dígitos verificadores, conforme regra oficial do CNPJ

Os registros com CNPJ inválido não foram descartados, sendo apenas marcados com um indicador de invalidez (CNPJ_Valido = false). Decidi preservar os registros com CNPJ inválido, pois a exclusão poderia gerar perda de informações financeiras relevantes e distorcer totais agregados.

Prós:
Mantém a integridade histórica dos dados
Evita perda de informações financeiras
Permite auditorias e correções futuras

Contras:
Exige que análises posteriores filtrem registros inválidos quando necessário
Pode introduzir ruído em análises se não houver filtragem explícita


#### Validação de Valores Numéricos

Os campos financeiros foram convertidos para formato numérico. Valores zerados ou negativos foram mantidos, já que valores não positivos poderiam representar estornos, ajustes contábeis ou correções retroativas. A remoção automática desses registros poderia comprometer análises financeiras.

#### Registros com Razão Social vazia ou nula

Esses registros foram mantidos. A Razão Social é obtida a partir do CADOP e pode apresentar lacunas temporárias. A exclusão desses registros poderia resultar em perda de dados financeiros associados ao CNPJ/registro ANS.


#### Registros sem correspondência no cadastro (match de CNPJ)

Os registros do CSV consolidado foram mantidos, mesmo quando não houve correspondência no cadastro, preenchendo os campos adicionais com valores nulos. A ausência de match pode ocorrer devido a
operadoras desativadas, atrasos na atualização do cadastro E inconsistências históricas nos dados. A exclusão desses registros poderia causar perda de informações financeiras relevantes

#### CNPJs duplicados no cadastro

Os CNPJs duplicados no cadastro (CADOP) foram tratados utilizando o Registro ANS (REG_ANS) como chave primária da operadora. Durante a normalização dos dados cadastrais, foi mantido apenas um registro por REG_ANS, eliminando duplicidades geradas por múltiplas ocorrências do mesmo CNPJ com informações cadastrais distintas. Essa decisão se baseia no fato de que o Registro ANS é o identificador institucional único e estável definido pela ANS.


#### Estratégia de Processamento do Join

O join entre os dados consolidados e o cadastro de operadoras foi realizado de forma incremental, durante o processamento de cada arquivo individual.
Escolhi esse caminho porque o volume dos arquivos de despesas da ANS é elevado e pode crescer continuamente. Carregar todos os dados em memória para realizar um join único aumentaria o consumo de RAM e reduziria a escalabilidade da solução. Ao realizar o join incrementalmente, o uso de memória permanece controlado, o pipeline se torna mais robusto e o processamento se mantém viável mesmo com datasets maiores.

#### Agregação

Os dados foram agregados por Razão Social e UF, calculando o total de despesas por operadora/UF. Como desafio adicional, também foram calculados a média trimestral das despesas e o desvio padrão, permitindo identificar operadoras com maior variabilidade de gastos ao longo do tempo. O resultado agregado foi ordenado pelo valor total de despesas (ordem decrescente) e salvo no arquivo despesas_agregadas.csv, posteriormente compactado conforme solicitado.

#### Ordenação 
A ordenação foi realizada após a etapa de agregação, quando o volume de dados já se encontra significativamente reduzido. Essa estratégia minimiza o custo computacional e o uso de memória, tornando viável a ordenação em memória mesmo em ambientes com recursos limitados. Ordenar os dados antes da agregação aumentaria desnecessariamente o volume processado, impactando desempenho sem benefício analítico adicional. A abordagem adotada prioriza eficiência, simplicidade e escalabilidade.

### Banco de dados e análise 

#### Estruturação das Tabelas (DDL)

Adotei a opção B(modelo normalizado), separando dados cadastrais das operadoras e dados financeiros de despesas. Escolhei essa opção levando em conta o volume de dados, que tende a crescer significativamente ao longo do tempo, como pode ser observado nas tabelas de despesas. Também considerei a frequência de atualizações, dados cadastrais sofrem alterações pontuais. Com normalização, atualizações não impactam a tabela de transações. Além disso, considerei a complexidade analítica: joins simples são aceitáveis e não comprometem performance quando combinados com índices adequados.

#### Tipos de dados
Valores monetários foram representados por DECIMAL(15,2) em vez de FLOAT ou INTEGER, já que FLOAT gera erros de precisão e INTEGER (centavos) exige conversões constantes. DECIMAL garante precisão financeira e legibilidade.

Datas foram representadas por ano + trimestre (INT), porque o dado original é trimestral, evita ambiguidades de parsing e melhora o desempenho em agregações analíticas.


#### Tratamento de Inconsistências 

Valores NULL em campos obrigatórios. Registros inválidos foram descartados durante o pré-processamento para evitar dados incompletos que comprometam agregações financeiras.

No caso de Strings em campos numéricos
há uma tentativa de conversão no pipeline de ETL, sendo os registros não conversíveis rejeitados, pois valores financeiros imprecisos geram análises incorretas.

Para datas em formatos inconsistentes foi feita normalização prévia para ano e trimestre.

#### Query 1
Para calcular o crescimento entre o primeiro e o último trimestre, foi utilizada a identificação dos pontos extremos disponíveis por operadora, em vez de assumir presença em todos os trimestres. Essa abordagem permite incluir operadoras com séries temporais incompletas, evitando preenchimentos artificiais de dados. Em contrapartida, o intervalo temporal entre os pontos comparados pode variar entre operadoras, mas a análise permanece fiel aos dados reais disponíveis

#### Query 2
A distribuição por UF foi calculada via agregação direta das despesas com JOIN na tabela de operadoras, obtendo o total de despesas e a média de despesas por operadora. Optei por uma query simples e eficiente, favorecendo legibilidade e bom desempenho com apoio de índices. A média representa o comportamento agregado das operadoras no estado, sem introduzir complexidade adicional de subagregações.

#### Query 3
A identificação das operadoras acima da média foi feita em duas etapas: cálculo da média geral por trimestre e comparação das despesas individuais contra essa média. O uso de CTEs melhora a clareza e manutenção da query, evitando subqueries correlacionadas. Embora possa gerar resultados intermediários, o impacto de performance é baixo frente ao ganho em legibilidade e previsibilidade.

### Backend

#### Escolha do Framework

Foi utilizado FastAPI (Opção B).

Justificativa:

Baixa complexidade para APIs REST com múltiplas rotas.

Melhor performance nativa que Flask, baseada em ASGI.

Validação automática de parâmetros e documentação integrada (/docs), reduzindo código boilerplate.

O FastAPI oferece melhor equilíbrio entre performance, produtividade e manutenção para este projeto.

#### Estratégia de Paginação

Foi adotada paginação baseada em offset (page + limit).

Justificativa:

Volume de dados moderado e baixa taxa de escrita.

Simplicidade de implementação e uso no frontend.

Compatível com ordenação estável por Razão Social.

Trade-off:
Offset-based pagination pode degradar em tabelas muito grandes, mas é adequada ao volume atual e facilita entendimento e manutenção.


#### Cache vs Queries Diretas

Para a rota /api/estatisticas, optou-se por queries diretas (on-the-fly).

Justificativa:

Dados possuem baixa frequência de atualização.

Volume (< 1 milhão de registros) permite execução rápida no PostgreSQL.

Evita complexidade adicional de cache (Redis) ou sincronização de tabelas pré-agregadas.

Essa decisão prioriza simplicidade e consistência dos dados sobre otimizações prematuras.


#### Estrutura de Resposta da API

Foi adotada a Opção B: Dados + Metadados.

Justificativa:

Facilita a implementação de paginação no frontend, eliminando cálculos adicionais.

Permite exibir informações como total de registros, página atual e limite por página.

Torna a API mais explícita e autoexplicativa para consumo por diferentes clientes.

O pequeno aumento no tamanho da resposta é compensado pela melhor experiência de uso e menor acoplamento entre frontend e backend.


### Frontend

#### Estratégia de Busca e Filtro

Escolha: Opção A — Busca no servidor

Justificativa:

O volume de operadoras pode crescer significativamente, tornando a busca no cliente inviável.

Reduz o tráfego de dados para o frontend, trazendo apenas o subconjunto necessário.

Garante consistência entre paginação e resultados filtrados.

Essa abordagem melhora a escalabilidade e mantém boa experiência do usuário mesmo com muitos registros.

#### Gerenciamento de Estado

Escolha: Opção A — Estado local com ref e composição simples (Vue 3)

Justificativa:

A aplicação possui escopo limitado e poucas telas.

Não há necessidade de compartilhar estado global entre múltiplos componentes.

Evita complexidade adicional de Vuex/Pinia sem ganho real.

Para aplicações maiores, Pinia seria uma evolução natural.

#### Performance da Tabela

Escolha: Paginação no backend + renderização simples no frontend

Justificativa:

Limita a quantidade de linhas renderizadas simultaneamente.

Evita problemas de performance do DOM e mantém interface responsiva.

Solução simples e suficiente para o volume esperado de dados.

Não foi utilizado virtual scrolling por não ser necessário no contexto atual.

#### Tratamento de Erros e Loading

Abordagem adotada:

Loading: indicador visual durante chamadas assíncronas (loading state).

Erros de rede/API: mensagens genéricas para o usuário e log detalhado no console.

Dados vazios: mensagens claras indicando ausência de registros.

Justificativa:
Mensagens genéricas evitam exposição de detalhes técnicos ao usuário final, enquanto o console preserva informações úteis para debug durante o desenvolvimento.