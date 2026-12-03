# Inventário de TI (notebooks e periféricos)

App local para controlar os notebooks do armário, quem está usando cada um, e o estoque das caixas de periféricos (Onboarding e Reposição).

Feito com **Python + Streamlit + SQLite**. Os dados ficam num arquivo `inventario.db` nesta pasta, que **não vai para o git** porque tem nomes e e-mails de funcionários.

## 1. Instalar o Python (só uma vez)

1. Acesse https://www.python.org/downloads/ e baixe o Python 3.12 ou mais novo para Windows.
2. Na primeira tela do instalador, **marque "Add python.exe to PATH"** e clique em *Install Now*.
3. Feche e abra o terminal de novo e confira:
   ```powershell
   python --version
   ```
   Se abrir a Microsoft Store em vez de mostrar a versão, desative o atalho em
   *Configurações > Aplicativos > Configurações avançadas de aplicativos > Aliases de execução de aplicativo* (desligue "python.exe" e "python3.exe").

## 2. Preparar o projeto (só uma vez)

No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> Se o PowerShell reclamar de "execução de scripts desabilitada", rode uma vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 3. Rodar o app

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

O navegador abre em http://localhost:8501. Para parar, aperte `Ctrl+C` no terminal.

## O que dá para fazer

| Tela | Para quê |
|---|---|
| **Início** (`app`) | Cards com quantos notebooks estão Disponíveis / Em uso / Manutenção / Doação, e alertas: periféricos abaixo do mínimo, desligados com equipamento, usuário da ETH diferente do responsável, notebooks sem conferência há mais de 30 dias |
| **Notebooks** | Lista com busca e filtro; atribuir para pessoa, devolver, mudar status; cadastrar; editar; histórico |
| **Pessoas** | Cadastrar, editar e marcar como desligado (ninguém é apagado) |
| **Periféricos** | Estoque das caixas Onboarding e Reposição; montar kit de onboarding; entregar; devolver (para uma caixa ou descarte); ajustar estoque e mínimo; cadastrar item novo |
| **Busca rápida** | "Com quem está o notebook X?" e "O que a pessoa Y tem?" |
| **Conferência ETH** | Tabela para registrar, de uma vez, quem está logado em cada notebook na ETH |
| **Exportar** | Baixar tudo em CSV (abre direto no Excel) ou um .zip com todos os arquivos |

Regras importantes:
- Toda mudança de notebook (status, responsável, edição, conferência ETH) vai para o **histórico**, que não pode ser apagado nem alterado.
- Toda entrada e saída de periférico vai para as **movimentações**, que também não podem ser apagadas.
- Status **Baixado** = notebook que saiu do inventário de vez (roubado, perdido, sem conserto, vendido).

## O que cada arquivo faz

| Arquivo | O que faz |
|---|---|
| `app.py` | Página inicial (cards e alertas). É o arquivo que você roda com `streamlit run`. |
| `pages/` | Uma tela por arquivo. O número no começo do nome define a ordem no menu lateral. |
| `regras.py` | Todas as regras de negócio (o que pode e o que não pode, histórico, estoque, kit, ETH, alertas, exportação). As telas só chamam funções daqui. |
| `db.py` | Conexão com o banco SQLite, criação das tabelas e listas fixas (status, caixas, itens do kit). |
| `ui.py` | Pedaços de tela repetidos: título, mensagens de sucesso, formulários que não se apagam no erro, abas que lembram a posição, formato de data. |
| `verificar.py` | Testes automáticos de todas as regras e telas, num banco temporário. |
| `requirements.txt` | Bibliotecas que o `pip install` instala (só o Streamlit; o pandas vem junto). |
| `.gitignore` | O que o git ignora: banco, CSVs, .zip, credenciais e a pasta `.venv`. |
| `inventario.db` | **Seus dados.** Criado sozinho na primeira vez que o app roda. Não vai para o git. |

### Para mudar o kit de onboarding

Em `db.py`, a lista `KIT_ITENS_FIXOS` diz quais itens vão junto com o combo. O combo pode ser qualquer item do tipo "Combo teclado+mouse" na caixa Onboarding (dá para cadastrar outros modelos na tela Periféricos > Novo item).

## Testar se está tudo funcionando

```powershell
.\.venv\Scripts\Activate.ps1
python verificar.py
```

Ele usa um banco temporário (o seu `inventario.db` não é alterado) e deve terminar com **TUDO OK**.

## Backup

Todos os dados estão em `inventario.db`. Para fazer backup, copie esse arquivo para um lugar seguro (com o app fechado).
