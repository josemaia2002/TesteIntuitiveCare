COPY operadoras(reg_ans, cnpj, razao_social, uf)
FROM '/workspace/IntuitiveCare/dados_processados_ans/operadoras.csv'
WITH (FORMAT CSV, HEADER, DELIMITER ';', ENCODING 'UTF8');


COPY despesas(reg_ans, ano, trimestre, valor_despesa)
FROM '/workspace/IntuitiveCare/dados_processados_ans/despesas.csv'
WITH (FORMAT CSV, HEADER, DELIMITER ';', ENCODING 'UTF8');


COPY despesas_agregadas(razao_social, uf, ano, valor_total, media_trimestral, desvio_padrao)
FROM '/workspace/IntuitiveCare/dados_processados_ans/despesas_agregadas.csv'
WITH (FORMAT CSV, HEADER, DELIMITER ';', ENCODING 'UTF8');