"""
verificar.py - Testes automáticos das regras e das telas.

Rode com:
    python verificar.py

Usa um banco TEMPORÁRIO (apagado no final), então o seu inventario.db
nunca é tocado. Se aparecer "TUDO OK", as regras principais funcionam.
"""

import sys
import tempfile
from pathlib import Path

import db
import regras

# Garante que ✓ e ✗ aparecem certo no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8")

pasta_temporaria = tempfile.TemporaryDirectory()
# Aponta o app para um banco de teste antes de qualquer coisa
db.CAMINHO_BANCO = Path(pasta_temporaria.name) / "teste.db"
db.criar_banco()

total_testes = 0


def confere(condicao, descricao):
    """Mostra ✓ ou ✗ e para tudo se o teste falhar."""
    global total_testes
    total_testes += 1
    print(("  ✓ " if condicao else "  ✗ ") + descricao)
    if not condicao:
        raise SystemExit(f"\nFALHOU: {descricao}")


def deve_dar_erro(funcao, descricao, *args, **kwargs):
    """Confere que a função recusa a ação com ErroRegra."""
    try:
        funcao(*args, **kwargs)
    except regras.ErroRegra:
        confere(True, descricao)
        return
    confere(False, descricao)


def notebook(patrimonio):
    """Busca um notebook de teste pelo patrimônio."""
    return next(n for n in regras.listar_notebooks() if n["patrimonio"] == patrimonio)


# =============================================================================
print("\nPessoas")
regras.cadastrar_pessoa("Ana Teste", " ANA@exemplo.com ", "Financeiro")
regras.cadastrar_pessoa("Bruno Teste", "bruno@exemplo.com", "Vendas")
ana, bruno = regras.listar_pessoas()
confere(ana["email"] == "ana@exemplo.com", "e-mail é salvo sem espaços e em minúsculas")
deve_dar_erro(regras.cadastrar_pessoa, "não aceita e-mail repetido", "Outra", "ana@exemplo.com", "")
deve_dar_erro(regras.cadastrar_pessoa, "não aceita e-mail inválido", "Outra", "sem-arroba", "")
regras.editar_pessoa(bruno["id"], "Bruno Teste", "bruno@exemplo.com", "Vendas", "Desligado")

# =============================================================================
print("\nNotebooks")
regras.cadastrar_notebook("PAT-001", "SN1", "Dell 5420", "Disponível", "")
regras.cadastrar_notebook("PAT-002", "", "", "Disponível", "")
regras.cadastrar_notebook("PAT-003", "", "", "Manutenção", "")
confere(notebook("PAT-002")["serial"] is None, "campo opcional vazio vira NULL")
deve_dar_erro(regras.cadastrar_notebook, "não aceita patrimônio repetido",
              "PAT-001", "", "", "Disponível", "")
deve_dar_erro(regras.cadastrar_notebook, "não aceita patrimônio vazio",
              "  ", "", "", "Disponível", "")
deve_dar_erro(regras.cadastrar_notebook, "não cadastra direto como Em uso",
              "PAT-998", "", "", "Em uso", "")

pat1 = notebook("PAT-001")
regras.atribuir_notebook(pat1["id"], ana["id"], "SDAT-1")
pat1 = notebook("PAT-001")
confere(pat1["status"] == "Em uso" and pat1["pessoa_nome"] == "Ana Teste", "atribuir: Em uso com a Ana")
deve_dar_erro(regras.atribuir_notebook, "não atribui notebook que já está em uso", pat1["id"], ana["id"])
deve_dar_erro(regras.atribuir_notebook, "não atribui notebook em manutenção",
              notebook("PAT-003")["id"], ana["id"])
deve_dar_erro(regras.atribuir_notebook, "não atribui para pessoa desligada",
              notebook("PAT-002")["id"], bruno["id"])

regras.devolver_notebook(pat1["id"], "voltou do home office")
pat1 = notebook("PAT-001")
confere(pat1["status"] == "Disponível" and pat1["pessoa_nome"] is None,
        "devolver: sem responsável e Disponível")
deve_dar_erro(regras.devolver_notebook, "não devolve notebook que não está em uso", pat1["id"])

regras.mudar_status(pat1["id"], "Manutenção", "tela quebrada")
regras.mudar_status(pat1["id"], "Disponível")
regras.atribuir_notebook(pat1["id"], ana["id"])
regras.mudar_status(pat1["id"], "Doação")
confere(notebook("PAT-001")["pessoa_nome"] is None, "mudar status de Em uso retira o responsável")
deve_dar_erro(regras.mudar_status, "não muda para o mesmo status", pat1["id"], "Doação")
deve_dar_erro(regras.mudar_status, "não coloca Em uso sem pessoa", pat1["id"], "Em uso")

regras.editar_notebook(pat1["id"], modelo="Dell 5430", serial="SN1")
deve_dar_erro(regras.editar_notebook, "editar sem mudança avisa 'nada foi alterado'", pat1["id"], modelo="Dell 5430")
deve_dar_erro(regras.editar_notebook, "não deixa patrimônio vazio", pat1["id"], patrimonio=" ")

historico = regras.historico_do_notebook(pat1["id"])
campos = [h["campo"] for h in reversed(historico)]
confere(campos == ["cadastro", "status", "responsável", "responsável", "status", "status", "status",
                   "status", "responsável", "responsável", "status", "edição: modelo"],
        f"histórico completo e na ordem ({len(historico)} registros)")

try:
    with db.transacao() as conexao:
        conexao.execute("DELETE FROM historico_notebooks")
    apagou = True
except Exception:
    apagou = False
confere(not apagou, "o banco recusa apagar o histórico")

# =============================================================================
print("\nPeriféricos")


def item(tipo, modelo, caixa):
    """Busca um periférico de teste."""
    return next(i for i in regras.listar_perifericos()
                if (i["tipo"], i["modelo"], i["caixa"]) == (tipo, modelo, caixa))


confere(len(regras.listar_perifericos()) == 8, "8 itens iniciais (4 itens x 2 caixas)")

mk235 = item("Combo teclado+mouse", "Logitech MK235", "Onboarding")
suporte = item("Suporte de notebook", "Padrão", "Onboarding")
fone_onb = item("Fone", "Logitech H151", "Onboarding")
fone_rep = item("Fone", "Logitech H151", "Reposição")

regras.ajustar_estoque(mk235["id"], 2, 1, "compra chegou")
regras.ajustar_estoque(suporte["id"], 2, 1)
regras.ajustar_estoque(fone_rep["id"], 1, 2)
confere(item("Fone", "Logitech H151", "Reposição")["abaixo_minimo"] == 1, "fone da Reposição abaixo do mínimo")
deve_dar_erro(regras.ajustar_estoque, "ajuste sem mudança avisa", fone_rep["id"], 1, 2)
deve_dar_erro(regras.ajustar_estoque, "não aceita quantidade negativa", fone_rep["id"], -1, 2)

# Kit com fone faltando: nada pode ser baixado
deve_dar_erro(regras.montar_kit, "kit sem fone na caixa é recusado", ana["id"], "Logitech MK235")
confere(item("Combo teclado+mouse", "Logitech MK235", "Onboarding")["quantidade"] == 2
        and item("Suporte de notebook", "Padrão", "Onboarding")["quantidade"] == 2,
        "kit recusado não baixou nada (tudo ou nada)")

regras.ajustar_estoque(fone_onb["id"], 1, 0)
regras.montar_kit(ana["id"], "Logitech MK235", chamado_jira="sdat-10")
confere(item("Combo teclado+mouse", "Logitech MK235", "Onboarding")["quantidade"] == 1
        and item("Suporte de notebook", "Padrão", "Onboarding")["quantidade"] == 1
        and item("Fone", "Logitech H151", "Onboarding")["quantidade"] == 0,
        "kit baixou 1 combo, 1 suporte e 1 fone")
deve_dar_erro(regras.montar_kit, "kit com combo Lenovo sem estoque é recusado", ana["id"], "Lenovo Gen2")
deve_dar_erro(regras.montar_kit, "kit não vai para pessoa desligada", bruno["id"], "Logitech MK235")
deve_dar_erro(regras.montar_kit, "chamado Jira inválido é recusado", ana["id"], "Logitech MK235",
              chamado_jira="123")
confere(regras.listar_movimentacoes(ana["id"])[0]["chamado_jira"] == "SDAT-10",
        "chamado Jira salvo em maiúsculas")

# Kit sem suporte e sem fone (caixinhas desmarcadas): baixa só o combo
regras.montar_kit(ana["id"], "Logitech MK235", itens_fixos=[])
confere(item("Combo teclado+mouse", "Logitech MK235", "Onboarding")["quantidade"] == 0
        and item("Suporte de notebook", "Padrão", "Onboarding")["quantidade"] == 1,
        "kit com caixinhas desmarcadas baixa só o combo")
confere(regras.listar_movimentacoes(ana["id"])[0]["observacao"]
        == "Kit de onboarding (sem Suporte de notebook, Fone)",
        "observação diz o que ficou fora do kit")
try:
    regras.montar_kit(ana["id"], "Lenovo Gen2")
    mensagem = ""
except regras.ErroRegra as erro:
    mensagem = str(erro)
confere("escolha outro combo" in mensagem and "desmarque a caixinha" in mensagem,
        "mensagem do kit explica o que fazer")

deve_dar_erro(regras.entregar_periferico, "entrega maior que o estoque é recusada",
              fone_rep["id"], ana["id"], 2)
regras.entregar_periferico(fone_rep["id"], ana["id"], 1, "", "fone quebrou")
confere(item("Fone", "Logitech H151", "Reposição")["quantidade"] == 0, "entrega baixou o estoque")

tem = {(i["tipo"], i["modelo"]): i["quantidade"] for i in regras.itens_da_pessoa(ana["id"])}
confere(tem == {("Combo teclado+mouse", "Logitech MK235"): 2, ("Suporte de notebook", "Padrão"): 1,
                ("Fone", "Logitech H151"): 2}, "itens da Ana: 2 combos, 1 suporte e 2 fones")

regras.devolver_periferico(ana["id"], "Fone", "Logitech H151", 1, "Descarte", "", "quebrado")
confere(item("Fone", "Logitech H151", "Reposição")["quantidade"] == 0, "descarte não repõe o estoque")
regras.devolver_periferico(ana["id"], "Fone", "Logitech H151", 1, "Reposição")
confere(item("Fone", "Logitech H151", "Reposição")["quantidade"] == 1, "devolução na Reposição repõe o estoque")
deve_dar_erro(regras.devolver_periferico, "não devolve mais do que a pessoa tem",
              ana["id"], "Fone", "Logitech H151", 1, "Reposição")
tem = {(i["tipo"], i["modelo"]) for i in regras.itens_da_pessoa(ana["id"])}
confere(("Fone", "Logitech H151") not in tem, "fone sumiu dos itens da Ana")

regras.cadastrar_periferico("Mouse", "Logitech M90", "Reposição", 3)
deve_dar_erro(regras.cadastrar_periferico, "não cadastra item repetido na mesma caixa",
              "Mouse", "Logitech M90", "Reposição")

try:
    with db.transacao() as conexao:
        conexao.execute("DELETE FROM movimentacoes")
    apagou = True
except Exception:
    apagou = False
confere(not apagou, "o banco recusa apagar movimentações")

# =============================================================================
print("\nBusca rápida e conferência ETH")

confere(regras.eth_confere("ana@exemplo.com", "Ana Teste", "ana@exemplo.com") is True, "ETH: e-mail igual confere")
confere(regras.eth_confere("ANA", "Ana Teste", "ana@exemplo.com") is True, "ETH: usuário antes do @ confere")
confere(regras.eth_confere("empresa\\ana", "Ana Teste", "ana@exemplo.com") is True, "ETH: DOMINIO\\usuario confere")
confere(regras.eth_confere("ana teste", "Ana Teste", "ana@exemplo.com") is True, "ETH: nome confere")
confere(regras.eth_confere("bruno", "Ana Teste", "ana@exemplo.com") is False, "ETH: outra pessoa = diferente")
confere(regras.eth_confere("bruno", None, None) is False, "ETH: logado em notebook sem responsável = diferente")
confere(regras.eth_confere("  ", "Ana Teste", "ana@exemplo.com") is None, "ETH: vazio = nada para comparar")

pat2 = notebook("PAT-002")
regras.atribuir_notebook(pat2["id"], ana["id"])
confere([n["patrimonio"] for n in regras.listar_notebooks(pessoa_id=ana["id"])] == ["PAT-002"],
        "notebooks da Ana: só o PAT-002")

total = regras.registrar_conferencia_eth([(pat2["id"], " ana "), (notebook("PAT-003")["id"], "")],
                                         data="2026-12-01")
pat2 = notebook("PAT-002")
confere(total == 2 and pat2["eth_usuario"] == "ana" and pat2["eth_data_conferencia"] == "2026-12-01",
        "conferência grava usuário (sem espaços) e data")
confere(notebook("PAT-003")["eth_usuario"] is None, "conferência com usuário vazio grava 'ninguém'")
confere(regras.historico_do_notebook(pat2["id"])[0]["campo"] == "conferência ETH",
        "conferência entra no histórico")

# =============================================================================
print("\nPágina inicial e exportação")
from datetime import date  # noqa: E402

contagem = regras.contagem_por_status()
confere(contagem == {"Disponível": 0, "Em uso": 1, "Manutenção": 1, "Doação": 1, "Baixado": 0},
        f"cards contam certo {contagem}")

# Desliga a Ana (que tem o PAT-002 e periféricos) para aparecer nos alertas
regras.editar_pessoa(ana["id"], "Ana Teste", "ana@exemplo.com", "Financeiro", "Desligado")
avisos = regras.alertas(hoje=date(2026, 12, 3))
confere([a["nome"] for a in avisos["desligados_com_equipamento"]] == ["Ana Teste"],
        "alerta: Ana desligada com equipamento")
confere(avisos["desligados_com_equipamento"][0]["notebooks"] == ["PAT-002"],
        "alerta lista o notebook da Ana")
confere(len(avisos["perifericos_abaixo_minimo"]) >= 1, "alerta: periférico abaixo do mínimo")
confere(avisos["eth_diferente"] == [], "alerta: ETH 'ana' confere com a Ana (sem alerta)")
confere(avisos["sem_conferencia"] == [], "conferido há 2 dias: sem alerta")
avisos = regras.alertas(hoje=date(2027, 1, 15))
confere([n["dias"] for n in avisos["sem_conferencia"]] == [45], "conferido há 45 dias: alerta")
regras.registrar_conferencia_eth([(pat2["id"], "bruno")], data="2026-12-03")
avisos = regras.alertas(hoje=date(2026, 12, 3))
confere([n["patrimonio"] for n in avisos["eth_diferente"]] == ["PAT-002"], "alerta: ETH diferente")

exportado = regras.dados_para_exportar()
confere(set(exportado) == {"pessoas", "notebooks", "historico_notebooks", "perifericos", "movimentacoes"},
        "exporta as 5 tabelas")
colunas, linhas = exportado["notebooks"]
confere("Patrimônio" in colunas and len(linhas) == 3, "CSV de notebooks com cabeçalho e 3 linhas")
colunas, linhas = exportado["historico_notebooks"]
confere(len(linhas) == sum(len(regras.historico_do_notebook(n["id"])) for n in regras.listar_notebooks()),
        "CSV do histórico tem todas as linhas")

# =============================================================================
print("\nTelas (abre cada uma e procura erros)")
from streamlit.testing.v1 import AppTest  # noqa: E402

pasta_app = Path(__file__).parent
telas = [pasta_app / "app.py"] + sorted((pasta_app / "pages").glob("*.py"))
for tela in telas:
    teste = AppTest.from_file(str(tela), default_timeout=30).run()
    confere(not teste.exception, f"{tela.name} abre sem erro")

print(f"\nTUDO OK ({total_testes} testes)")
pasta_temporaria.cleanup()
