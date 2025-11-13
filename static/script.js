document.addEventListener('DOMContentLoaded', () => {

    const socket = io();

    const startBtn = document.getElementById('start-btn');
    const logArea = document.getElementById('log-area');
    const btnIcon = startBtn.querySelector('.icon');

    function logMessage(message) {
        logArea.textContent += message + '\n';
        logArea.scrollTop = logArea.scrollHeight;
    }


    socket.on('log', (msg) => {
        logMessage(msg.data);
    });

    socket.on('show_alert', (data) => {
        alert(data.message);
    });

    socket.on('task_finished', () => {
        startBtn.disabled = false;
        startBtn.innerHTML = '<span class="icon">&#9658;</span> Iniciar Automação';
    });

    startBtn.addEventListener('click', () => {
        startBtn.disabled = true;
        startBtn.innerHTML = '<span class="icon spinning">&#8635;</span> Processando...'; // Ícone de "loading"

        logArea.textContent = 'Iniciando...\n';

        socket.emit('start_automation');
    });

});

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