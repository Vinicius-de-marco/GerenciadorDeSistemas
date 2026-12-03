"""
regras.py - As regras de negócio do inventário.

As telas (pasta pages/) NÃO escrevem SQL: elas chamam as funções daqui.
Assim, regras como "toda mudança de notebook gera histórico" ficam
em um lugar só, e é impossível uma tela esquecer de cumprir.

Quando algo não é permitido (ex.: atribuir notebook que está em manutenção),
as funções levantam ErroRegra com uma mensagem em português,
que a tela mostra para o usuário.
"""

import re
import sqlite3
from datetime import date

import db


class ErroRegra(Exception):
    """Erro "esperado": algo que o usuário tentou e não é permitido."""


def _limpar(texto):
    """Tira espaços das pontas e transforma texto vazio em None (NULL no banco)."""
    if texto is None:
        return None
    texto = str(texto).strip()
    return texto or None


def _registrar_historico(conexao, notebook_id, campo, antigo, novo, observacao=None):
    """Grava uma linha no histórico do notebook (nunca apagada)."""
    conexao.execute(
        """INSERT INTO historico_notebooks
               (notebook_id, campo, valor_antigo, valor_novo, observacao)
           VALUES (?, ?, ?, ?, ?)""",
        (notebook_id, campo, antigo, novo, _limpar(observacao)),
    )


def _buscar_notebook(conexao, notebook_id):
    """Busca um notebook pelo id, já com o nome do responsável."""
    linha = conexao.execute(
        """SELECT n.*, p.nome AS pessoa_nome
             FROM notebooks n
             LEFT JOIN pessoas p ON p.id = n.pessoa_id
            WHERE n.id = ?""",
        (notebook_id,),
    ).fetchone()
    if linha is None:
        raise ErroRegra("Notebook não encontrado.")
    return linha


# =============================================================================
# PESSOAS
# =============================================================================

def listar_pessoas(busca="", status=None):
    """Lista pessoas, com quantos notebooks cada uma tem agora.

    busca: parte do nome, e-mail ou área.
    status: "Ativo", "Desligado" ou None (todas).
    """
    sql = """
        SELECT p.id, p.nome, p.email, p.area, p.status,
               (SELECT COUNT(*) FROM notebooks n WHERE n.pessoa_id = p.id) AS notebooks
          FROM pessoas p
         WHERE (p.nome LIKE :b OR p.email LIKE :b OR IFNULL(p.area, '') LIKE :b)
    """
    parametros = {"b": f"%{busca.strip()}%"}
    if status:
        sql += " AND p.status = :status"
        parametros["status"] = status
    sql += " ORDER BY p.nome"
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(sql, parametros)]


def _validar_pessoa(nome, email):
    nome = _limpar(nome)
    email = _limpar(email)
    if not nome:
        raise ErroRegra("Informe o nome.")
    if not email or "@" not in email:
        raise ErroRegra("Informe um e-mail válido.")
    return nome, email.lower()


def cadastrar_pessoa(nome, email, area):
    nome, email = _validar_pessoa(nome, email)
    try:
        with db.transacao() as conexao:
            conexao.execute(
                "INSERT INTO pessoas (nome, email, area) VALUES (?, ?, ?)",
                (nome, email, _limpar(area)),
            )
    except sqlite3.IntegrityError:
        raise ErroRegra(f"Já existe uma pessoa com o e-mail {email}.")


def editar_pessoa(pessoa_id, nome, email, area, status):
    nome, email = _validar_pessoa(nome, email)
    if status not in db.STATUS_PESSOA:
        raise ErroRegra("Status de pessoa inválido.")
    try:
        with db.transacao() as conexao:
            conexao.execute(
                "UPDATE pessoas SET nome = ?, email = ?, area = ?, status = ? WHERE id = ?",
                (nome, email, _limpar(area), status, pessoa_id),
            )
    except sqlite3.IntegrityError:
        raise ErroRegra(f"Já existe outra pessoa com o e-mail {email}.")


# =============================================================================
# NOTEBOOKS
# =============================================================================

def listar_notebooks(busca="", status=None, pessoa_id=None):
    """Lista notebooks com o nome do responsável.

    busca: parte do patrimônio, serial, modelo ou nome/e-mail da pessoa.
    status: lista de status para mostrar (ex.: ["Disponível", "Em uso"]); None = todos.
    pessoa_id: só os notebooks que estão com essa pessoa.
    """
    sql = """
        SELECT n.id, n.patrimonio, n.serial, n.modelo, n.status,
               p.nome AS pessoa_nome, p.email AS pessoa_email, p.area AS pessoa_area,
               n.eth_usuario, n.eth_data_conferencia, n.observacoes
          FROM notebooks n
          LEFT JOIN pessoas p ON p.id = n.pessoa_id
         WHERE (n.patrimonio LIKE :b
                OR IFNULL(n.serial, '') LIKE :b OR IFNULL(n.modelo, '') LIKE :b
                OR IFNULL(p.nome, '') LIKE :b OR IFNULL(p.email, '') LIKE :b)
    """
    parametros = {"b": f"%{busca.strip()}%"}
    if status:
        # Monta "n.status IN (:s0, :s1, ...)" com um parâmetro para cada status
        nomes = []
        for i, valor in enumerate(status):
            parametros[f"s{i}"] = valor
            nomes.append(f":s{i}")
        sql += f" AND n.status IN ({', '.join(nomes)})"
    if pessoa_id is not None:
        sql += " AND n.pessoa_id = :pessoa"
        parametros["pessoa"] = pessoa_id
    sql += " ORDER BY n.patrimonio"
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(sql, parametros)]


def cadastrar_notebook(patrimonio, serial, modelo, status, observacoes):
    """Cadastra um notebook novo. Para colocá-lo "Em uso", use atribuir_notebook depois."""
    patrimonio = _limpar(patrimonio)
    if not patrimonio:
        raise ErroRegra("Informe o patrimônio.")
    if status == "Em uso":
        raise ErroRegra("Cadastre como Disponível e depois use 'Atribuir' para escolher a pessoa.")
    if status not in db.STATUS_NOTEBOOK:
        raise ErroRegra("Status inválido.")
    try:
        with db.transacao() as conexao:
            cursor = conexao.execute(
                """INSERT INTO notebooks (patrimonio, serial, modelo, status, observacoes)
                   VALUES (?, ?, ?, ?, ?)""",
                (patrimonio, _limpar(serial), _limpar(modelo), status, _limpar(observacoes)),
            )
            _registrar_historico(conexao, cursor.lastrowid, "cadastro", None, status)
    except sqlite3.IntegrityError:
        raise ErroRegra(f"Já existe um notebook com o patrimônio {patrimonio}.")


# Campos que podem ser editados pela tela "Editar" (status e responsável têm ações próprias)
CAMPOS_EDITAVEIS = {
    "patrimonio": "patrimônio",
    "serial": "serial",
    "modelo": "modelo",
    "observacoes": "observações",
}


def editar_notebook(notebook_id, **novos_valores):
    """Edita os dados cadastrais. Cada campo que mudou vira uma linha no histórico.

    Exemplo: editar_notebook(3, modelo="Dell 5420", observacoes="tela riscada")
    """
    novos_valores = {campo: _limpar(valor) for campo, valor in novos_valores.items()
                     if campo in CAMPOS_EDITAVEIS}
    if "patrimonio" in novos_valores and not novos_valores["patrimonio"]:
        raise ErroRegra("O patrimônio não pode ficar vazio.")
    try:
        with db.transacao() as conexao:
            atual = _buscar_notebook(conexao, notebook_id)
            mudou = False
            for campo, novo in novos_valores.items():
                if atual[campo] != novo:
                    conexao.execute(f"UPDATE notebooks SET {campo} = ? WHERE id = ?",
                                    (novo, notebook_id))
                    _registrar_historico(conexao, notebook_id,
                                         f"edição: {CAMPOS_EDITAVEIS[campo]}", atual[campo], novo)
                    mudou = True
            if not mudou:
                raise ErroRegra("Nada foi alterado.")
    except sqlite3.IntegrityError:
        raise ErroRegra("Já existe outro notebook com esse patrimônio.")


def atribuir_notebook(notebook_id, pessoa_id, observacao=None):
    """Entrega um notebook Disponível para uma pessoa Ativa."""
    with db.transacao() as conexao:
        notebook = _buscar_notebook(conexao, notebook_id)
        if notebook["status"] != "Disponível":
            raise ErroRegra(f"Só é possível atribuir notebooks Disponíveis "
                            f"(este está '{notebook['status']}').")
        pessoa = conexao.execute("SELECT nome, status FROM pessoas WHERE id = ?",
                                 (pessoa_id,)).fetchone()
        if pessoa is None:
            raise ErroRegra("Pessoa não encontrada.")
        if pessoa["status"] != "Ativo":
            raise ErroRegra(f"{pessoa['nome']} está desligado(a).")

        conexao.execute("UPDATE notebooks SET status = 'Em uso', pessoa_id = ? WHERE id = ?",
                        (pessoa_id, notebook_id))
        _registrar_historico(conexao, notebook_id, "status", notebook["status"], "Em uso", observacao)
        _registrar_historico(conexao, notebook_id, "responsável", None, pessoa["nome"], observacao)


def devolver_notebook(notebook_id, observacao=None):
    """Recebe o notebook de volta: tira o responsável e ele volta a ficar Disponível.

    Se depois precisar mandar para manutenção ou doação, use mudar_status.
    """
    with db.transacao() as conexao:
        notebook = _buscar_notebook(conexao, notebook_id)
        if notebook["status"] != "Em uso":
            raise ErroRegra("Este notebook não está em uso.")
        conexao.execute("UPDATE notebooks SET status = 'Disponível', pessoa_id = NULL WHERE id = ?",
                        (notebook_id,))
        _registrar_historico(conexao, notebook_id, "responsável",
                             notebook["pessoa_nome"], None, observacao)
        _registrar_historico(conexao, notebook_id, "status", "Em uso", "Disponível", observacao)


def mudar_status(notebook_id, novo_status, observacao=None):
    """Muda o status (ex.: Disponível -> Manutenção).

    Para colocar "Em uso" use atribuir_notebook (precisa de uma pessoa).
    Se o notebook estava em uso, o responsável é retirado (igual à devolução).
    """
    if novo_status == "Em uso":
        raise ErroRegra("Para colocar em uso, use 'Atribuir'.")
    if novo_status not in db.STATUS_NOTEBOOK:
        raise ErroRegra("Status inválido.")
    with db.transacao() as conexao:
        notebook = _buscar_notebook(conexao, notebook_id)
        if notebook["status"] == novo_status:
            raise ErroRegra(f"O notebook já está '{novo_status}'.")
        if notebook["pessoa_id"] is not None:
            _registrar_historico(conexao, notebook_id, "responsável",
                                 notebook["pessoa_nome"], None, observacao)
        conexao.execute("UPDATE notebooks SET status = ?, pessoa_id = NULL WHERE id = ?",
                        (novo_status, notebook_id))
        _registrar_historico(conexao, notebook_id, "status",
                             notebook["status"], novo_status, observacao)


def historico_do_notebook(notebook_id):
    """Todas as mudanças de um notebook, da mais recente para a mais antiga."""
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(
            """SELECT data_hora, campo, valor_antigo, valor_novo, observacao
                 FROM historico_notebooks
                WHERE notebook_id = ?
                ORDER BY id DESC""",
            (notebook_id,),
        )]


# =============================================================================
# CONFERÊNCIA ETH
# =============================================================================

def eth_confere(eth_usuario, pessoa_nome, pessoa_email):
    """O usuário visto na ETH é o responsável cadastrado?

    Aceita o e-mail inteiro, só a parte antes do @ (ex.: maria.silva) ou o nome,
    sem diferença de maiúsculas/minúsculas.
    Retorna True (confere), False (diferente) ou None (nada para comparar).
    """
    eth = (_limpar(eth_usuario) or "").lower()
    if not eth:
        return None
    if not pessoa_email:
        return False  # alguém logado num notebook sem responsável cadastrado
    email = pessoa_email.lower()
    aceitos = {email, email.split("@")[0], (pessoa_nome or "").strip().lower()}
    # Algumas telas mostram "DOMINIO\usuario": compara só a parte depois da barra
    return eth.split("\\")[-1] in aceitos


def registrar_conferencia_eth(conferencias, data=None):
    """Grava a conferência de vários notebooks de uma vez.

    conferencias: lista de (notebook_id, usuario_visto_na_eth).
    Cada notebook recebe o usuário e a data da conferência (hoje, se data=None),
    e ganha uma linha no histórico. Retorna quantos foram gravados.
    """
    data = data or date.today().isoformat()
    with db.transacao() as conexao:
        for notebook_id, eth_usuario in conferencias:
            notebook = _buscar_notebook(conexao, notebook_id)
            eth_usuario = _limpar(eth_usuario)
            conexao.execute(
                "UPDATE notebooks SET eth_usuario = ?, eth_data_conferencia = ? WHERE id = ?",
                (eth_usuario, data, notebook_id),
            )
            _registrar_historico(conexao, notebook_id, "conferência ETH",
                                 notebook["eth_usuario"], eth_usuario or "(ninguém logado)")
    return len(conferencias)


# =============================================================================
# PERIFÉRICOS
# =============================================================================

def _validar_jira(chamado):
    """Aceita vazio ou algo como SDAT-123 (deixa em maiúsculas)."""
    chamado = _limpar(chamado)
    if chamado is None:
        return None
    chamado = chamado.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", chamado):
        raise ErroRegra(f"Chamado '{chamado}' inválido. Use o formato SDAT-123.")
    return chamado


def _pessoa_ativa(conexao, pessoa_id):
    pessoa = conexao.execute("SELECT nome, status FROM pessoas WHERE id = ?",
                             (pessoa_id,)).fetchone()
    if pessoa is None:
        raise ErroRegra("Pessoa não encontrada.")
    if pessoa["status"] != "Ativo":
        raise ErroRegra(f"{pessoa['nome']} está desligado(a).")
    return pessoa


def _id_periferico(conexao, tipo, modelo, caixa):
    """Acha o id do item (tipo, modelo) numa caixa; se não existir, cria com quantidade 0."""
    linha = conexao.execute(
        "SELECT id FROM perifericos WHERE tipo = ? AND modelo = ? AND caixa = ?",
        (tipo, modelo, caixa),
    ).fetchone()
    if linha:
        return linha["id"]
    return conexao.execute(
        "INSERT INTO perifericos (tipo, modelo, caixa) VALUES (?, ?, ?)",
        (tipo, modelo, caixa),
    ).lastrowid


def _registrar_movimentacao(conexao, periferico_id, pessoa_id, quantidade, tipo,
                            chamado_jira=None, observacao=None):
    conexao.execute(
        """INSERT INTO movimentacoes
               (periferico_id, pessoa_id, quantidade, tipo, chamado_jira, observacao)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (periferico_id, pessoa_id, quantidade, tipo, chamado_jira, _limpar(observacao)),
    )


def _baixar_estoque(conexao, periferico_id, quantidade):
    """Tira 'quantidade' da caixa. Só funciona se tiver o suficiente."""
    cursor = conexao.execute(
        "UPDATE perifericos SET quantidade = quantidade - ? WHERE id = ? AND quantidade >= ?",
        (quantidade, periferico_id, quantidade),
    )
    if cursor.rowcount == 0:  # nenhuma linha alterada = não tinha estoque suficiente
        item = conexao.execute("SELECT * FROM perifericos WHERE id = ?", (periferico_id,)).fetchone()
        if item is None:
            raise ErroRegra("Item não encontrado.")
        raise ErroRegra(f"Estoque insuficiente de {item['tipo']} {item['modelo']} "
                        f"na caixa {item['caixa']} (tem {item['quantidade']}).")


def listar_perifericos(caixa=None):
    """Estoque das caixas, com a coluna abaixo_minimo (1 = sim, 0 = não)."""
    sql = """SELECT *, (quantidade < quantidade_minima) AS abaixo_minimo
               FROM perifericos"""
    parametros = []
    if caixa:
        sql += " WHERE caixa = ?"
        parametros.append(caixa)
    sql += " ORDER BY caixa, tipo, modelo"
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(sql, parametros)]


def cadastrar_periferico(tipo, modelo, caixa, quantidade_minima=0):
    """Cria um item novo numa caixa (começa com quantidade 0; depois use ajustar_estoque)."""
    tipo, modelo = _limpar(tipo), _limpar(modelo)
    if not tipo or not modelo:
        raise ErroRegra("Informe o tipo e o modelo.")
    if caixa not in db.CAIXAS:
        raise ErroRegra("Caixa inválida.")
    try:
        with db.transacao() as conexao:
            conexao.execute(
                "INSERT INTO perifericos (tipo, modelo, caixa, quantidade_minima) VALUES (?, ?, ?, ?)",
                (tipo, modelo, caixa, int(quantidade_minima)),
            )
    except sqlite3.IntegrityError:
        raise ErroRegra(f"{tipo} {modelo} já existe na caixa {caixa}.")


def ajustar_estoque(periferico_id, nova_quantidade, quantidade_minima, observacao=None):
    """Corrige a quantidade depois de contar a caixa e/ou muda o mínimo.

    A diferença da quantidade fica registrada como movimentação 'ajuste'.
    """
    nova_quantidade, quantidade_minima = int(nova_quantidade), int(quantidade_minima)
    if nova_quantidade < 0 or quantidade_minima < 0:
        raise ErroRegra("Quantidades não podem ser negativas.")
    with db.transacao() as conexao:
        item = conexao.execute("SELECT * FROM perifericos WHERE id = ?", (periferico_id,)).fetchone()
        if item is None:
            raise ErroRegra("Item não encontrado.")
        diferenca = nova_quantidade - item["quantidade"]
        if diferenca == 0 and quantidade_minima == item["quantidade_minima"]:
            raise ErroRegra("Nada foi alterado.")
        conexao.execute(
            "UPDATE perifericos SET quantidade = ?, quantidade_minima = ? WHERE id = ?",
            (nova_quantidade, quantidade_minima, periferico_id),
        )
        if diferenca != 0:
            _registrar_movimentacao(conexao, periferico_id, None, diferenca, "ajuste",
                                    observacao=observacao)


def entregar_periferico(periferico_id, pessoa_id, quantidade, chamado_jira=None, observacao=None):
    """Entrega um item avulso: baixa da caixa e registra na pessoa.

    O tipo da movimentação vem da caixa: Onboarding -> 'onboarding', Reposição -> 'reposicao'.
    """
    quantidade = int(quantidade)
    if quantidade <= 0:
        raise ErroRegra("A quantidade deve ser maior que zero.")
    chamado_jira = _validar_jira(chamado_jira)
    with db.transacao() as conexao:
        _pessoa_ativa(conexao, pessoa_id)
        item = conexao.execute("SELECT caixa FROM perifericos WHERE id = ?", (periferico_id,)).fetchone()
        if item is None:
            raise ErroRegra("Item não encontrado.")
        tipo = "onboarding" if item["caixa"] == "Onboarding" else "reposicao"
        _baixar_estoque(conexao, periferico_id, quantidade)
        _registrar_movimentacao(conexao, periferico_id, pessoa_id, quantidade, tipo,
                                chamado_jira, observacao)


def montar_kit(pessoa_id, modelo_combo, itens_fixos=None, chamado_jira=None, observacao=None):
    """Kit de onboarding, da caixa Onboarding: 1 combo (modelo escolhido) + itens fixos.

    itens_fixos: quais itens de db.KIT_ITENS_FIXOS vão junto (ex.: só o fone).
                 None = todos. Assim dá para enviar o kit sem o suporte, se acabou.
    Tudo ou nada: se faltar qualquer item, nada é baixado e a mensagem diz o que falta.
    """
    chamado_jira = _validar_jira(chamado_jira)
    if itens_fixos is None:
        itens_fixos = db.KIT_ITENS_FIXOS
    itens = [(db.TIPO_COMBO, modelo_combo)] + list(itens_fixos)

    # Observação automática diz o que ficou de fora (ex.: "Kit de onboarding (sem Fone)")
    fora = [tipo for tipo, modelo in db.KIT_ITENS_FIXOS if (tipo, modelo) not in itens_fixos]
    obs_kit = "Kit de onboarding" + (f" (sem {', '.join(fora)})" if fora else "")
    observacao = f"{obs_kit} · {observacao.strip()}" if _limpar(observacao) else obs_kit

    with db.transacao() as conexao:
        _pessoa_ativa(conexao, pessoa_id)
        # 1) Confere tudo antes de mexer em qualquer coisa
        falta_combo, faltando, ids = False, [], []
        for tipo, modelo in itens:
            item = conexao.execute(
                """SELECT id, quantidade FROM perifericos
                    WHERE tipo = ? AND modelo = ? AND caixa = 'Onboarding'""",
                (tipo, modelo),
            ).fetchone()
            if item is None or item["quantidade"] < 1:
                if tipo == db.TIPO_COMBO:
                    falta_combo = True
                else:
                    faltando.append(f"{tipo} {modelo}")
            else:
                ids.append(item["id"])
        if falta_combo or faltando:
            avisos = ["Kit não montado, nada foi baixado."]
            if falta_combo:
                avisos.append(f"Não há combo {modelo_combo} na caixa Onboarding: escolha outro combo.")
            if faltando:
                avisos.append(f"Falta na caixa Onboarding: {', '.join(faltando)}. "
                              "Se realmente não tiver, desmarque a caixinha desse item "
                              "e monte o kit sem ele.")
            raise ErroRegra(" ".join(avisos))
        # 2) Baixa 1 de cada e registra
        for periferico_id in ids:
            _baixar_estoque(conexao, periferico_id, 1)
            _registrar_movimentacao(conexao, periferico_id, pessoa_id, 1, "onboarding",
                                    chamado_jira, observacao)


def itens_da_pessoa(pessoa_id):
    """O que a pessoa tem agora: entregas − devoluções/descartes, por tipo e modelo."""
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(
            # Entregas somam, devoluções/descartes subtraem; só mostra o que sobrou (> 0)
            """SELECT tipo, modelo, quantidade FROM (
                   SELECT pe.tipo, pe.modelo,
                          SUM(CASE WHEN m.tipo IN ('onboarding', 'reposicao') THEN m.quantidade
                                   ELSE -m.quantidade END) AS quantidade
                     FROM movimentacoes m
                     JOIN perifericos pe ON pe.id = m.periferico_id
                    WHERE m.pessoa_id = ?
                      AND m.tipo IN ('onboarding', 'reposicao', 'devolucao', 'descarte')
                    GROUP BY pe.tipo, pe.modelo
               )
               WHERE quantidade > 0
               ORDER BY tipo, modelo""",
            (pessoa_id,),
        )]


def devolver_periferico(pessoa_id, tipo, modelo, quantidade, destino,
                        chamado_jira=None, observacao=None):
    """A pessoa devolve um item.

    destino: "Reposição" ou "Onboarding" (volta para essa caixa) ou "Descarte" (não volta).
    Pessoas desligadas também podem devolver.
    """
    quantidade = int(quantidade)
    if quantidade <= 0:
        raise ErroRegra("A quantidade deve ser maior que zero.")
    if destino not in db.CAIXAS + ["Descarte"]:
        raise ErroRegra("Destino inválido.")
    chamado_jira = _validar_jira(chamado_jira)

    tem = next((i["quantidade"] for i in itens_da_pessoa(pessoa_id)
                if i["tipo"] == tipo and i["modelo"] == modelo), 0)
    if quantidade > tem:
        raise ErroRegra(f"A pessoa só tem {tem} de {tipo} {modelo}.")

    with db.transacao() as conexao:
        if destino == "Descarte":
            # Não mexe no estoque; a movimentação fica ligada ao item da caixa Reposição
            periferico_id = _id_periferico(conexao, tipo, modelo, "Reposição")
            _registrar_movimentacao(conexao, periferico_id, pessoa_id, quantidade, "descarte",
                                    chamado_jira, observacao)
        else:
            periferico_id = _id_periferico(conexao, tipo, modelo, destino)
            conexao.execute("UPDATE perifericos SET quantidade = quantidade + ? WHERE id = ?",
                            (quantidade, periferico_id))
            _registrar_movimentacao(conexao, periferico_id, pessoa_id, quantidade, "devolucao",
                                    chamado_jira, observacao)


def listar_movimentacoes(pessoa_id=None, limite=200):
    """Últimas movimentações de periféricos (todas, ou só de uma pessoa)."""
    sql = """SELECT m.data_hora, m.tipo, pe.tipo AS item, pe.modelo, pe.caixa,
                    m.quantidade, p.nome AS pessoa, m.chamado_jira, m.observacao
               FROM movimentacoes m
               JOIN perifericos pe ON pe.id = m.periferico_id
               LEFT JOIN pessoas p ON p.id = m.pessoa_id"""
    parametros = []
    if pessoa_id is not None:
        sql += " WHERE m.pessoa_id = ?"
        parametros.append(pessoa_id)
    sql += " ORDER BY m.id DESC LIMIT ?"
    parametros.append(limite)
    with db.transacao() as conexao:
        return [dict(linha) for linha in conexao.execute(sql, parametros)]


# =============================================================================
# PÁGINA INICIAL (cards e alertas)
# =============================================================================

# Notebook em uso sem conferência na ETH há mais que isso aparece nos alertas
DIAS_SEM_CONFERENCIA = 30


def contagem_por_status():
    """Quantos notebooks há em cada status. Ex.: {"Disponível": 3, "Em uso": 10, ...}"""
    contagem = {status: 0 for status in db.STATUS_NOTEBOOK}
    with db.transacao() as conexao:
        for linha in conexao.execute("SELECT status, COUNT(*) AS total FROM notebooks GROUP BY status"):
            contagem[linha["status"]] = linha["total"]
    return contagem


def alertas(hoje=None):
    """Tudo o que precisa de atenção, separado por tipo.

    Retorna um dicionário com 4 listas:
      perifericos_abaixo_minimo, desligados_com_equipamento,
      eth_diferente, sem_conferencia
    """
    hoje = hoje or date.today()
    em_uso = listar_notebooks(status=["Em uso"])

    desligados = []
    for pessoa in listar_pessoas(status="Desligado"):
        notebooks = [n["patrimonio"] for n in listar_notebooks(pessoa_id=pessoa["id"])]
        itens = [f"{i['quantidade']}x {i['tipo']} {i['modelo']}" for i in itens_da_pessoa(pessoa["id"])]
        if notebooks or itens:
            desligados.append({"nome": pessoa["nome"], "email": pessoa["email"],
                               "notebooks": notebooks, "itens": itens})

    sem_conferencia = []
    for n in em_uso:
        if n["eth_data_conferencia"] is None:
            sem_conferencia.append({**n, "dias": None})  # nunca conferido
        else:
            dias = (hoje - date.fromisoformat(n["eth_data_conferencia"])).days
            if dias > DIAS_SEM_CONFERENCIA:
                sem_conferencia.append({**n, "dias": dias})

    return {
        "perifericos_abaixo_minimo": [i for i in listar_perifericos() if i["abaixo_minimo"]],
        "desligados_com_equipamento": desligados,
        "eth_diferente": [n for n in em_uso
                          if eth_confere(n["eth_usuario"], n["pessoa_nome"], n["pessoa_email"]) is False],
        "sem_conferencia": sem_conferencia,
    }


# =============================================================================
# EXPORTAÇÃO
# =============================================================================

# Uma consulta por arquivo CSV. Os nomes das colunas já saem em português.
CONSULTAS_EXPORTACAO = {
    "pessoas": """
        SELECT nome AS "Nome", email AS "E-mail", area AS "Área", status AS "Status",
               criado_em AS "Cadastrado em"
          FROM pessoas ORDER BY nome""",
    "notebooks": """
        SELECT n.patrimonio AS "Patrimônio", n.serial AS "Serial", n.modelo AS "Modelo",
               n.status AS "Status", p.nome AS "Responsável", p.email AS "E-mail do responsável",
               n.eth_usuario AS "Usuário na ETH", n.eth_data_conferencia AS "Conferido em",
               n.observacoes AS "Observações"
          FROM notebooks n LEFT JOIN pessoas p ON p.id = n.pessoa_id
         ORDER BY n.patrimonio""",
    "historico_notebooks": """
        SELECT h.data_hora AS "Data/hora", n.patrimonio AS "Patrimônio", h.campo AS "O que mudou",
               h.valor_antigo AS "Antes", h.valor_novo AS "Depois", h.observacao AS "Observação"
          FROM historico_notebooks h JOIN notebooks n ON n.id = h.notebook_id
         ORDER BY h.id""",
    "perifericos": """
        SELECT caixa AS "Caixa", tipo AS "Tipo", modelo AS "Modelo",
               quantidade AS "Quantidade", quantidade_minima AS "Mínimo"
          FROM perifericos ORDER BY caixa, tipo, modelo""",
    "movimentacoes": """
        SELECT m.data_hora AS "Data/hora", m.tipo AS "Tipo", pe.tipo AS "Item", pe.modelo AS "Modelo",
               pe.caixa AS "Caixa", m.quantidade AS "Quantidade", p.nome AS "Pessoa",
               p.email AS "E-mail", m.chamado_jira AS "Jira", m.observacao AS "Observação"
          FROM movimentacoes m
          JOIN perifericos pe ON pe.id = m.periferico_id
          LEFT JOIN pessoas p ON p.id = m.pessoa_id
         ORDER BY m.id""",
}


def dados_para_exportar():
    """Retorna {nome_do_arquivo: (colunas, linhas)} com TODOS os dados de cada tabela."""
    resultado = {}
    with db.transacao() as conexao:
        for nome, sql in CONSULTAS_EXPORTACAO.items():
            cursor = conexao.execute(sql)
            colunas = [descricao[0] for descricao in cursor.description]
            resultado[nome] = (colunas, [tuple(linha) for linha in cursor])
    return resultado
