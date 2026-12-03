"""
ui.py - Pedacinhos de tela que todas as páginas usam.

  - iniciar_pagina(): configura a aba do navegador, garante que o banco existe
    e mostra a mensagem guardada da ação anterior (ex.: "Notebook cadastrado!").
  - sucesso_e_recarregar(): guarda uma mensagem de sucesso e recarrega a tela,
    para que as tabelas já apareçam atualizadas.
"""

import pandas as pd
import streamlit as st

import db
import regras


def iniciar_pagina(titulo, icone="💻"):
    st.set_page_config(page_title=f"{titulo} · Inventário de TI", page_icon=icone, layout="wide")
    # Se alguém abrir uma página direto (sem passar pela inicial), o banco é criado aqui
    db.criar_banco()
    st.title(f"{icone} {titulo}")
    # st.session_state guarda valores entre um recarregamento e outro da página
    mensagem = st.session_state.pop("mensagem_sucesso", None)
    if mensagem:
        st.success(mensagem)


def formulario(nome):
    """Cria um st.form que NÃO se apaga quando dá erro.

    Ele só volta vazio depois de um sucesso (veja sucesso_e_recarregar).
    Truque: o nome real do formulário leva um número; trocar o número
    faz o Streamlit desenhar um formulário novo, com os campos limpos.
    """
    numero = st.session_state.get(f"_formulario_{nome}", 0)
    return st.form(f"{nome}_{numero}")


def abas(nomes, chave):
    """Abas que lembram qual estava aberta quando a página recarrega."""
    return st.tabs(nomes, key=chave, on_change="rerun")


def sucesso_e_recarregar(mensagem, limpar=None):
    """Guarda a mensagem de sucesso e recarrega a página.

    limpar: nome do formulario() que deve voltar vazio.
    """
    st.session_state["mensagem_sucesso"] = mensagem
    if limpar:
        contador = f"_formulario_{limpar}"
        st.session_state[contador] = st.session_state.get(contador, 0) + 1
    st.rerun()


def texto(valor):
    """Mostra '—' no lugar de valores vazios."""
    return valor if valor not in (None, "") else "—"


def data_br(data_iso):
    """'2026-12-03' -> '03/12/2026' (vazio vira '—').

    Dentro de tabelas do pandas, um valor vazio vira NaN ("não é número"),
    por isso o pd.isna.
    """
    if data_iso is None or pd.isna(data_iso) or data_iso == "":
        return "—"
    ano, mes, dia = str(data_iso)[:10].split("-")
    return f"{dia}/{mes}/{ano}"


def situacao_eth(notebook):
    """Compara o usuário visto na ETH com o responsável cadastrado."""
    confere = regras.eth_confere(notebook["eth_usuario"], notebook["pessoa_nome"],
                                 notebook["pessoa_email"])
    if confere is None:
        return "—"
    return "✅ Confere" if confere else "⚠️ Diferente do responsável"


def rotulo_notebook(notebook):
    """Texto usado nas caixas de seleção: 'PAT-001 · Dell 5420 (Disponível)'."""
    modelo = f" · {notebook['modelo']}" if notebook.get("modelo") else ""
    return f"{notebook['patrimonio']}{modelo} ({notebook['status']})"


def rotulo_periferico(item):
    """Texto usado nas caixas de seleção: 'Fone · Logitech H151 — Reposição (3 na caixa)'."""
    return f"{item['tipo']} · {item['modelo']} — {item['caixa']} ({item['quantidade']} na caixa)"


def rotulo_pessoa(pessoa):
    """Texto usado nas caixas de seleção: 'Maria Silva <maria@empresa.com>'."""
    return f"{pessoa['nome']} <{pessoa['email']}>"
