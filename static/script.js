// Aguarda o documento carregar completamente
document.addEventListener('DOMContentLoaded', () => {

    // Conecta ao servidor Socket.IO
    const socket = io();

    // Pega os elementos da página
    const startBtn = document.getElementById('start-btn');
    const logArea = document.getElementById('log-area');
    const fileLinkInput = document.getElementById('file-link-input');
    const errorMsg = document.getElementById('error-msg');
    const logStatusBadge = document.getElementById('log-status');
    const lastRunLabel = document.getElementById('last-run');
    
    const btnHtmlOriginal = startBtn.innerHTML;

    function logMessage(message) {
        logArea.textContent += message + '\n';
        logArea.scrollTop = logArea.scrollHeight;
    }

    function showFormError(message) {
        errorMsg.textContent = message;
    }
    
    function reenableButton() {
        startBtn.disabled = false;
        startBtn.innerHTML = btnHtmlOriginal;
    }

    function setLogStatus(state, text) {
        if (!logStatusBadge) return;
        const classMap = {
            idle: 'badge badge-idle',
            processing: 'badge badge-processing',
            done: 'badge badge-done'
        };
        logStatusBadge.className = `log-status ${classMap[state] || classMap.idle}`;
        logStatusBadge.textContent = text;
    }

    function updateLastRunTimestamp() {
        if (!lastRunLabel) return;
        const now = new Date();
        lastRunLabel.textContent = now.toLocaleString('pt-BR');
    }

    setLogStatus('idle', 'Aguardando início');

    // --- Event Listeners do Socket.IO ---

    socket.on('log', (msg) => {
        logMessage(msg.data);
    });

    socket.on('show_alert', (data) => {
        alert(data.message);
    });

    // --- Event Listeners da Página ---

    function looksLikeValidDriveLink(value) {
        if (!value) {
            return false;
        }
        const trimmed = value.trim();
        const plainIdRegex = /^[a-zA-Z0-9_-]{25,}$/;
        const patterns = [
            /\/d\/([a-zA-Z0-9_-]{25,})/i,
            /id=([a-zA-Z0-9_-]{25,})/i
        ];

        if (plainIdRegex.test(trimmed)) {
            return true;
        }
        return patterns.some((regex) => regex.test(trimmed));
    }

    startBtn.addEventListener('click', () => {
        showFormError('');

        // 1. Validar o Input
        const fileLink = fileLinkInput.value.trim();
        if (!fileLink) {
            showFormError('Por favor, insira o link de compartilhamento.');
            return;
        }
        if (!looksLikeValidDriveLink(fileLink)) {
             showFormError('Link inválido. Use o link completo do Google Sheets.');
            return;
        }

        // 2. Desabilitar o botão e mudar o texto
        startBtn.disabled = true;
        startBtn.innerHTML = '<span class="icon spinning">&#8635;</span> Processando...';

        // 3. Limpar o log e enviar comando
        logArea.textContent = 'Iniciando...\n';
        
        // 4. Enviar o link para o backend
        socket.emit('start_automation', { 'file_link': fileLink });
        setLogStatus('processing', 'Processando...');
    });

    socket.on('task_finished', () => {
        reenableButton();
        setLogStatus('done', 'Execução finalizada');
        updateLastRunTimestamp();
    });

});

// Adiciona o CSS para o ícone giratório (mesmo de antes)
const style = document.createElement('style');
style.innerHTML = `
    .spinning {
        display: inline-block;
        animation: spin 1s linear infinite;
    }
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
`;
document.head.appendChild(style);
