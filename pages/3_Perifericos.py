"""
pages/3_Perifericos.py - Estoque das caixas e o que foi entregue para cada pessoa.

  - Estoque das duas caixas (Onboarding e Reposição), com aviso de abaixo do mínimo
  - Montar kit de onboarding (combo escolhido na hora + suporte + fone)
  - Entregar item avulso (baixa do estoque)
  - Devolver item (volta para uma caixa ou vai para descarte)
  - Ajustar estoque depois de contar a caixa, e mudar o mínimo
  - Cadastrar item novo
  - Ver as últimas movimentações
"""

import pandas as pd
import streamlit as st

import db
import regras
import ui

ui.iniciar_pagina("Periféricos", "🎧")

# ---------------------------------------------------------------- Estoque
itens = regras.listar_perifericos()
por_id = {i["id"]: i for i in itens}

colunas = st.columns(len(db.CAIXAS))
for coluna, caixa in zip(colunas, db.CAIXAS):
    with coluna:
        st.subheader(f"📦 Caixa {caixa}")
        da_caixa = [i for i in itens if i["caixa"] == caixa]
        if not da_caixa:
            st.info("Nenhum item nesta caixa.")
            continue
        tabela = pd.DataFrame(da_caixa)
        tabela["situacao"] = tabela["abaixo_minimo"].map({1: "⚠️ Abaixo do mínimo", 0: "OK"})
        tabela = tabela[["tipo", "modelo", "quantidade", "quantidade_minima", "situacao"]]
        tabela.columns = ["Tipo", "Modelo", "Quantidade", "Mínimo", "Situação"]
        st.dataframe(tabela, hide_index=True)

st.divider()
aba_kit, aba_entregar, aba_devolver, aba_ajustar, aba_novo, aba_movimentacoes = ui.abas([
    "🎁 Montar kit", "📤 Entregar", "📥 Devolver", "🔢 Ajustar estoque",
    "➕ Novo item", "📜 Movimentações",
], "abas_perifericos")

ativos = regras.listar_pessoas(status="Ativo")
pessoas_ativas = {p["id"]: p for p in ativos}

# ---------------------------------------------------------------- Montar kit
with aba_kit:
    combos = [i for i in itens if i["caixa"] == "Onboarding" and i["tipo"] == db.TIPO_COMBO]
    if not ativos:
        st.info("Cadastre pessoas ativas na tela Pessoas primeiro.")
    elif not combos:
        st.info(f"Não há nenhum '{db.TIPO_COMBO}' cadastrado na caixa Onboarding.")
    else:
        st.write("Baixa 1 de cada item marcado da caixa **Onboarding**.")
        with ui.formulario("form_kit"):
            pessoa_id = st.selectbox("Pessoa", list(pessoas_ativas),
                                     format_func=lambda i: ui.rotulo_pessoa(pessoas_ativas[i]))
            estoque_combo = {c["modelo"]: c["quantidade"] for c in combos}
            modelos = list(estoque_combo)
            # Já vem marcado o combo com mais unidades na caixa
            mais_estoque = max(modelos, key=lambda m: estoque_combo[m])
            modelo_combo = st.radio("Combo teclado+mouse", modelos, horizontal=True,
                                    index=modelos.index(mais_estoque),
                                    format_func=lambda m: f"{m} ({estoque_combo[m]} na caixa)")

            # Uma caixinha para cada item fixo do kit (suporte, fone), já marcada
            estoque_onboarding = {(i["tipo"], i["modelo"]): i["quantidade"]
                                  for i in itens if i["caixa"] == "Onboarding"}
            st.write("Também vai no kit:")
            itens_fixos = []
            for tipo, modelo in db.KIT_ITENS_FIXOS:
                na_caixa = estoque_onboarding.get((tipo, modelo), 0)
                if st.checkbox(f"{tipo} {modelo} ({na_caixa} na caixa)", value=True):
                    itens_fixos.append((tipo, modelo))

            chamado = st.text_input("Chamado do Jira (opcional)", placeholder="SDAT-123")
            observacao = st.text_input("Observação")
            if st.form_submit_button("Montar kit", type="primary"):
                try:
                    regras.montar_kit(pessoa_id, modelo_combo, itens_fixos, chamado, observacao)
                    ui.sucesso_e_recarregar(
                        f"Kit entregue para {pessoas_ativas[pessoa_id]['nome']}!", limpar="form_kit")
                except regras.ErroRegra as erro:
                    st.error(str(erro))

# ---------------------------------------------------------------- Entregar
with aba_entregar:
    if not ativos:
        st.info("Cadastre pessoas ativas na tela Pessoas primeiro.")
    else:
        with ui.formulario("form_entregar"):
            pessoa_id = st.selectbox("Pessoa", list(pessoas_ativas),
                                     format_func=lambda i: ui.rotulo_pessoa(pessoas_ativas[i]))
            # Coloca a caixa Reposição primeiro, que é a mais usada para entregas avulsas
            opcoes = sorted(por_id, key=lambda i: (por_id[i]["caixa"] != "Reposição",))
            periferico_id = st.selectbox("Item", opcoes,
                                         format_func=lambda i: ui.rotulo_periferico(por_id[i]))
            quantidade = st.number_input("Quantidade", min_value=1, value=1, step=1)
            chamado = st.text_input("Chamado do Jira (opcional)", placeholder="SDAT-123")
            observacao = st.text_input("Observação (ex.: fone quebrou)")
            if st.form_submit_button("Entregar", type="primary"):
                try:
                    regras.entregar_periferico(periferico_id, pessoa_id, quantidade,
                                               chamado, observacao)
                    ui.sucesso_e_recarregar(
                        f"Entregue para {pessoas_ativas[pessoa_id]['nome']}!", limpar="form_entregar")
                except regras.ErroRegra as erro:
                    st.error(str(erro))

# ---------------------------------------------------------------- Devolver
with aba_devolver:
    # Aqui entram também pessoas desligadas: elas são justamente quem mais devolve
    todas = {p["id"]: p for p in regras.listar_pessoas()}
    if not todas:
        st.info("Nenhuma pessoa cadastrada.")
    else:
        # Sem st.form aqui: a lista de itens muda conforme a pessoa escolhida
        pessoa_id = st.selectbox(
            "Pessoa", list(todas), key="devolver_pessoa",
            format_func=lambda i: ui.rotulo_pessoa(todas[i])
            + (" (desligado)" if todas[i]["status"] == "Desligado" else ""),
        )
        tem = regras.itens_da_pessoa(pessoa_id)
        if not tem:
            st.info("Esta pessoa não tem nenhum periférico registrado.")
        else:
            # As chaves (key) incluem pessoa/item para os campos reiniciarem quando eles mudam
            indice = st.selectbox(
                "Item", range(len(tem)), key=f"devolver_item_{pessoa_id}",
                format_func=lambda i: f"{tem[i]['tipo']} · {tem[i]['modelo']} (tem {tem[i]['quantidade']})",
            )
            item = tem[indice]
            sufixo = f"{pessoa_id}_{item['tipo']}_{item['modelo']}_{item['quantidade']}"
            quantidade = st.number_input("Quantidade", min_value=1, max_value=item["quantidade"],
                                         value=1, step=1, key=f"devolver_qtd_{sufixo}")
            destino = st.radio("Vai para", ["Reposição", "Onboarding", "Descarte"], horizontal=True,
                               key=f"devolver_destino_{sufixo}",
                               help="Descarte = item estragado; não volta para o estoque.")
            chamado = st.text_input("Chamado do Jira (opcional)", placeholder="SDAT-123",
                                    key=f"devolver_chamado_{sufixo}")
            observacao = st.text_input("Observação", key=f"devolver_obs_{sufixo}")
            if st.button("Registrar devolução", type="primary"):
                try:
                    regras.devolver_periferico(pessoa_id, item["tipo"], item["modelo"],
                                               quantidade, destino, chamado, observacao)
                    ui.sucesso_e_recarregar(
                        "Devolução registrada" + (" (descartado)." if destino == "Descarte"
                                                  else f" na caixa {destino}."))
                except regras.ErroRegra as erro:
                    st.error(str(erro))

# ---------------------------------------------------------------- Ajustar estoque
with aba_ajustar:
    st.caption("Use depois de contar a caixa. A diferença fica registrada nas movimentações.")
    periferico_id = st.selectbox("Item", list(por_id), key="ajustar_item",
                                 format_func=lambda i: ui.rotulo_periferico(por_id[i]))
    item = por_id[periferico_id]
    with st.form(f"form_ajustar_{periferico_id}"):
        coluna1, coluna2 = st.columns(2)
        nova_quantidade = coluna1.number_input("Quantidade na caixa", min_value=0,
                                               value=item["quantidade"], step=1)
        minimo = coluna2.number_input("Quantidade mínima", min_value=0,
                                      value=item["quantidade_minima"], step=1,
                                      help="Abaixo disso o item aparece nos alertas.")
        observacao = st.text_input("Observação (ex.: compra chegou, contagem mensal)")
        if st.form_submit_button("Salvar", type="primary"):
            try:
                regras.ajustar_estoque(periferico_id, nova_quantidade, minimo, observacao)
                ui.sucesso_e_recarregar("Estoque atualizado!")
            except regras.ErroRegra as erro:
                st.error(str(erro))

# ---------------------------------------------------------------- Novo item
with aba_novo:
    with ui.formulario("form_novo_item"):
        coluna1, coluna2 = st.columns(2)
        tipo = coluna1.text_input("Tipo *", placeholder="ex.: Mouse, Headset, Adaptador HDMI")
        modelo = coluna2.text_input("Modelo *")
        caixa = coluna1.selectbox("Caixa", db.CAIXAS)
        minimo = coluna2.number_input("Quantidade mínima", min_value=0, value=0, step=1)
        st.caption("O item começa com quantidade 0. Depois use 'Ajustar estoque'. "
                   f"Um item com tipo '{db.TIPO_COMBO}' na caixa Onboarding "
                   "aparece como opção de combo no kit.")
        if st.form_submit_button("Cadastrar", type="primary"):
            try:
                regras.cadastrar_periferico(tipo, modelo, caixa, minimo)
                ui.sucesso_e_recarregar(f"{tipo.strip()} {modelo.strip()} cadastrado na caixa {caixa}!",
                                        limpar="form_novo_item")
            except regras.ErroRegra as erro:
                st.error(str(erro))

# ---------------------------------------------------------------- Movimentações
with aba_movimentacoes:
    movimentacoes = regras.listar_movimentacoes()
    if not movimentacoes:
        st.info("Nenhuma movimentação ainda.")
    else:
        tabela = pd.DataFrame(movimentacoes)
        tabela.columns = ["Data/hora", "Tipo", "Item", "Modelo", "Caixa", "Qtd.",
                          "Pessoa", "Jira", "Observação"]
        st.dataframe(tabela, hide_index=True)
        st.caption("Mostrando as 200 mais recentes. A exportação CSV (Etapa 5) terá todas.")
