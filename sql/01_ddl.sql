DROP TABLE IF EXISTS despesas_agregadas;
DROP TABLE IF EXISTS despesas;
DROP TABLE IF EXISTS operadoras;


CREATE TABLE operadoras (
    reg_ans VARCHAR(10) PRIMARY KEY, 
    cnpj VARCHAR(14),
    razao_social VARCHAR(255),
    uf VARCHAR(5)
);

CREATE TABLE despesas (
    id SERIAL PRIMARY KEY,
    reg_ans VARCHAR(10),
    ano INT,
    trimestre INT,
    valor_despesa DECIMAL(15,2)
);


CREATE TABLE despesas_agregadas (
    razao_social VARCHAR(255),
    uf VARCHAR(5),
    ano INT,
    valor_total DECIMAL(15,2),
    media_trimestral DECIMAL(15,2),
    desvio_padrao DECIMAL(15,2) 
);

CREATE INDEX idx_operadora_uf ON operadoras(uf);
CREATE INDEX idx_despesa_ano_tri ON despesas(ano, trimestre);