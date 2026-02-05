-- Query 1
WITH trimestres AS (
    SELECT 
        reg_ans,
        valor_despesa,
        trimestre,
        ROW_NUMBER() OVER (PARTITION BY reg_ans ORDER BY ano ASC, trimestre ASC) as rn_primeiro,
        ROW_NUMBER() OVER (PARTITION BY reg_ans ORDER BY ano DESC, trimestre DESC) as rn_ultimo
    FROM despesas
),
primeiro_trim AS (
    SELECT reg_ans, valor_despesa as valor_inicial FROM trimestres WHERE rn_primeiro = 1
),
ultimo_trim AS (
    SELECT reg_ans, valor_despesa as valor_final FROM trimestres WHERE rn_ultimo = 1
)
SELECT 
    p.reg_ans,
    (u.valor_final - p.valor_inicial) as crescimento_absoluto
FROM primeiro_trim p
JOIN ultimo_trim u ON p.reg_ans = u.reg_ans
WHERE p.valor_inicial > 0
ORDER BY crescimento_absoluto DESC
LIMIT 5;

-- Query 2
SELECT 
    o.uf,
    SUM(d.valor_despesa) as total_despesas,
    AVG(d.valor_despesa) as media_por_lancamento
FROM despesas d
JOIN operadoras o ON d.reg_ans = o.reg_ans
WHERE o.uf IS NOT NULL
GROUP BY o.uf
ORDER BY total_despesas DESC
LIMIT 5;

-- Query 3
WITH media_geral AS (
    SELECT trimestre, AVG(valor_despesa) as media_trimestre
    FROM despesas
    GROUP BY trimestre
),
operadoras_acima AS (
    SELECT 
        d.reg_ans,
        d.trimestre
    FROM despesas d
    JOIN media_geral m ON d.trimestre = m.trimestre
    WHERE d.valor_despesa > m.media_trimestre
)
SELECT COUNT(DISTINCT reg_ans) as qtd_operadoras_acima_media
FROM (
    SELECT reg_ans
    FROM operadoras_acima
    GROUP BY reg_ans
    HAVING COUNT(trimestre) >= 2
) sub;