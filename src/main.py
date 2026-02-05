from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional, List
import os

app = FastAPI(
    title="API ANS - IntuitiveCare",
    description="API para consulta de dados de operadoras e despesas da ANS",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_CONFIG = {
    "dbname": os.environ.get("PGDATABASE", "ans_database"),
    "user": os.environ.get("PGUSER", "user_ans"),
    "password": os.environ.get("PGPASSWORD", "password_ans"),
    "host": os.environ.get("PGHOST", "localhost"),
    "port": os.environ.get("PGPORT", "5432")
}

def get_db_connection():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"Erro ao conectar ao banco: {e}")
        raise HTTPException(status_code=500, detail="Erro de conexão com o banco de dados")

@app.get("/")
def read_root():
    return {"message": "API ANS Online. Acesse /docs para documentação."}

# --- ROTA 1: Listar Operadoras (Com paginação e Busca) ---
@app.get("/api/operadoras")
def listar_operadoras(
    busca: Optional[str] = Query(None, description="Buscar por Razão Social ou CNPJ"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100)
):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    offset = (page - 1) * limit
    
    query_base = "FROM operadoras"
    params = []
    
    if busca:
        query_base += " WHERE razao_social ILIKE %s OR cnpj ILIKE %s"
        params.extend([f"%{busca}%", f"%{busca}%"])
    
    # Totalizadores para paginação
    cursor.execute(f"SELECT COUNT(*) as total {query_base}", tuple(params))
    total_registros = cursor.fetchone()['total']
    
    # Busca paginada
    sql = f"SELECT reg_ans, cnpj, razao_social, uf {query_base} ORDER BY razao_social LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    cursor.execute(sql, tuple(params))
    resultados = cursor.fetchall()
    conn.close()
    
    return {
        "data": resultados,
        "metadata": {
            "total": total_registros,
            "page": page,
            "limit": limit
        }
    }

# --- ROTA 2: Detalhes de uma Operadora Específica ---
@app.get("/api/operadoras/{identificador}")
def detalhes_operadora(identificador: str):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    # Tenta buscar por CNPJ ou Registro ANS (removendo pontuações se houver)
    identificador_limpo = identificador.replace(".", "").replace("/", "").replace("-", "")
    
    cursor.execute("""
        SELECT * FROM operadoras 
        WHERE replace(replace(replace(cnpj, '.', ''), '/', ''), '-', '') = %s 
           OR reg_ans = %s
    """, (identificador_limpo, identificador))
    
    operadora = cursor.fetchone()
    conn.close()
    
    if not operadora:
        raise HTTPException(status_code=404, detail="Operadora não encontrada")
        
    return operadora

# --- ROTA 3: Histórico de Despesas da Operadora ---
@app.get("/api/operadoras/{identificador}/despesas")
def historico_despesas_operadora(identificador: str):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    # Primeiro, descobre o reg_ans dessa operadora
    identificador_limpo = identificador.replace(".", "").replace("/", "").replace("-", "")
    cursor.execute("""
        SELECT reg_ans FROM operadoras 
        WHERE replace(replace(replace(cnpj, '.', ''), '/', ''), '-', '') = %s 
           OR reg_ans = %s
    """, (identificador_limpo, identificador))
    
    op = cursor.fetchone()
    if not op:
        conn.close()
        raise HTTPException(status_code=404, detail="Operadora não encontrada")
    
    reg_ans = op['reg_ans']
    
    # Busca as despesas ordenadas por tempo
    cursor.execute("""
        SELECT ano, trimestre, valor_despesa 
        FROM despesas 
        WHERE reg_ans = %s 
        ORDER BY ano DESC, trimestre DESC
    """, (reg_ans,))
    
    despesas = cursor.fetchall()
    conn.close()
    
    return {"reg_ans": reg_ans, "historico": despesas}

# --- ROTA 4: Estatísticas Agregadas (Total, Média, Top 5) ---
@app.get("/api/estatisticas")
def estatisticas_gerais():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    # 1. Total Geral e Média
    cursor.execute("SELECT SUM(valor_despesa) as total_geral, AVG(valor_despesa) as media_geral FROM despesas")
    geral = cursor.fetchone()
    
    # 2. Top 5 Operadoras (maiores despesas totais)
    cursor.execute("""
        SELECT o.razao_social, SUM(d.valor_despesa) as total 
        FROM despesas d
        JOIN operadoras o ON d.reg_ans = o.reg_ans
        GROUP BY o.razao_social
        ORDER BY total DESC
        LIMIT 5
    """)
    top_5 = cursor.fetchall()
    
    # 3. Despesas por Trimestre (Evolução Temporal)
    cursor.execute("""
        SELECT ano, trimestre, SUM(valor_despesa) as total 
        FROM despesas 
        GROUP BY ano, trimestre 
        ORDER BY ano, trimestre
    """)
    por_trimestre = cursor.fetchall()
    
    conn.close()
    
    return {
        "estatisticas_gerais": geral,
        "top_5_operadoras": top_5,
        "evolucao_trimestral": por_trimestre
    }