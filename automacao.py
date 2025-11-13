# --- Imports Nativos do Python ---
import subprocess
import sys
import os
import threading
import io
from datetime import date
import tkinter as tk
from tkinter import filedialog
import re

# --- Verificador e Instalador de Dependências ---
# (O código 'install_dependencies' é o mesmo, não precisa mudar)
REQUIRED_PACKAGES = {
    'requests': 'requests',
    'pandas': 'pandas',
    'openpyxl': 'openpyxl',
    'docx': 'python-docx',
    'Flask': 'Flask',
    'flask-socketio': 'flask-socketio',
    'pywebview': 'pywebview'
}

def install_dependencies():
    print("Verificando dependências...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip"], 
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    all_installed = True
    for import_name, package_name in REQUIRED_PACKAGES.items():
        try:
            __import__(import_name) 
            print(f"'{package_name}' já está instalado.")
        except ImportError:
            print(f"Instalando '{package_name}'...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package_name])
                print(f"'{package_name}' instalado com sucesso.")
            except Exception as e:
                print(f"ERRO: Não foi possível instalar '{package_name}'. {e}")
                all_installed = False
    return all_installed

# --- Executa o Instalador ANTES de tudo ---
print("Iniciando verificação de dependências...")
if not install_dependencies():
    print("\nErro crítico: Não foi possível instalar as dependências necessárias.")
    sys.exit(1)
print("Verificação de dependências concluída.")

# --- AGORA importamos as bibliotecas externas ---
try:
    import webview
    from flask import Flask, render_template
    from flask_socketio import SocketIO
    import requests
    import pandas as pd
    import docx
except ImportError as e:
    print(f"Erro fatal: Mesmo após a instalação, não foi possível importar a biblioteca: {e}")
    sys.exit(1)

# --- Configuração do Servidor Web ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'uma-chave-secreta-muito-forte'
socketio = SocketIO(app)
window = None

# --- Lógica de Automação ---

def log_status(message):
    print(message)
    socketio.emit('log', {'data': message})

def show_alert(message, type='info'):
    print(f"Alerta: {message}")
    socketio.emit('show_alert', {'message': message, 'type': type})

# --- FUNÇÃO DE EXTRAÇÃO FOI REMOVIDA ---

FILE_ID_PATTERNS = [
    r'/d/([a-zA-Z0-9_-]{25,})',
    r'id=([a-zA-Z0-9_-]{25,})'
]

def extract_file_id(file_link):
    """Extrai o ID do Google Drive a partir de um link ou devolve None."""
    if not file_link:
        return None

    file_link = file_link.strip()

    # Se o usuário ainda enviar apenas o ID, aceitamos como fallback
    if re.fullmatch(r'[a-zA-Z0-9_-]{25,}', file_link):
        return file_link

    for pattern in FILE_ID_PATTERNS:
        match = re.search(pattern, file_link)
        if match:
            return match.group(1)
    return None

def run_automation_logic(file_link):
    """Função principal que agora recebe o link completo do frontend."""

    try:
        file_id = extract_file_id(file_link)
        if not file_id:
            log_status(f"Link inválido. Não foi possível extrair o ID: {file_link}")
            show_alert("Link inválido. Envie o link completo de compartilhamento do Google.", 'error')
            socketio.emit('task_finished')
            return

        log_status(f"Link recebido. ID extraído: {file_id}")
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"

        # 2. Baixar o arquivo Excel
        log_status(f"Baixando arquivo do Google Drive...")
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(download_url, headers=headers)
        
        if "text/html" in response.headers.get('Content-Type', ''):
            log_status("Erro: O download falhou. O link está correto? O arquivo é público?")
            show_alert("Falha no download. Verifique se o link está correto e se o arquivo é público.", 'error')
            socketio.emit('task_finished')
            return
            
        response.raise_for_status()
        log_status("Download concluído. Arquivo em memória.")

        # 3. Carregar o arquivo (Lógica de processamento é a mesma)
        file_in_memory = io.BytesIO(response.content)
        xls = pd.ExcelFile(file_in_memory)
        sheet_names = xls.sheet_names
        log_status(f"Abas encontradas: {', '.join(sheet_names)}")

        # 4. Preparar dados
        today_str = date.today().strftime("%d/%m/%Y")
        log_status(f"Procurando tarefas para hoje: {today_str}")
        
        doc = docx.Document()
        doc.add_heading(f'Resumo de Atividades - {today_str}', level=0)
        total_tasks_found = 0

        # 5. Iterar por todas as abas (mesma lógica de antes)
        for sheet_name in sheet_names:
            log_status(f"\nProcessando aba: '{sheet_name}'...")
            try:
                df = pd.read_excel(xls, sheet_name=sheet_name, header=None)
                if df.empty or len(df.columns) < 2:
                    log_status("Aba vazia ou com formato inesperado. Pulando.")
                    continue
                
                df[0] = pd.to_datetime(df[0], errors='coerce').dt.strftime('%d/%m/%Y')
                tasks_for_today = df[df[0] == today_str]

                if not tasks_for_today.empty:
                    log_status(f"Encontradas {len(tasks_for_today)} tarefas para '{sheet_name}'.")
                    total_tasks_found += len(tasks_for_today)
                    
                    doc.add_heading(sheet_name, level=1)
                    for index, row in tasks_for_today.iterrows():
                        activity = str(row[1]) if 1 in row and not pd.isna(row[1]) else "Sem Atividade"
                        status = str(row[4]) if 4 in row and not pd.isna(row[4]) else "Não informado"
                        
                        p = doc.add_paragraph(style='List Bullet')
                        p.add_run(activity).bold = True
                        p.add_run(f" - Status: {status}")
                else:
                    log_status(f"Nenhuma tarefa para hoje encontrada para '{sheet_name}'.")
            except Exception as e:
                log_status(f"Erro ao processar a aba '{sheet_name}': {e}")
        
        if total_tasks_found == 0:
            log_status("\nNenhuma tarefa encontrada para hoje em nenhuma aba.")
            show_alert("Nenhuma tarefa agendada para hoje foi encontrada.", 'info')
            socketio.emit('task_finished')
            return

        # 6. Salvar o arquivo .docx (usando tkinter)
        log_status("\nProcessamento concluído. Solicitando local para salvar...")
        
        root_tk = tk.Tk()
        root_tk.withdraw()
        root_tk.attributes('-topmost', True)
        
        file_path = filedialog.asksaveasfilename(
            initialfile=f'Resumo_Atividades_{date.today().strftime("%Y-%m-%d")}.docx',
            defaultextension=".docx",
            filetypes=[("Documentos Word", "*.docx"), ("Todos os Arquivos", "*.*")]
        )
        root_tk.destroy()

        if file_path:
            doc.save(file_path)
            log_status(f"Arquivo salvo com sucesso em:\n{file_path}")
            show_alert(f"Relatório salvo com sucesso em:\n{file_path}", 'success')
        else:
            log_status("Operação de salvar cancelada pelo usuário.")

    except requests.exceptions.HTTPError as e:
        log_status(f"Erro de HTTP ao baixar o arquivo: {e}")
        show_alert(f"Não foi possível baixar o arquivo. O link está correto e o arquivo é público?", 'error')
    except Exception as e:
        log_status(f"Ocorreu um erro inesperado: {e}")
        import traceback
        log_status(traceback.format_exc())
        show_alert(f"Ocorreu um erro inesperado:\n{e}", 'error')
    finally:
        socketio.emit('task_finished') # Reativa o botão

# --- Rotas do Flask e Eventos do Socket.IO ---

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('start_automation')
def handle_start_automation(data):
    """Recebe o clique do botão e o link da planilha."""
    file_link = data.get('file_link')
    if not file_link:
        log_status("Erro: O frontend não enviou o link da planilha.")
        show_alert("Ocorreu um erro interno: link não recebido.", 'error')
        return

    log_status("Comando 'start_automation' recebido. Iniciando thread...")
    threading.Thread(target=run_automation_logic, args=(file_link,)).start()

# --- Ponto de Entrada do Script ---
if __name__ == '__main__':
    window = webview.create_window('Gerador de Relatório Diário', app, width=800, height=700)
    webview.start(debug=True)
