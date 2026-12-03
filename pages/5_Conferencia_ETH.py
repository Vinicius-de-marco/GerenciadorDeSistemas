"""
pages/5_Conferencia_ETH.py - Atualizar de uma vez o que você viu na plataforma ETH.

Como usar:
  1. Abra a ETH ao lado.
  2. Na tabela daqui, digite na coluna "Usuário na ETH" quem está logado
     em cada notebook (ou só marque "Conferido" se não mudou nada).
  3. Clique em "Salvar conferência".

Cada linha alterada ou marcada recebe a data de hoje e ganha uma linha no histórico.
"""

from datetime import date

import pandas as pd
import streamlit as st

import db
import regras
import ui

ui.iniciar_pagina("Conferência ETH", "🖥️")

filtro_status = st.multiselect("Mostrar notebooks com status", db.STATUS_NOTEBOOK,
                               default=["Em uso"])
notebooks = regras.listar_notebooks(status=filtro_status or None)

if not notebooks:
    st.info("Nenhum notebook com esses status.")
    st.stop()

# Monta a tabela que vai aparecer para edição
hoje = date.today().isoformat()
original = pd.DataFrame({
    "id": [n["id"] for n in notebooks],
    "patrimonio": [n["patrimonio"] for n in notebooks],
    "modelo": [n["modelo"] or "" for n in notebooks],
    "responsavel": [n["pessoa_nome"] or "—" for n in notebooks],
    "eth_usuario": [n["eth_usuario"] or "" for n in notebooks],
    "ultima": [ui.data_br(n["eth_data_conferencia"]) for n in notebooks],
    "situacao": [ui.situacao_eth(n) for n in notebooks],
    "conferido": [False] * len(notebooks),
})

conferidos_hoje = sum(1 for n in notebooks if n["eth_data_conferencia"] == hoje)
st.caption(f"{conferidos_hoje} de {len(notebooks)} já conferidos hoje. "
           "A coluna Situação é atualizada depois de salvar.")

with ui.formulario("form_eth"):
    editado = st.data_editor(
        original,
        hide_index=True,
        num_rows="fixed",  # não deixa adicionar nem apagar linhas
        column_order=["patrimonio", "modelo", "responsavel", "eth_usuario",
                      "conferido", "ultima", "situacao"],
        # Só "Usuário na ETH" e "Conferido" podem ser editados
        disabled=["patrimonio", "modelo", "responsavel", "ultima", "situacao"],
        column_config={
            "patrimonio": "Patrimônio",
            "modelo": "Modelo",
            "responsavel": "Responsável",
            "eth_usuario": st.column_config.TextColumn(
                "Usuário na ETH ✏️", help="Quem está logado na ETH (e-mail, usuário ou nome)."),
            "conferido": st.column_config.CheckboxColumn(
                "Conferido ✏️", help="Marque se conferiu e o usuário não mudou."),
            "ultima": "Última conferência",
            "situacao": "Situação",
        },
    )
    marcar_todos = st.checkbox("Marcar TODOS os notebooks da tabela como conferidos hoje")

    if st.form_submit_button("Salvar conferência", type="primary"):
        # Compara o que foi editado com o original, linha por linha
        conferencias = []
        for antes, depois in zip(original.itertuples(), editado.itertuples()):
            # Célula apagada pode vir como None ou NaN: trata os dois como texto vazio
            usuario = "" if pd.isna(depois.eth_usuario) else str(depois.eth_usuario).strip()
            mudou_usuario = usuario != antes.eth_usuario
            if marcar_todos or depois.conferido or mudou_usuario:
                conferencias.append((antes.id, usuario))
        if not conferencias:
            st.warning("Nada para salvar: edite o usuário ou marque 'Conferido' em alguma linha.")
        else:
            try:
                total = regras.registrar_conferencia_eth(conferencias)
                ui.sucesso_e_recarregar(f"Conferência salva para {total} notebook(s)!",
                                        limpar="form_eth")
            except regras.ErroRegra as erro:
                st.error(str(erro))
