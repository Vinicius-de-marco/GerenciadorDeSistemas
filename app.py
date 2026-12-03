"""
app.py - Página inicial do app. É o arquivo que você roda:

    streamlit run app.py

Mostra:
  - cards com quantos notebooks estão Disponíveis / Em uso / Manutenção / Doação;
  - alertas do que precisa de atenção (periféricos abaixo do mínimo,
    desligados com equipamento, ETH diferente, notebooks sem conferência).

As outras telas ficam na pasta pages/ e aparecem sozinhas no menu lateral.
"""

import pandas as pd
import streamlit as st

import regras
import ui

ui.iniciar_pagina("Inventário de TI", "💻")

# ---------------------------------------------------------------- Cards
contagem = regras.contagem_por_status()
cards = [("🟢 Disponíveis", "Disponível"), ("👤 Em uso", "Em uso"),
         ("🔧 Manutenção", "Manutenção"), ("🎁 Doação", "Doação")]
for coluna, (titulo, status) in zip(st.columns(len(cards)), cards):
    with coluna.container(border=True):
        st.metric(titulo, contagem[status])
st.caption(f"Baixados (fora do inventário): {contagem['Baixado']}  ·  "
           "Detalhes na tela Notebooks.")

# ---------------------------------------------------------------- Alertas
st.subheader("⚠️ Alertas")
avisos = regras.alertas()
total = sum(len(lista) for lista in avisos.values())
if total == 0:
    st.success("Nada precisa de atenção agora. 🎉")

if avisos["perifericos_abaixo_minimo"]:
    with st.container(border=True):
        st.markdown(f"**🎧 Periféricos abaixo do mínimo ({len(avisos['perifericos_abaixo_minimo'])})**")
        tabela = pd.DataFrame(avisos["perifericos_abaixo_minimo"])
        tabela["faltam"] = tabela["quantidade_minima"] - tabela["quantidade"]
        tabela = tabela[["caixa", "tipo", "modelo", "quantidade", "quantidade_minima", "faltam"]]
        tabela.columns = ["Caixa", "Tipo", "Modelo", "Na caixa", "Mínimo", "Faltam"]
        st.dataframe(tabela, hide_index=True)

if avisos["desligados_com_equipamento"]:
    with st.container(border=True):
        st.markdown(f"**🚪 Pessoas desligadas que ainda têm equipamento "
                    f"({len(avisos['desligados_com_equipamento'])})**")
        for pessoa in avisos["desligados_com_equipamento"]:
            coisas = pessoa["notebooks"] + pessoa["itens"]
            st.write(f"- **{pessoa['nome']}** ({pessoa['email']}): {', '.join(coisas)}")
        st.caption("Registre as devoluções nas telas Notebooks e Periféricos.")

if avisos["eth_diferente"]:
    with st.container(border=True):
        st.markdown(f"**🖥️ Usuário na ETH diferente do responsável ({len(avisos['eth_diferente'])})**")
        tabela = pd.DataFrame(avisos["eth_diferente"])
        tabela["conferido"] = tabela["eth_data_conferencia"].map(ui.data_br)
        tabela = tabela[["patrimonio", "modelo", "pessoa_nome", "eth_usuario", "conferido"]]
        tabela.columns = ["Patrimônio", "Modelo", "Responsável no app", "Usuário na ETH", "Conferido em"]
        st.dataframe(tabela, hide_index=True)
        st.caption("Confira quem está com o notebook e corrija na tela Notebooks "
                   "(devolver e atribuir para a pessoa certa).")

if avisos["sem_conferencia"]:
    with st.container(border=True):
        st.markdown(f"**📅 Notebooks em uso sem conferência na ETH há mais de "
                    f"{regras.DIAS_SEM_CONFERENCIA} dias ({len(avisos['sem_conferencia'])})**")
        tabela = pd.DataFrame(avisos["sem_conferencia"])
        tabela["conferido"] = tabela["eth_data_conferencia"].map(ui.data_br)
        tabela["dias"] = tabela["dias"].map(lambda d: "nunca conferido" if pd.isna(d) else f"{int(d)} dias")
        tabela = tabela[["patrimonio", "modelo", "pessoa_nome", "conferido", "dias"]]
        tabela.columns = ["Patrimônio", "Modelo", "Responsável", "Última conferência", "Há quanto tempo"]
        st.dataframe(tabela, hide_index=True)
        st.caption("Atualize na tela Conferência ETH.")
