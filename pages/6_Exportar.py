"""
pages/6_Exportar.py - Baixar todos os dados em CSV.

Os arquivos saem com ";" como separador e codificação "UTF-8 com BOM",
que é o formato que o Excel em português abre direto, com acentos certos.

⚠️ Os CSVs têm nomes e e-mails de funcionários: não envie para fora da empresa
nem coloque no git (o .gitignore já bloqueia *.csv e *.zip nesta pasta).
"""

import csv
import io
import zipfile
from datetime import datetime

import streamlit as st

import regras
import ui

ui.iniciar_pagina("Exportar", "📤")

st.write("Baixe os dados em CSV para abrir no Excel ou guardar como backup.")
st.warning("Os arquivos têm nomes e e-mails de funcionários. Guarde em local seguro.", icon="🔒")

NOMES_BONITOS = {
    "pessoas": "Pessoas",
    "notebooks": "Notebooks",
    "historico_notebooks": "Histórico dos notebooks",
    "perifericos": "Estoque de periféricos",
    "movimentacoes": "Movimentações de periféricos",
}


def gerar_csv(colunas, linhas):
    """Transforma colunas + linhas em um CSV (bytes) que o Excel abre certinho."""
    texto = io.StringIO()
    escritor = csv.writer(texto, delimiter=";")
    escritor.writerow(colunas)
    escritor.writerows(linhas)
    # "utf-8-sig" coloca o BOM no começo: é o que faz o Excel reconhecer os acentos
    return texto.getvalue().encode("utf-8-sig")


dados = regras.dados_para_exportar()
carimbo = datetime.now().strftime("%Y-%m-%d_%H%M")  # vai no nome do arquivo

# Tudo de uma vez, num .zip
arquivo_zip = io.BytesIO()
with zipfile.ZipFile(arquivo_zip, "w", zipfile.ZIP_DEFLATED) as zip_:
    for nome, (colunas, linhas) in dados.items():
        zip_.writestr(f"{nome}.csv", gerar_csv(colunas, linhas))
st.download_button("⬇️ Baixar tudo (.zip)", arquivo_zip.getvalue(),
                   file_name=f"inventario_{carimbo}.zip", mime="application/zip", type="primary")

st.divider()
st.write("Ou cada tabela separada:")
for nome, (colunas, linhas) in dados.items():
    coluna_nome, coluna_botao = st.columns([3, 1])
    coluna_nome.write(f"**{NOMES_BONITOS[nome]}**: {len(linhas)} linha(s)")
    coluna_botao.download_button("⬇️ CSV", gerar_csv(colunas, linhas), key=f"baixar_{nome}",
                                 file_name=f"{nome}_{carimbo}.csv", mime="text/csv")
