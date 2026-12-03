"""
app.py - Página inicial do app. É o arquivo que você roda:

    streamlit run app.py

Nesta etapa ela só cria o banco e confirma que está tudo funcionando.
Os cards e alertas entram na Etapa 5.
As outras telas ficam na pasta pages/ e aparecem sozinhas no menu lateral.
"""

import streamlit as st

import db

# Configuração da aba do navegador (tem que ser o primeiro comando do Streamlit)
st.set_page_config(page_title="Inventário de TI", page_icon="💻", layout="wide")

# Garante que o banco e as tabelas existem
db.criar_banco()

st.title("💻 Inventário de TI")
st.write("Controle de notebooks do armário e periféricos das caixas.")

# Teste rápido: conta quantos periféricos iniciais foram criados
with db.transacao() as conexao:
    total = conexao.execute("SELECT COUNT(*) FROM perifericos").fetchone()[0]

st.success(f"Banco pronto em `{db.CAMINHO_BANCO.name}`, com {total} periféricos cadastrados.")
