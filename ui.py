"""
ui.py - Pedacinhos de tela que todas as páginas usam.

  - iniciar_pagina(): configura a aba do navegador, garante que o banco existe
    e mostra a mensagem guardada da ação anterior (ex.: "Notebook cadastrado!").
  - sucesso_e_recarregar(): guarda uma mensagem de sucesso e recarrega a tela,
    para que as tabelas já apareçam atualizadas.
"""

import streamlit as st

import db


def iniciar_pagina(titulo, icone="💻"):
    st.set_page_config(page_title=f"{titulo} · Inventário de TI", page_icon=icone, layout="wide")
    # Se alguém abrir uma página direto (sem passar pela inicial), o banco é criado aqui
    db.criar_banco()
    st.title(f"{icone} {titulo}")
    # st.session_state guarda valores entre um recarregamento e outro da página
    mensagem = st.session_state.pop("mensagem_sucesso", None)
    if mensagem:
        st.success(mensagem)


def sucesso_e_recarregar(mensagem):
    st.session_state["mensagem_sucesso"] = mensagem
    st.rerun()


def texto(valor):
    """Mostra '—' no lugar de valores vazios."""
    return valor if valor not in (None, "") else "—"


def rotulo_notebook(notebook):
    """Texto usado nas caixas de seleção: 'PAT-001 · Dell 5420 (Disponível)'."""
    modelo = f" · {notebook['modelo']}" if notebook.get("modelo") else ""
    return f"{notebook['patrimonio']}{modelo} ({notebook['status']})"


def rotulo_pessoa(pessoa):
    """Texto usado nas caixas de seleção: 'Maria Silva <maria@empresa.com>'."""
    return f"{pessoa['nome']} <{pessoa['email']}>"
