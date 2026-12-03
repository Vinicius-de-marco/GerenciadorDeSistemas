"""
pages/2_Pessoas.py - Cadastro de pessoas (funcionários).

Aqui você cadastra quem pode receber notebooks e periféricos,
edita os dados e marca quem foi desligado.
Pessoas nunca são apagadas, para não perder o histórico do que receberam.
"""

import pandas as pd
import streamlit as st

import db
import regras
import ui

ui.iniciar_pagina("Pessoas", "👥")

# ---------------------------------------------------------------- Lista
coluna_busca, coluna_status = st.columns([3, 1])
busca = coluna_busca.text_input("Buscar por nome, e-mail ou área")
filtro_status = coluna_status.selectbox("Status", ["Todos"] + db.STATUS_PESSOA)

pessoas = regras.listar_pessoas(busca, None if filtro_status == "Todos" else filtro_status)

if pessoas:
    tabela = pd.DataFrame(pessoas).drop(columns=["id"])
    tabela.columns = ["Nome", "E-mail", "Área", "Status", "Notebooks"]
    st.dataframe(tabela, hide_index=True)
else:
    st.info("Nenhuma pessoa encontrada.")

st.divider()
aba_cadastrar, aba_editar = ui.abas(["➕ Cadastrar", "✏️ Editar / desligar"], "abas_pessoas")

# ---------------------------------------------------------------- Cadastrar
with aba_cadastrar:
    # Se der erro, o que foi digitado continua; só limpa depois de cadastrar
    with ui.formulario("form_cadastrar_pessoa"):
        nome = st.text_input("Nome *")
        email = st.text_input("E-mail *")
        area = st.text_input("Área")
        if st.form_submit_button("Cadastrar", type="primary"):
            try:
                regras.cadastrar_pessoa(nome, email, area)
                ui.sucesso_e_recarregar(f"{nome.strip()} cadastrado(a)!", limpar="form_cadastrar_pessoa")
            except regras.ErroRegra as erro:
                st.error(str(erro))

# ---------------------------------------------------------------- Editar
with aba_editar:
    todas = regras.listar_pessoas()  # a lista de edição ignora os filtros de cima
    if not todas:
        st.info("Cadastre uma pessoa primeiro.")
    else:
        por_id = {p["id"]: p for p in todas}
        pessoa_id = st.selectbox("Pessoa", list(por_id),
                                 format_func=lambda i: ui.rotulo_pessoa(por_id[i]))
        pessoa = por_id[pessoa_id]

        if pessoa["status"] == "Desligado" and pessoa["notebooks"]:
            st.warning(f"Pessoa desligada que ainda tem {pessoa['notebooks']} notebook(s). "
                       "Registre a devolução na tela Notebooks.")

        # O nome do formulário inclui o id para os campos trocarem quando muda a pessoa
        with st.form(f"form_editar_pessoa_{pessoa_id}"):
            nome = st.text_input("Nome *", pessoa["nome"])
            email = st.text_input("E-mail *", pessoa["email"])
            area = st.text_input("Área", pessoa["area"] or "")
            status = st.radio("Status", db.STATUS_PESSOA, horizontal=True,
                              index=db.STATUS_PESSOA.index(pessoa["status"]))
            if st.form_submit_button("Salvar", type="primary"):
                try:
                    regras.editar_pessoa(pessoa_id, nome, email, area, status)
                    mensagem = "Dados salvos!"
                    if status == "Desligado" and pessoa["notebooks"]:
                        mensagem += (f" Atenção: esta pessoa ainda tem {pessoa['notebooks']} "
                                     "notebook(s); registre a devolução na tela Notebooks.")
                    ui.sucesso_e_recarregar(mensagem)
                except regras.ErroRegra as erro:
                    st.error(str(erro))
