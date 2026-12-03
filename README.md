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

## Testar se está tudo funcionando

```powershell
.\.venv\Scripts\Activate.ps1
python verificar.py
```

Ele usa um banco temporário (o seu `inventario.db` não é alterado) e deve terminar com **TUDO OK**.

## Backup

Todos os dados estão em `inventario.db`. Para fazer backup, copie esse arquivo para um lugar seguro (com o app fechado).
