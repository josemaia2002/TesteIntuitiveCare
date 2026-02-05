import requests
import zipfile
import io
import pandas as pd
import re
import shutil
import numpy as np
from pathlib import Path
from bs4 import BeautifulSoup

# Configurações
URL_BASE_ANS = "https://dadosabertos.ans.gov.br/FTP/PDA/demonstracoes_contabeis"
URL_CADOP = "https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/Relatorio_cadop.csv"
DIRETORIO_SAIDA = Path("./dados_processados_ans")

if DIRETORIO_SAIDA.exists():
    shutil.rmtree(DIRETORIO_SAIDA)
DIRETORIO_SAIDA.mkdir(exist_ok=True)

# Função Validação CNPJ

def validar_cnpj(cnpj):
    """
    Valida dígitos verificadores do CNPJ (Requisito 2.1).
    Retorna True se válido, False se inválido.
    """
    cnpj = re.sub(r'\D', '', str(cnpj))
    if len(cnpj) != 14 or len(set(cnpj)) == 1:
        return False

    # Validação do primeiro dígito
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(a) * b for a, b in zip(cnpj[:12], pesos))
    resto = soma % 11
    d1 = 0 if resto < 2 else 11 - resto

    if int(cnpj[12]) != d1:
        return False

    # Validação do segundo dígito
    pesos.insert(0, 6)
    soma = sum(int(a) * b for a, b in zip(cnpj[:13], pesos))
    resto = soma % 11
    d2 = 0 if resto < 2 else 11 - resto

    return int(cnpj[13]) == d2

# Extração 

def listar_urls_trimestrais(limite=3):
    try:
        resp = requests.get(f"{URL_BASE_ANS}/")
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        links_anos = [
            f"{URL_BASE_ANS}/{a['href']}"
            for a in soup.find_all("a", href=True)
            if a["href"].strip("/").isdigit() and len(a["href"].strip("/")) == 4
        ]
        links_anos.sort(reverse=True)

        urls_zips = []
        for link_ano in links_anos:
            if len(urls_zips) >= limite: break
            r = requests.get(link_ano)
            if r.status_code != 200: continue
            soup_ano = BeautifulSoup(r.text, "lxml")
            zips = [
                f"{link_ano}{a['href']}"
                for a in soup_ano.find_all("a", href=True)
                if a["href"].lower().endswith(".zip")
            ]
            urls_zips.extend(sorted(zips, reverse=True))

        return urls_zips[:limite]
    except Exception as e:
        print(f"[ERRO] Falha ao listar diretórios: {e}")
        return []

def baixar_cadop():
    """Baixa CADOP incluindo a UF (Necessário para Teste 2.3)"""
    print(">>> Baixando Cadastro de Operadoras (CADOP)...")
    try:
        # Tenta ler com separador ; e encoding latin1 (padrão ANS)
        df = pd.read_csv(URL_CADOP, sep=";", encoding="latin1", dtype=str)

        # Ajuste para nomes de colunas que podem variar
        df.columns = df.columns.str.strip()

        # Mapeamento para garantir consistência
        cols_map = {
            'REGISTRO_OPERADORA': 'REG_ANS',
            'Razao_Social': 'RazaoSocial',
            'CNPJ': 'CNPJ',
            'UF': 'UF' 
        }

        # Verifica se as colunas existem antes de renomear
        cols_presentes = [c for c in cols_map.keys() if c in df.columns]
        df = df[cols_presentes].rename(columns=cols_map)

        if 'REG_ANS' in df.columns:
            df['REG_ANS'] = df['REG_ANS'].str.strip()

        if 'CNPJ' in df.columns:
            df['CNPJ'] = df['CNPJ'].str.replace(r'\D', '', regex=True).str.zfill(14)

        return df
    except Exception as e:
        print(f"[ERRO CRÍTICO] CADOP falhou: {e}")
        exit(1)

def ler_dataframe_bruto(caminho_arquivo):
    ext = caminho_arquivo.suffix.lower()
    try:
        if ext == '.xlsx':
            return pd.read_excel(caminho_arquivo, dtype=str)
        elif ext in ['.csv', '.txt']:
            try:
                return pd.read_csv(caminho_arquivo, sep=';', encoding='utf-8', dtype=str)
            except UnicodeDecodeError:
                return pd.read_csv(caminho_arquivo, sep=';', encoding='latin-1', dtype=str)
    except Exception:
        return None
    return None

# Transformação

def limpar_float(val):
    if pd.isna(val) or val == '': return 0.0
    val_str = str(val).replace('.', '').replace(',', '.')
    try:
        return float(val_str)
    except ValueError:
        return 0.0

def processar_dataframe(df, metadados_arquivo):
    mapa_colunas = {
        'CD_CONTA': 'DESCRICAO',
        'DE_CONTA': 'DESCRICAO',
        'VL_SALDO_FINAL_D': 'VL_SALDO_FINAL',
        'VL_SALDO_INICIAL_D': 'VL_SALDO_INICIAL'
    }
    df = df.rename(columns=mapa_colunas)
    df.columns = [c.upper() for c in df.columns]

    if 'DESCRICAO' not in df.columns: return None

    # Filtragem
    mask = df['DESCRICAO'].str.contains(r'eventos|sinistros', case=False, na=False)
    df_filtrado = df[mask].copy()

    if df_filtrado.empty: return None

    # Tratamento Numérico
    for col in ['VL_SALDO_INICIAL', 'VL_SALDO_FINAL']:
        col_name = col if col in df_filtrado.columns else None
        if col_name:
            df_filtrado[col_name] = df_filtrado[col_name].apply(limpar_float)
        else:
            df_filtrado[col] = 0.0

    df_filtrado['ValorDespesas'] = df_filtrado['VL_SALDO_FINAL'] - df_filtrado['VL_SALDO_INICIAL']

    # Metadados
    df_filtrado['Trimestre'] = metadados_arquivo['trimestre']
    df_filtrado['Ano'] = metadados_arquivo['ano']
    df_filtrado['REG_ANS'] = df_filtrado['REG_ANS'].astype(str).str.strip()

    return df_filtrado[['REG_ANS', 'Trimestre', 'Ano', 'ValorDespesas']]

# Pipeline

def executar_pipeline_etl():
    df_cadop = baixar_cadop()

    print(">>> Buscando arquivos no FTP...")
    urls_zips = listar_urls_trimestrais(limite=3)
    lista_dfs_processados = []

    for url in urls_zips:
        nome_zip = url.split("/")[-1]
        print(f"--> Processando ZIP: {nome_zip}")
        try:
            resp = requests.get(url)
            zip_buffer = io.BytesIO(resp.content)
            with zipfile.ZipFile(zip_buffer) as z:
                for nome_arq in z.namelist():
                    ext = Path(nome_arq).suffix.lower()
                    if ext not in ['.csv', '.txt', '.xlsx']: continue

                    match = re.search(r'(\d)T(\d{4})', nome_arq, re.IGNORECASE)
                    if not match: continue
                    trimestre, ano = match.groups()

                    caminho_tmp = DIRETORIO_SAIDA / nome_arq
                    with open(caminho_tmp, "wb") as f:
                        f.write(z.read(nome_arq))

                    df_bruto = ler_dataframe_bruto(caminho_tmp)
                    if df_bruto is not None:
                        df_limpo = processar_dataframe(df_bruto, {'trimestre': trimestre, 'ano': ano})
                        if df_limpo is not None:
                            # Merge com CADOP para pegar CNPJ e RazaoSocial
                            df_merged = pd.merge(df_limpo, df_cadop, on='REG_ANS', how='left')
                            lista_dfs_processados.append(df_merged)
                    caminho_tmp.unlink()
        except Exception as e:
            print(f"[ERRO] ZIP {nome_zip}: {e}")

    if not lista_dfs_processados: return

    print(">>> Consolidando dados...")
    df_consolidado = pd.concat(lista_dfs_processados, ignore_index=True)

    # --- TESTE 2.1: Validação de Dados ---
    print(">>> Aplicando validações (Teste 2.1)...")
    # Filtra CNPJs válidos matematicamente
    df_consolidado['CNPJ_Valido'] = df_consolidado['CNPJ'].apply(lambda x: validar_cnpj(x) if pd.notna(x) else False)


    # --- TESTE 2.3: Agregação e Estatísticas ---
    print(">>> Calculando Agregações e Estatísticas (Teste 2.3)...")

    # Tratamento de valores nulos
    df_consolidado['UF'] = df_consolidado['UF'].fillna('N/D')

    # Cálculo de soma
    df_agregado = df_consolidado.groupby(['RazaoSocial', 'UF', 'Ano'])['ValorDespesas'].sum().reset_index()

    # Cálculo de Média e Desvio Padrão 
    stats = df_consolidado.groupby(['RazaoSocial', 'UF'])['ValorDespesas'].agg(['mean', 'std']).reset_index()
    stats.rename(columns={'mean': 'Media_Trimestral', 'std': 'Desvio_Padrao'}, inplace=True)

    # Join final das estatisticas
    df_final_agregado = pd.merge(df_agregado, stats, on=['RazaoSocial', 'UF'], how='left')
    

    print(">>> Salvando arquivos CSV para importação no Banco...")

    # 1. Tabela Dimensão: Operadoras (Distinct para remover duplicatas geradas pelo merge)
    # Requisito 3.2: Normalização
    df_operadoras = df_consolidado[['REG_ANS', 'CNPJ', 'RazaoSocial', 'UF']].drop_duplicates(subset=['REG_ANS'])
    caminho_ops = DIRETORIO_SAIDA / "operadoras.csv"
    df_operadoras.to_csv(caminho_ops, sep=';', index=False, encoding='utf-8')

    # 2. Tabela Fato: Despesas (Apenas as chaves e valores)
    df_despesas = df_consolidado[['REG_ANS', 'Ano', 'Trimestre', 'ValorDespesas']]
    caminho_desp = DIRETORIO_SAIDA / "despesas.csv"
    df_despesas.to_csv(caminho_desp, sep=';', index=False, encoding='utf-8')

    # 3. Tabela Agregada (Solicitada no teste 2.3 e 3.2)
    caminho_agregado = DIRETORIO_SAIDA / "despesas_agregadas.csv"
    df_final_agregado.to_csv(caminho_agregado, sep=';', index=False, encoding='utf-8')

    print(f"\n[SUCESSO] Arquivos gerados em {DIRETORIO_SAIDA}:")
    print(f" - {caminho_ops}")
    print(f" - {caminho_desp}")
    print(f" - {caminho_agregado}")

if __name__ == "__main__":
    executar_pipeline_etl()