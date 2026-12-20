const API_BASE_URL = window.location.origin;

function exibirMensagemErro(msg) {
    const erroDiv = document.getElementById('mensagem-login-erro');
    if (erroDiv) erroDiv.textContent = msg;
    console.error(msg);
}

function exibirMensagemSucesso(msg, clienteId) {
    document.getElementById('painel-autenticacao').style.display = 'none';
    document.getElementById('painel-principal').style.display = 'block';
    document.getElementById('operador-nome').textContent = msg;
    document.getElementById('cliente_id').value = clienteId;
    sincronizarLogs();
}

function sair() {
    document.getElementById('painel-principal').style.display = 'none';
    document.getElementById('painel-autenticacao').style.display = 'flex';
    document.getElementById('form-login').reset();
    document.getElementById('form-solicitar-transferencia').reset();
    document.getElementById('mensagem-transferencia-erro').textContent = '';
    document.getElementById('score-interno').textContent = '0/100';
    document.getElementById('tabela-registros-corpo').replaceChildren();
    document.getElementById('regras-violadas-lista').innerHTML =
        '<li>Aguardando submissão de transação...</li>';
    alternarTelasAuth(false);
}

async function realizarLogin(email, senha) {
    try {
        const resposta = await fetch(`${API_BASE_URL}/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, senha })
        });
        const dados = await resposta.json();
        if (!resposta.ok) throw new Error(dados.detail || 'Falha na autenticação.');
        exibirMensagemSucesso(`Operador: ${dados.operador}`, dados.cliente_id);
    } catch (erro) {
        exibirMensagemErro(erro.message);
    }
}

async function submeterTransferencia(evento) {
    evento.preventDefault();
    const mensagemErro = document.getElementById('mensagem-transferencia-erro');
    mensagemErro.textContent = '';

    const dadosFormulario = {
        cliente_id: Number(document.getElementById('cliente_id').value),
        valor_reais: Number(document.getElementById('valor_reais').value),
        cidade: document.getElementById('cidade').value.trim(),
        dispositivo_id: document.getElementById('dispositivo_id').value.trim(),
        conta_destino: document.getElementById('conta_destino').value.trim()
    };

    try {
        const resposta = await fetch(`${API_BASE_URL}/transferencias/analisar`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(dadosFormulario)
        });
        const resultado = await resposta.json();
        if (!resposta.ok) throw new Error(resultado.detail || 'Erro ao processar transferência.');
        atualizarPainelRiscoInstantaneo(resultado);
        await sincronizarLogs();
    } catch (erro) {
        mensagemErro.textContent = erro.message;
    }
}

async function sincronizarLogs() {
    try {
        const resposta = await fetch(`${API_BASE_URL}/transferencias/logs?limite=20`);
        const listaTransacoes = await resposta.json();
        if (!resposta.ok) throw new Error(listaTransacoes.detail || 'Não foi possível obter os registros.');

        const corpoTabela = document.getElementById('tabela-registros-corpo');
        corpoTabela.replaceChildren();
        listaTransacoes.forEach(tx => {
            const linha = document.createElement('tr');
            const classeStatus = {
                aprovada: 'status-sucesso',
                revisao_manual: 'status-alerta',
                bloqueada: 'status-perigo'
            }[tx.status] || '';
            linha.className = classeStatus;

            const valores = [
                `#${tx.id}`,
                tx.cliente,
                `R$ ${Number(tx.valor_reais).toFixed(2)}`,
                `${tx.cidade} (${tx.dispositivo_id})`,
                `${tx.score_risco}/100`,
                tx.status.toUpperCase()
            ];
            valores.forEach((valor, indice) => {
                const celula = document.createElement('td');
                if (indice === 5) {
                    const badge = document.createElement('span');
                    badge.className = 'badge';
                    badge.textContent = valor;
                    celula.appendChild(badge);
                } else {
                    celula.textContent = valor;
                }
                linha.appendChild(celula);
            });
            corpoTabela.appendChild(linha);
        });
    } catch (erro) {
        console.error('Falha na sincronização:', erro);
    }
}

function atualizarPainelRiscoInstantaneo(resultado) {
    const scoreElemento = document.getElementById('score-interno');
    const regrasLista = document.getElementById('regras-violadas-lista');
    scoreElemento.textContent = `${resultado.score}/100 -> ${resultado.status.toUpperCase()}`;
    regrasLista.replaceChildren();

    if (!resultado.alertas || resultado.alertas.length === 0) {
        const item = document.createElement('li');
        item.textContent = 'Nenhuma regra disparada. Transação limpa.';
        regrasLista.appendChild(item);
        return;
    }
    resultado.alertas.forEach(([regra, pontos, detalhe]) => {
        const item = document.createElement('li');
        const titulo = document.createElement('strong');
        titulo.textContent = `${regra} (+${pontos} pts): `;
        item.append(titulo, document.createTextNode(detalhe));
        regrasLista.appendChild(item);
    });
}

function alternarTelasAuth(exibirCadastro) {
    document.getElementById('mensagem-login-erro').textContent = '';
    document.getElementById('mensagem-cadastro-erro').textContent = '';
    document.getElementById('card-login').style.display = exibirCadastro ? 'none' : 'block';
    document.getElementById('card-cadastro').style.display = exibirCadastro ? 'block' : 'none';
}

async function criarConta(evento) {
    evento.preventDefault();
    const dadosCadastro = {
        nome: document.getElementById('nome-cadastro').value.trim(),
        email: document.getElementById('email-cadastro').value.trim(),
        cidade_base: document.getElementById('cidade-cadastro').value.trim(),
        senha: document.getElementById('senha-cadastro').value
    };
    const msgErroDiv = document.getElementById('mensagem-cadastro-erro');
    msgErroDiv.textContent = '';
    try {
        const resposta = await fetch(`${API_BASE_URL}/auth/registrar`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(dadosCadastro)
        });
        const dados = await resposta.json();
        if (!resposta.ok) throw new Error(dados.detail || 'Não foi possível realizar o cadastro.');
        alert(dados.mensagem || 'Conta criada com sucesso!');
        document.getElementById('form-cadastro').reset();
        alternarTelasAuth(false);
    } catch (erro) {
        msgErroDiv.textContent = erro.message;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('form-solicitar-transferencia')?.addEventListener('submit', submeterTransferencia);
    document.getElementById('btn-sincronizar')?.addEventListener('click', sincronizarLogs);
    document.getElementById('form-cadastro')?.addEventListener('submit', criarConta);
    document.getElementById('btn-sair')?.addEventListener('click', sair);
});
