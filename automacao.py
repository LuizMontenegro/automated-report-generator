import subprocess
import sys
import os
import threading
import io
from datetime import date
import tkinter as tk
from tkinter import filedialog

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
    """
    Verifica se as dependências estão instaladas e, se não estiverem,
    tenta instalá-las usando pip.
    """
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

print("Iniciando verificação de dependências...")
if not install_dependencies():
    print("\nErro crítico: Não foi possível instalar as dependências necessárias.")
    print("Por favor, tente instalar manualmente e execute o script novamente.")
    sys.exit(1)
print("Verificação de dependências concluída. Todas as bibliotecas estão prontas.")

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

FILE_ID = "1b16FmMknGnW9Zeh9Toj2LKysz9v3LenB"
DOWNLOAD_URL = f"https://drive.google.com/uc?export=download&id={FILE_ID}"

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app)
window = None

def log_status(message):
    """Envia uma mensagem de log para a interface via Socket.IO"""
    print(message)
    socketio.emit('log', {'data': message})

def show_alert(message, type='info'):
    """Envia um alerta para a interface via Socket.IO"""
    print(f"Alerta: {message}")
    socketio.emit('show_alert', {'message': message, 'type': type})

def run_automation_logic():
    """Função principal que é executada em uma thread separada."""
    
    try:
        log_status(f"Baixando arquivo Excel do Google Drive...")
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(DOWNLOAD_URL, headers=headers)
        response.raise_for_status()
        log_status("Download concluído. Arquivo em memória.")

        file_in_memory = io.BytesIO(response.content)
        xls = pd.ExcelFile(file_in_memory)
        sheet_names = xls.sheet_names
        log_status(f"Abas encontradas: {', '.join(sheet_names)}")

        today_str = date.today().strftime("%d/%m/%Y")
        log_status(f"Procurando tarefas para hoje: {today_str}")
        
        doc = docx.Document()
        doc.add_heading(f'Resumo de Atividades - {today_str}', level=0)
        total_tasks_found = 0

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

        log_status("\nProcessamento concluído. Solicitando local para salvar...")

        log_status("Abrindo diálogo para salvar arquivo...")
        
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
        show_alert(f"Não foi possível baixar o arquivo. Verifique se o link está público.\nErro: {e}", 'error')
    except Exception as e:
        log_status(f"Ocorreu um erro inesperado: {e}")
        import traceback
        log_status(traceback.format_exc())
        show_alert(f"Ocorreu um erro inesperado:\n{e}", 'error')
    finally:
        socketio.emit('task_finished')


@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('start_automation')
def handle_start_automation():
    log_status("Comando 'start_automation' recebido. Iniciando thread...")
    threading.Thread(target=run_automation_logic).start()

if __name__ == '__main__':
    window = webview.create_window('Gerador de Relatório Diário', app, width=800, height=600)
    webview.start(debug=True)