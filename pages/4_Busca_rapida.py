"""
pages/4_Busca_rapida.py - Respostas rápidas para as perguntas do dia a dia:

  - "Com quem está o notebook X?"  (busca por patrimônio, serial ou modelo)
  - "O que a pessoa Y tem?"        (notebooks + periféricos + últimas movimentações)
"""

import pandas as pd
import streamlit as st

import regras
import ui

ui.iniciar_pagina("Busca rápida", "🔎")

aba_notebook, aba_pessoa = ui.abas(
    ["💻 Com quem está o notebook?", "👤 O que a pessoa tem?"], "abas_busca"
)

# ---------------------------------------------------------------- Notebook
with aba_notebook:
    texto = st.text_input("Patrimônio, serial ou modelo", key="busca_notebook",
                          placeholder="ex.: PAT-001")
    if texto.strip():
        # listar_notebooks também procura pelo nome da pessoa; aqui queremos só o notebook
        busca = texto.strip().lower()
        achados = [n for n in regras.listar_notebooks(texto)
                   if busca in " ".join(str(n[c] or "") for c in ("patrimonio", "serial", "modelo")).lower()]
        if not achados:
            st.warning("Nenhum notebook encontrado.")
        elif len(achados) > 10:
            st.info(f"{len(achados)} notebooks encontrados. Digite mais para filtrar.")
            tabela = pd.DataFrame(achados)[["patrimonio", "modelo", "status", "pessoa_nome"]]
            tabela.columns = ["Patrimônio", "Modelo", "Status", "Responsável"]
            st.dataframe(tabela, hide_index=True)
        else:
            for n in achados:
                with st.container(border=True):
                    st.markdown(f"### {n['patrimonio']}  ·  {ui.texto(n['modelo'])}")
                    coluna1, coluna2, coluna3 = st.columns(3)
                    coluna1.metric("Status", n["status"])
                    if n["pessoa_nome"]:
                        coluna2.markdown(f"**Responsável**  \n{n['pessoa_nome']}  \n"
                                         f"{n['pessoa_email']}  \n{ui.texto(n['pessoa_area'])}")
                    else:
                        coluna2.markdown("**Responsável**  \n— (no armário)")
                    coluna3.markdown(f"**ETH**  \nUsuário: {ui.texto(n['eth_usuario'])}  \n"
                                     f"Conferido em: {ui.data_br(n['eth_data_conferencia'])}  \n"
                                     f"{ui.situacao_eth(n)}")
                    if n["serial"] or n["observacoes"]:
                        st.caption(f"Serial: {ui.texto(n['serial'])}  ·  "
                                   f"Observações: {ui.texto(n['observacoes'])}")

# ---------------------------------------------------------------- Pessoa
with aba_pessoa:
    texto = st.text_input("Nome, e-mail ou área", key="busca_pessoa", placeholder="ex.: maria")
    if texto.strip():
        achadas = regras.listar_pessoas(texto)
        if not achadas:
            st.warning("Nenhuma pessoa encontrada.")
        else:
            por_id = {p["id"]: p for p in achadas}
            if len(achadas) == 1:
                pessoa_id = achadas[0]["id"]
            else:
                pessoa_id = st.selectbox(f"{len(achadas)} pessoas encontradas", list(por_id),
                                         format_func=lambda i: ui.rotulo_pessoa(por_id[i]))
            pessoa = por_id[pessoa_id]

            st.markdown(f"### {pessoa['nome']}")
            st.write(f"{pessoa['email']}  ·  {ui.texto(pessoa['area'])}  ·  **{pessoa['status']}**")

            notebooks = regras.listar_notebooks(pessoa_id=pessoa_id)
            itens = regras.itens_da_pessoa(pessoa_id)
            if pessoa["status"] == "Desligado" and (notebooks or itens):
                st.warning("Pessoa desligada que ainda tem equipamentos. Registre as devoluções.")

            st.subheader("💻 Notebooks")
            if notebooks:
                tabela = pd.DataFrame(notebooks)
                tabela["eth"] = [ui.situacao_eth(n) for n in notebooks]
                tabela["conferido"] = tabela["eth_data_conferencia"].map(ui.data_br)
                tabela = tabela[["patrimonio", "modelo", "serial", "eth_usuario", "conferido", "eth"]]
                tabela.columns = ["Patrimônio", "Modelo", "Serial", "Usuário na ETH",
                                  "Conferido em", "ETH"]
                st.dataframe(tabela, hide_index=True)
            else:
                st.write("Nenhum notebook.")

            st.subheader("🎧 Periféricos")
            if itens:
                tabela = pd.DataFrame(itens)
                tabela.columns = ["Tipo", "Modelo", "Quantidade"]
                st.dataframe(tabela, hide_index=True)
            else:
                st.write("Nenhum periférico.")

            movimentacoes = regras.listar_movimentacoes(pessoa_id, limite=20)
            if movimentacoes:
                with st.expander("Últimas movimentações de periféricos"):
                    tabela = pd.DataFrame(movimentacoes).drop(columns=["pessoa"])
                    tabela.columns = ["Data/hora", "Tipo", "Item", "Modelo", "Caixa",
                                      "Qtd.", "Jira", "Observação"]
                    st.dataframe(tabela, hide_index=True)
