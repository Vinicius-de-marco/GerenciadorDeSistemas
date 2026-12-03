"""
db.py - Tudo o que fala diretamente com o banco de dados SQLite.

O banco é um único arquivo (inventario.db) criado na mesma pasta do app.
Ele NÃO vai para o git (está no .gitignore), porque tem nomes e e-mails.

Neste arquivo ficam:
  - a função que abre a conexão com o banco;
  - a criação das tabelas (só cria se ainda não existirem);
  - os periféricos iniciais (combos, suporte e fone nas duas caixas).
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Caminho do arquivo do banco: mesma pasta deste arquivo .py
CAMINHO_BANCO = Path(__file__).parent / "inventario.db"

# Listas de valores permitidos (usadas nas telas e nas regras)
STATUS_NOTEBOOK = ["Disponível", "Em uso", "Manutenção", "Doação", "Baixado"]
# "Baixado" = saiu do inventário de vez (roubado, perdido, sem conserto, vendido...).
# Fica escondido da lista por padrão, mas nunca é apagado.
STATUS_PESSOA = ["Ativo", "Desligado"]
CAIXAS = ["Onboarding", "Reposição"]
TIPOS_MOVIMENTACAO = ["onboarding", "reposicao", "devolucao", "descarte", "ajuste"]

# Periféricos que já vêm cadastrados (tipo, modelo).
# Cada um é criado nas duas caixas, com quantidade 0.
PERIFERICOS_INICIAIS = [
    ("Combo teclado+mouse", "Logitech MK235"),
    ("Combo teclado+mouse", "Lenovo Gen2"),
    ("Suporte de notebook", "Padrão"),
    ("Fone", "Logitech H151"),
]

# Kit de onboarding: o combo é escolhido na hora (qualquer item deste tipo na caixa
# Onboarding); os itens fixos abaixo vão sempre junto, 1 de cada.
TIPO_COMBO = "Combo teclado+mouse"
KIT_ITENS_FIXOS = [
    ("Suporte de notebook", "Padrão"),
    ("Fone", "Logitech H151"),
]

# Comandos SQL que criam as tabelas.
# "IF NOT EXISTS" faz com que rodar de novo não apague nada.
SQL_TABELAS = """
CREATE TABLE IF NOT EXISTS pessoas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    area       TEXT,
    status     TEXT NOT NULL DEFAULT 'Ativo',
    criado_em  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS notebooks (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    patrimonio            TEXT NOT NULL UNIQUE,
    serial                TEXT,
    modelo                TEXT,
    status                TEXT NOT NULL DEFAULT 'Disponível',
    pessoa_id             INTEGER REFERENCES pessoas(id),
    eth_usuario           TEXT,                 -- quem estava logado na ETH
    eth_data_conferencia  TEXT,                 -- dia em que conferi na ETH
    observacoes           TEXT
);

-- Histórico: só recebe INSERT. Nenhuma parte do app apaga ou edita linhas aqui.
CREATE TABLE IF NOT EXISTS historico_notebooks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    notebook_id   INTEGER NOT NULL REFERENCES notebooks(id),
    data_hora     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    campo         TEXT NOT NULL,   -- status / responsável / cadastro / edição / conferência ETH
    valor_antigo  TEXT,
    valor_novo    TEXT,
    observacao    TEXT
);

CREATE TABLE IF NOT EXISTS perifericos (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo               TEXT NOT NULL,
    modelo             TEXT NOT NULL,
    caixa              TEXT NOT NULL,
    quantidade         INTEGER NOT NULL DEFAULT 0 CHECK (quantidade >= 0),
    quantidade_minima  INTEGER NOT NULL DEFAULT 0 CHECK (quantidade_minima >= 0),
    UNIQUE (tipo, modelo, caixa)
);

-- Movimentações de periféricos: entregas, devoluções, descartes e ajustes.
-- Também só recebe INSERT.
-- tipo onboarding/reposicao = saiu da caixa para a pessoa
-- tipo devolucao            = voltou da pessoa para a caixa
-- tipo descarte             = a pessoa devolveu, mas foi para o lixo (não volta ao estoque)
-- tipo ajuste               = contagem da caixa; quantidade é a diferença (+ ou -)
CREATE TABLE IF NOT EXISTS movimentacoes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    data_hora      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    periferico_id  INTEGER NOT NULL REFERENCES perifericos(id),
    pessoa_id      INTEGER REFERENCES pessoas(id),  -- vazio em ajustes de estoque
    quantidade     INTEGER NOT NULL,
    tipo           TEXT NOT NULL,
    chamado_jira   TEXT,
    observacao     TEXT
);

-- Proteção extra: o próprio banco recusa apagar/alterar o histórico.
CREATE TRIGGER IF NOT EXISTS historico_sem_delete
BEFORE DELETE ON historico_notebooks
BEGIN SELECT RAISE(ABORT, 'O histórico não pode ser apagado.'); END;

CREATE TRIGGER IF NOT EXISTS historico_sem_update
BEFORE UPDATE ON historico_notebooks
BEGIN SELECT RAISE(ABORT, 'O histórico não pode ser alterado.'); END;

CREATE TRIGGER IF NOT EXISTS movimentacoes_sem_delete
BEFORE DELETE ON movimentacoes
BEGIN SELECT RAISE(ABORT, 'Movimentações não podem ser apagadas.'); END;

CREATE TRIGGER IF NOT EXISTS movimentacoes_sem_update
BEFORE UPDATE ON movimentacoes
BEGIN SELECT RAISE(ABORT, 'Movimentações não podem ser alteradas.'); END;
"""


def conectar(caminho=None):
    """Abre uma conexão com o banco.

    - row_factory = sqlite3.Row deixa acessar colunas pelo nome: linha["nome"].
    - foreign_keys = ON faz o SQLite checar as ligações entre tabelas.
    O parâmetro 'caminho' existe só para o verificar.py usar um banco de teste.
    """
    conexao = sqlite3.connect(caminho or CAMINHO_BANCO)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


@contextmanager
def transacao():
    """Abre o banco, entrega a conexão e, no final:
      - se tudo deu certo: salva (commit);
      - se deu erro: desfaz tudo (rollback), para nada ficar pela metade;
      - sempre fecha a conexão.

    Uso:
        with db.transacao() as conexao:
            conexao.execute(...)
    """
    conexao = conectar()
    try:
        yield conexao
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def criar_banco(caminho=None):
    """Cria as tabelas (se não existirem) e os periféricos iniciais.

    Pode ser chamada toda vez que o app abre: não apaga nada que já exista.
    """
    conexao = conectar(caminho)
    try:
        conexao.executescript(SQL_TABELAS)
        for tipo, modelo in PERIFERICOS_INICIAIS:
            for caixa in CAIXAS:
                # INSERT OR IGNORE: se já existir (tipo, modelo, caixa), não faz nada
                conexao.execute(
                    "INSERT OR IGNORE INTO perifericos (tipo, modelo, caixa) VALUES (?, ?, ?)",
                    (tipo, modelo, caixa),
                )
        conexao.commit()
    finally:
        conexao.close()  # sempre fecha, mesmo se der erro
