"""
pages/1_Notebooks.py - Tudo sobre os notebooks.

  - Lista com busca e filtro por status
  - Ações: atribuir para uma pessoa, devolver, mudar status
  - Cadastrar notebook novo
  - Editar dados (patrimônio, serial, modelo, observações)
  - Ver o histórico de mudanças

Toda mudança passa por regras.py, que grava o histórico automaticamente.
"""

import pandas as pd
import streamlit as st

import db
import regras
import ui

ui.iniciar_pagina("Notebooks", "💻")

# ---------------------------------------------------------------- Lista
coluna_busca, coluna_status = st.columns([2, 2])
busca = coluna_busca.text_input("Buscar por patrimônio, serial, modelo ou pessoa")
# Por padrão esconde os "Baixado" (saíram do inventário de vez)
filtro_status = coluna_status.multiselect(
    "Status", db.STATUS_NOTEBOOK,
    default=[s for s in db.STATUS_NOTEBOOK if s != "Baixado"],
    help="Baixado = saiu do inventário de vez (roubado, perdido, sem conserto, vendido). "
         "Fica escondido por padrão, mas o registro e o histórico continuam guardados.",
)

notebooks = regras.listar_notebooks(busca, filtro_status or None)

if notebooks:
    tabela = pd.DataFrame(notebooks)
    tabela["conferido"] = tabela["eth_data_conferencia"].map(ui.data_br)
    tabela["situacao_eth"] = [ui.situacao_eth(n) for n in notebooks]
    tabela = tabela[[
        "patrimonio", "serial", "modelo", "status",
        "pessoa_nome", "eth_usuario", "conferido", "situacao_eth", "observacoes",
    ]]
    tabela.columns = ["Patrimônio", "Serial", "Modelo", "Status", "Responsável",
                      "Usuário na ETH", "Conferido em", "ETH", "Observações"]
    st.dataframe(tabela, hide_index=True)
    st.caption(f"{len(notebooks)} notebook(s)")
else:
    st.info("Nenhum notebook encontrado.")

st.divider()
aba_acoes, aba_cadastrar, aba_editar, aba_historico = ui.abas(
    ["🔄 Atribuir / devolver / status", "➕ Cadastrar", "✏️ Editar", "📜 Histórico"],
    "abas_notebooks",
)

# Lista completa (sem filtros) para as caixas de seleção das abas
todos = regras.listar_notebooks()
por_id = {n["id"]: n for n in todos}


def escolher_notebook(chave):
    """Caixa de seleção de notebook. Cada aba usa uma 'chave' diferente."""
    return st.selectbox("Notebook", list(por_id), key=chave,
                        format_func=lambda i: ui.rotulo_notebook(por_id[i]))


# ---------------------------------------------------------------- Ações
with aba_acoes:
    if not todos:
        st.info("Cadastre um notebook primeiro.")
    else:
        notebook_id = escolher_notebook("acao_notebook")
        notebook = por_id[notebook_id]
        st.write(f"**Status:** {notebook['status']}  ·  "
                 f"**Responsável:** {ui.texto(notebook['pessoa_nome'])}")

        coluna_esquerda, coluna_direita = st.columns(2)

        # Atribuir (só para Disponível) ou devolver (só para Em uso)
        with coluna_esquerda:
            if notebook["status"] == "Disponível":
                ativos = regras.listar_pessoas(status="Ativo")
                if not ativos:
                    st.info("Cadastre pessoas ativas na tela Pessoas para poder atribuir.")
                else:
                    pessoas = {p["id"]: p for p in ativos}
                    with ui.formulario(f"form_atribuir_{notebook_id}"):
                        st.subheader("Atribuir para pessoa")
                        pessoa_id = st.selectbox("Pessoa", list(pessoas),
                                                 format_func=lambda i: ui.rotulo_pessoa(pessoas[i]))
                        observacao = st.text_input("Observação (ex.: chamado SDAT-123)")
                        if st.form_submit_button("Atribuir", type="primary"):
                            try:
                                regras.atribuir_notebook(notebook_id, pessoa_id, observacao)
                                ui.sucesso_e_recarregar(
                                    f"Notebook atribuído para {pessoas[pessoa_id]['nome']}!",
                                    limpar=f"form_atribuir_{notebook_id}")
                            except regras.ErroRegra as erro:
                                st.error(str(erro))

            elif notebook["status"] == "Em uso":
                with ui.formulario(f"form_devolver_{notebook_id}"):
                    st.subheader("Devolver")
                    st.caption("O notebook volta como Disponível. Se precisar de manutenção "
                               "ou doação, use 'Mudar status' depois.")
                    observacao = st.text_input("Observação")
                    if st.form_submit_button("Registrar devolução", type="primary"):
                        try:
                            regras.devolver_notebook(notebook_id, observacao)
                            ui.sucesso_e_recarregar("Devolução registrada: notebook Disponível.",
                                                    limpar=f"form_devolver_{notebook_id}")
                        except regras.ErroRegra as erro:
                            st.error(str(erro))
            else:
                st.info("Para atribuir a alguém, primeiro mude o status para Disponível.")

        # Mudar status (qualquer um menos "Em uso", que precisa de pessoa)
        with coluna_direita:
            opcoes = [s for s in db.STATUS_NOTEBOOK if s not in ("Em uso", notebook["status"])]
            with ui.formulario(f"form_status_{notebook_id}"):
                st.subheader("Mudar status")
                novo_status = st.selectbox(
                    "Novo status", opcoes,
                    help="Baixado = saiu do inventário de vez (roubado, perdido, "
                         "sem conserto, vendido).",
                )
                observacao = st.text_input("Observação (ex.: motivo da manutenção)")
                if notebook["status"] == "Em uso":
                    st.caption("⚠️ O responsável atual será retirado.")
                if st.form_submit_button("Mudar status"):
                    try:
                        regras.mudar_status(notebook_id, novo_status, observacao)
                        ui.sucesso_e_recarregar(f"Status alterado para {novo_status}.",
                                                limpar=f"form_status_{notebook_id}")
                    except regras.ErroRegra as erro:
                        st.error(str(erro))

# ---------------------------------------------------------------- Cadastrar
with aba_cadastrar:
    with ui.formulario("form_cadastrar_notebook"):
        coluna1, coluna2, coluna3 = st.columns(3)
        patrimonio = coluna1.text_input("Patrimônio *")
        serial = coluna2.text_input("Serial")
        modelo = coluna3.text_input("Modelo")
        status = st.selectbox("Status inicial", [s for s in db.STATUS_NOTEBOOK if s != "Em uso"])
        observacoes = st.text_area("Observações")
        st.caption("Para um notebook que já está com alguém: cadastre como Disponível "
                   "e depois use a aba 'Atribuir'.")
        if st.form_submit_button("Cadastrar", type="primary"):
            try:
                regras.cadastrar_notebook(patrimonio, serial, modelo, status, observacoes)
                ui.sucesso_e_recarregar(f"Notebook {patrimonio.strip()} cadastrado!",
                                        limpar="form_cadastrar_notebook")
            except regras.ErroRegra as erro:
                st.error(str(erro))

# ---------------------------------------------------------------- Editar
with aba_editar:
    if not todos:
        st.info("Cadastre um notebook primeiro.")
    else:
        notebook_id = escolher_notebook("editar_notebook")
        notebook = por_id[notebook_id]
        with st.form(f"form_editar_{notebook_id}"):
            coluna1, coluna2, coluna3 = st.columns(3)
            patrimonio = coluna1.text_input("Patrimônio *", notebook["patrimonio"])
            serial = coluna2.text_input("Serial", notebook["serial"] or "")
            modelo = coluna3.text_input("Modelo", notebook["modelo"] or "")
            observacoes = st.text_area("Observações", notebook["observacoes"] or "")
            if st.form_submit_button("Salvar", type="primary"):
                try:
                    regras.editar_notebook(notebook_id,
                                           patrimonio=patrimonio, serial=serial,
                                           modelo=modelo, observacoes=observacoes)
                    ui.sucesso_e_recarregar("Alterações salvas!")
                except regras.ErroRegra as erro:
                    st.error(str(erro))

# ---------------------------------------------------------------- Histórico
with aba_historico:
    if not todos:
        st.info("Cadastre um notebook primeiro.")
    else:
        notebook_id = escolher_notebook("historico_notebook")
        historico = regras.historico_do_notebook(notebook_id)
        tabela = pd.DataFrame(historico)
        tabela.columns = ["Data/hora", "O que mudou", "Antes", "Depois", "Observação"]
        st.dataframe(tabela, hide_index=True)
