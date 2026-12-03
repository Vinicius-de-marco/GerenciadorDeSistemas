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
print("\nTelas (abre cada uma e procura erros)")
from streamlit.testing.v1 import AppTest  # noqa: E402

pasta_app = Path(__file__).parent
telas = [pasta_app / "app.py"] + sorted((pasta_app / "pages").glob("*.py"))
for tela in telas:
    teste = AppTest.from_file(str(tela), default_timeout=30).run()
    confere(not teste.exception, f"{tela.name} abre sem erro")

print(f"\nTUDO OK ({total_testes} testes)")
pasta_temporaria.cleanup()
