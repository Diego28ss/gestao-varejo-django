// ==========================================
// 📦 MÓDULO DE ESTOQUE E LOGÍSTICA
// ==========================================

let meuModalProduto;
let itensEntrada = [];

// Lê da memória as tags dinâmicas
let tagsFiltroAtivas = JSON.parse(sessionStorage.getItem('tagsFiltroEstoqueJB')) || [];
let linhasMemoria = [];

document.addEventListener("DOMContentLoaded", function () {
    let elProduto = document.getElementById('modalProduto');
    if (elProduto) meuModalProduto = new bootstrap.Modal(elProduto);

    // Limpa a memória se o usuário clicar no botão "Limpar Filtros"
    if (window.location.search.includes('limpar=true')) {
        tagsFiltroAtivas = [];
        sessionStorage.removeItem('tagsFiltroEstoqueJB');
    }

    // ========================================================
    // MAPEAMENTO EM MEMÓRIA (Acontece 1 única vez ao carregar a página)
    // ========================================================
    let linhasDOM = document.querySelectorAll('.linha-produto');
    linhasDOM.forEach(linha => {
        let btn = linha.querySelector('button[onclick="prepararEdicao(this)"]');
        if (btn) {
            let nome = (btn.getAttribute('data-nome') || '').toUpperCase();
            let barras = (btn.getAttribute('data-cod') || '').toUpperCase();
            let interno = (btn.getAttribute('data-cod_interno') || '').toUpperCase();
            let rowMarca = (linha.querySelector('td:nth-child(4) .badge')?.innerText || '').toUpperCase();
            let rowFamilia = (linha.querySelector('td:nth-child(3) .badge')?.innerText || '').toUpperCase();

            linhasMemoria.push({
                elemento: linha,
                textoCompleto: `${nome} ${barras} ${interno} ${rowMarca} ${rowFamilia}`
            });
        }
    });

    if (typeof tagsFiltroAtivas !== 'undefined' && tagsFiltroAtivas.length > 0) {
        if (typeof renderizarTagsNaTela === 'function') renderizarTagsNaTela(true);
    }

    // ========================================================
    // INICIALIZAÇÃO DO FILTRO (SOMENTE AO DAR ENTER)
    // ========================================================
    let inputPesquisa = document.getElementById('pesquisaPdv');
    if (inputPesquisa) {
        inputPesquisa.addEventListener('keyup', function (event) {
            if (event.key === 'Enter') {
                event.preventDefault();

                let valor = this.value.toUpperCase().trim();

                if (valor !== "") {
                    if (typeof tagsFiltroAtivas !== 'undefined' && !tagsFiltroAtivas.includes(valor)) {
                        tagsFiltroAtivas.push(valor);
                        if (typeof renderizarTagsNaTela === 'function') renderizarTagsNaTela(false);
                    }
                    this.value = "";
                }
            }
        });
    }

    // ========================================================
    // ESCUTA ENCOMENDAS DA TELA DE NFE (CRIAR NOVO PRODUTO)
    // ========================================================
    let dadosNfeStr = sessionStorage.getItem('nfe_novo_produto');
    if (dadosNfeStr) {
        let dadosNfe = JSON.parse(dadosNfeStr);
        sessionStorage.removeItem('nfe_novo_produto');

        setTimeout(() => {
            if (typeof abrirModalNovo === 'function') abrirModalNovo();
            setTimeout(() => {
                let formNome = document.getElementById('formNome');
                if (formNome) formNome.value = dadosNfe.nome || '';

                let formCodBarras = document.getElementById('formCodBarras');
                if (formCodBarras) {
                    if (dadosNfe.cod_barras && dadosNfe.cod_barras.toUpperCase() !== 'SEM GTIN') {
                        formCodBarras.value = dadosNfe.cod_barras;
                        document.getElementById('chkSemGtin').checked = false;
                        formCodBarras.readOnly = false;
                        formCodBarras.classList.remove('bg-light');
                    } else {
                        document.getElementById('chkSemGtin').checked = true;
                        formCodBarras.value = 'SEM GTIN';
                        formCodBarras.readOnly = true;
                        formCodBarras.classList.add('bg-light');
                    }
                }

                let formCodFornVis = document.getElementById('formCodFornVisual');
                let formCodFornHid = document.getElementById('formCodFornHidden');
                if (formCodFornVis && formCodFornHid) {
                    formCodFornVis.value = dadosNfe.cod_forn || '---';
                    formCodFornHid.value = dadosNfe.cod_forn || '';
                }

                let formPrecoCusto = document.getElementById('formPrecoCusto');
                if (formPrecoCusto) formPrecoCusto.value = dadosNfe.custo || '';

                let formNcm = document.getElementById('formNcm');
                if (formNcm && dadosNfe.ncm) formNcm.value = dadosNfe.ncm;

                let formUnidade = document.getElementById('formUnidade');
                if (formUnidade && dadosNfe.unidade) {
                    formUnidade.value = dadosNfe.unidade.toUpperCase();
                }

                if (typeof window.mostrarAviso === "function") {
                    window.mostrarAviso('Dados da NFe importados! Complete CSOSN, Marca e Família para salvar.', 'sucesso');
                }
            }, 400);
        }, 500);
    }

    // ========================================================
    // 🚀 SALVAMENTO SILENCIOSO DE PRODUTOS (SEM F5 VIA AJAX)
    // ========================================================
    const formProduto = document.getElementById('formSalvarProdutoAJAX');
    if (formProduto) {
        formProduto.addEventListener('submit', function (e) {
            e.preventDefault();

            let formData = new FormData(this);
            let btnSalvar = this.querySelector('button[type="submit"]');
            let txtOriginal = btnSalvar.innerHTML;

            btnSalvar.innerHTML = "⏳ SALVANDO...";
            btnSalvar.disabled = true;

            fetch(this.action, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
                .then(res => res.json())
                .then(data => {
                    if (data.sucesso) {
                        window.mostrarAviso(data.mensagem, "sucesso");

                        let modalObj = bootstrap.Modal.getInstance(document.getElementById('modalProduto'));
                        if (modalObj) modalObj.hide();

                        if (data.is_novo) {
                            setTimeout(() => {
                                window.mostrarAviso("Novo produto cadastrado! Atualize a página para vê-lo na lista.", "sucesso");
                            }, 2000);
                        } else {
                            let p = data.produto;
                            let nomeEl = document.getElementById('nome-prod-' + p.id);
                            let subEl = document.getElementById('sub-prod-' + p.id);
                            let custoEl = document.getElementById('td-custo-' + p.id);
                            let vendaEl = document.getElementById('td-venda-' + p.id);
                            let btnEditar = document.getElementById('btn-editar-' + p.id);

                            if (nomeEl) nomeEl.innerText = p.nome;
                            if (subEl) {
                                let badgeGerado = p.codigo_barras_gerado
                                    ? ' <span class="badge bg-info text-dark" style="font-size: 0.65rem;" title="Código interno gerado pelo sistema">Gerado</span>'
                                    : '';
                                subEl.innerHTML = `Barras: ${p.cod_barras}${badgeGerado} | Int: ${p.cod_interno}`;
                            }
                            if (custoEl) custoEl.innerText = 'R$ ' + p.preco_custo;
                            if (vendaEl) vendaEl.innerText = 'R$ ' + p.preco_venda;

                            if (btnEditar) {
                                btnEditar.setAttribute('data-nome', p.nome);
                                btnEditar.setAttribute('data-cod', p.cod_barras === '---' ? '' : p.cod_barras);
                                btnEditar.setAttribute('data-cod_gerado', p.codigo_barras_gerado ? 'true' : 'false');
                                btnEditar.setAttribute('data-custo', p.preco_custo);
                                btnEditar.setAttribute('data-venda', p.preco_venda);
                            }
                        }
                    } else {
                        window.mostrarAviso("Erro: " + data.erro, "erro");
                    }
                })
                .catch(err => {
                    console.error(err);
                    window.mostrarAviso("Falha de conexão com o servidor ao salvar o produto.", "erro");
                })
                .finally(() => {
                    btnSalvar.innerHTML = txtOriginal;
                    btnSalvar.disabled = false;
                });
        });
    }
});


// ==========================================
// 🧠 FILTRO INTELIGENTE E SUPER RÁPIDO (COM MEMÓRIA)
// ==========================================

function renderizarTagsNaTela(isInitialLoad = false) {
    let container = document.getElementById('containerTagsPdv');
    if (!container) return;

    sessionStorage.setItem('tagsFiltroEstoqueJB', JSON.stringify(tagsFiltroAtivas));

    let html = "";
    tagsFiltroAtivas.forEach(function (tag, index) {
        html += `
            <span class="badge text-white px-3 py-2 shadow-sm d-flex align-items-center gap-2" 
                  style="background-color: #0D1B4C; font-size: 0.85rem; border-left: 4px solid #4CAF50;">
                <i class="bi bi-tag-fill"></i> ${tag}
                <i class="bi bi-x-circle ms-1" style="cursor: pointer; color: #ff4d4d;" onclick="removerTagFiltro(${index})"></i>
            </span>
        `;
    });

    let tagsAntigas = container.innerHTML.match(/<span class="badge bg-primary.*?<\/span>/g);
    container.innerHTML = (tagsAntigas ? tagsAntigas.join('') : '') + html;

    executarFiltragemInteligente(isInitialLoad);
}

function removerTagFiltro(index) {
    tagsFiltroAtivas.splice(index, 1);
    renderizarTagsNaTela(false);
    document.getElementById('pesquisaPdv').focus();
}

function executarFiltragemInteligente(isInitialLoad = false) {
    let inputBusca = document.getElementById('pesquisaPdv');

    if (inputBusca && !isInitialLoad) inputBusca.style.opacity = '0.5';

    const acaoFiltrar = () => {
        let visiveis = 0;

        linhasMemoria.forEach(function (linhaObj) {
            let passaTags = true;
            if (tagsFiltroAtivas.length > 0) {
                passaTags = tagsFiltroAtivas.every(tag => {
                    let palavrasTag = tag.split(/\s+/);
                    return palavrasTag.every(pal => linhaObj.textoCompleto.includes(pal));
                });
            }

            if (passaTags) {
                linhaObj.elemento.style.display = "";
                visiveis++;
            } else {
                linhaObj.elemento.style.display = "none";
            }
        });

        if (inputBusca && !isInitialLoad) inputBusca.style.opacity = '1';

        let linhaVazia = document.getElementById('linhaVazia');
        let linhaNenhum = document.getElementById('linhaNenhumResultado');

        if (visiveis === 0) {
            if (linhaNenhum) linhaNenhum.style.display = "";
            if (linhaVazia) linhaVazia.style.display = "none";
        } else {
            if (linhaNenhum) linhaNenhum.style.display = "none";
            if (linhaVazia) linhaVazia.style.display = "none";
        }
    };

    if (isInitialLoad) {
        acaoFiltrar();
    } else {
        setTimeout(acaoFiltrar, 10);
    }
}


// ==========================================
// 🏭 CONTROLE DE PRODUTOS E CÓDIGO DE BARRAS
// ==========================================
async function gerarCodigoBarrasSistema() {
    const btn = document.getElementById('btnGerarCodBarras');
    const inputBarras = document.getElementById('formCodBarras');
    const chkSemGtin = document.getElementById('chkSemGtin');
    const hiddenGerado = document.getElementById('formCodBarrasGeradoHidden');
    const badgeGerado = document.getElementById('badgeCodGerado');

    if (btn) btn.disabled = true;
    try {
        const res = await fetch('/api/gerar-codigo-barras/');
        const data = await res.json();
        if (data.sucesso && data.codigo) {
            if (chkSemGtin) chkSemGtin.checked = false;
            inputBarras.value = data.codigo;
            inputBarras.readOnly = true;
            inputBarras.classList.add('bg-light', 'fw-bold', 'text-primary');
            if (hiddenGerado) hiddenGerado.value = 'true';
            if (badgeGerado) badgeGerado.classList.remove('d-none');
            if (typeof window.mostrarAviso === 'function') {
                window.mostrarAviso(`Código de barras interno ${data.codigo} gerado e fixado!`, 'sucesso');
            }
        }
    } catch (e) {
        alert('Erro ao gerar código de barras.');
    } finally {
        if (btn) btn.disabled = false;
    }
}

function aoDigitarCodBarras() {
    const hiddenGerado = document.getElementById('formCodBarrasGeradoHidden');
    const badgeGerado = document.getElementById('badgeCodGerado');
    if (hiddenGerado) hiddenGerado.value = 'false';
    if (badgeGerado) badgeGerado.classList.add('d-none');
}

function toggleSemGtin() {
    let chk = document.getElementById('chkSemGtin');
    let inputBarras = document.getElementById('formCodBarras');
    let hiddenGerado = document.getElementById('formCodBarrasGeradoHidden');
    let badgeGerado = document.getElementById('badgeCodGerado');
    if (!chk || !inputBarras) return;

    if (chk.checked) {
        inputBarras.value = 'SEM GTIN';
        inputBarras.readOnly = true;
        inputBarras.classList.add('bg-light');
        inputBarras.classList.remove('fw-bold', 'text-primary');
        if (hiddenGerado) hiddenGerado.value = 'false';
        if (badgeGerado) badgeGerado.classList.add('d-none');
    } else {
        if (inputBarras.value === 'SEM GTIN') inputBarras.value = '';
        inputBarras.readOnly = false;
        inputBarras.classList.remove('bg-light', 'fw-bold', 'text-primary');
        if (hiddenGerado) hiddenGerado.value = 'false';
        if (badgeGerado) badgeGerado.classList.add('d-none');
    }
}

function toggleCamposTintometrico() {
    let chkBase = document.getElementById('chkProdutoBase');
    let divBase = document.getElementById('divCamposTintometrico');
    if (!chkBase || !divBase) return;

    let selBase = document.getElementById('formBaseTintometrica');
    let selTam = document.getElementById('formTamanhoTintometrico');
    let chkCorante = document.getElementById('chkProdutoCorante');

    if (chkBase.checked) {
        divBase.style.display = 'block';
        if (selBase) selBase.required = true;
        if (selTam) selTam.required = true;

        if (chkCorante) {
            chkCorante.checked = false;
            toggleCamposCorante(true);
        }
    } else {
        divBase.style.display = 'none';
        if (selBase) selBase.required = false;
        if (selTam) selTam.required = false;
    }
}

function toggleCamposCorante(preventLoop = false) {
    let chkCorante = document.getElementById('chkProdutoCorante');
    let divCorante = document.getElementById('divCamposCorante');
    if (!chkCorante || !divCorante) return;

    let selCorante = document.getElementById('formCoranteTintometrico');
    let chkBase = document.getElementById('chkProdutoBase');

    if (chkCorante.checked) {
        divCorante.style.display = 'block';
        if (selCorante) selCorante.required = true;

        if (!preventLoop && chkBase) {
            chkBase.checked = false;
            toggleCamposTintometrico();
        }
    } else {
        divCorante.style.display = 'none';
        if (selCorante) selCorante.required = false;
    }
}

function aplicarOrdenacao(campo, ordem) {
    let tbody = document.querySelector('#tabelaEstoque tbody');
    if (!tbody) return;

    let linhasArray = Array.from(tbody.querySelectorAll('.linha-produto'));

    linhasArray.sort((a, b) => {
        let btnA = a.querySelector('button[onclick="prepararEdicao(this)"]');
        let btnB = b.querySelector('button[onclick="prepararEdicao(this)"]');
        if (!btnA || !btnB) return 0;

        let valA = 0, valB = 0;

        if (campo === 'custo') {
            valA = parseFloat(btnA.getAttribute('data-custo').replace(',', '.')) || 0;
            valB = parseFloat(btnB.getAttribute('data-custo').replace(',', '.')) || 0;
        } else if (campo === 'venda') {
            valA = parseFloat(btnA.getAttribute('data-venda').replace(',', '.')) || 0;
            valB = parseFloat(btnB.getAttribute('data-venda').replace(',', '.')) || 0;
        } else if (campo === 'estoque') {
            valA = parseFloat(btnA.getAttribute('data-estoque')) || 0;
            valB = parseFloat(btnB.getAttribute('data-estoque')) || 0;
        }

        return ordem === 'asc' ? valA - valB : valB - valA;
    });

    linhasArray.forEach(linha => tbody.appendChild(linha));

    let linhaVazia = document.getElementById('linhaVazia');
    let linhaNenhum = document.getElementById('linhaNenhumResultado');
    if (linhaVazia) tbody.appendChild(linhaVazia);
    if (linhaNenhum) tbody.appendChild(linhaNenhum);
}

// ==========================================
// 💰 MODAIS E PRECIFICAÇÃO
// ==========================================
function calcularVenda() {
    let elCusto = document.getElementById('formPrecoCusto');
    let elMargem = document.getElementById('formMargemLucro');
    if (!elCusto || !elMargem) return;

    let custo = parseFloat(elCusto.value.replace(',', '.')) || 0;
    let margem = parseFloat(elMargem.value.replace(',', '.')) || 0;
    let venda = custo + (custo * (margem / 100));
    document.getElementById('formPrecoVenda').value = venda.toFixed(2).replace('.', ',');
}

function calcularMargem() {
    let elCusto = document.getElementById('formPrecoCusto');
    let elVenda = document.getElementById('formPrecoVenda');
    if (!elCusto || !elVenda) return;

    let custo = parseFloat(elCusto.value.replace(',', '.')) || 0;
    let venda = parseFloat(elVenda.value.replace(',', '.')) || 0;

    if (custo > 0) {
        let margem = ((venda - custo) / custo) * 100;
        document.getElementById('formMargemLucro').value = margem.toFixed(2).replace('.', ',');
    } else if (venda > 0 && custo === 0) {
        document.getElementById('formMargemLucro').value = "100,00";
    } else {
        document.getElementById('formMargemLucro').value = "0,00";
    }
}

function abrirModalNovo() {
    document.getElementById('modalTitulo').innerText = "📦 Novo Produto";
    document.getElementById('formId').value = "";
    document.getElementById('formNome').value = "";

    document.getElementById('formCodBarras').value = "";
    document.getElementById('chkSemGtin').checked = false;
    document.getElementById('formCodBarras').readOnly = false;
    document.getElementById('formCodBarras').classList.remove('bg-light', 'fw-bold', 'text-primary');
    document.getElementById('formCodBarrasGeradoHidden').value = "false";
    document.getElementById('badgeCodGerado').classList.add('d-none');

    const campoCodInterno = document.getElementById('formCodInterno');
    campoCodInterno.value = "";
    campoCodInterno.placeholder = "Automático";
    campoCodInterno.readOnly = true;

    document.getElementById('formCodFornVisual').value = "---";
    document.getElementById('formCodFornHidden').value = "";

    document.getElementById('formPrecoCusto').value = "0,00";
    document.getElementById('formMargemLucro').value = "0,00";
    document.getElementById('formPrecoVenda').value = "0,00";

    document.getElementById('formMarca').value = "";
    document.getElementById('formFamilia').value = "";
    document.getElementById('formUnidade').value = "";
    document.getElementById('formStatus').value = "ATIVO";
    document.getElementById('formEstoque').value = "0";

    document.getElementById('formOrigem').value = "0";
    document.getElementById('formNcm').value = "";
    document.getElementById('formCest').value = "";
    document.getElementById('formCsosn').value = "";
    document.getElementById('formCfop').value = "";

    // Blindagem caso o Módulo Tintométrico esteja desligado/travado
    let chkBase = document.getElementById('chkProdutoBase');
    if (chkBase) {
        chkBase.checked = false;
        let selBase = document.getElementById('formBaseTintometrica');
        let selTam = document.getElementById('formTamanhoTintometrico');
        if (selBase) selBase.value = "";
        if (selTam) selTam.value = "";
        toggleCamposTintometrico();
    }

    let chkCorante = document.getElementById('chkProdutoCorante');
    if (chkCorante) {
        chkCorante.checked = false;
        let selCorante = document.getElementById('formCoranteTintometrico');
        if (selCorante) selCorante.value = "";
        toggleCamposCorante();
    }

    if (meuModalProduto) meuModalProduto.show();
}

function prepararEdicao(botao) {
    document.getElementById('modalTitulo').innerText = "✏️ Editar Produto";

    document.getElementById('formId').value = botao.getAttribute('data-id');
    document.getElementById('formNome').value = botao.getAttribute('data-nome');

    let codBarras = botao.getAttribute('data-cod');
    let codGerado = botao.getAttribute('data-cod_gerado') === 'true';
    document.getElementById('formCodBarras').value = codBarras;
    document.getElementById('formCodBarrasGeradoHidden').value = codGerado ? "true" : "false";

    if (codBarras === 'SEM GTIN') {
        document.getElementById('chkSemGtin').checked = true;
        document.getElementById('formCodBarras').readOnly = true;
        document.getElementById('formCodBarras').classList.add('bg-light');
        document.getElementById('formCodBarras').classList.remove('fw-bold', 'text-primary');
        document.getElementById('badgeCodGerado').classList.add('d-none');
    } else if (codGerado) {
        document.getElementById('chkSemGtin').checked = false;
        document.getElementById('formCodBarras').readOnly = true;
        document.getElementById('formCodBarras').classList.add('bg-light', 'fw-bold', 'text-primary');
        document.getElementById('badgeCodGerado').classList.remove('d-none');
    } else {
        document.getElementById('chkSemGtin').checked = false;
        document.getElementById('formCodBarras').readOnly = false;
        document.getElementById('formCodBarras').classList.remove('bg-light', 'fw-bold', 'text-primary');
        document.getElementById('badgeCodGerado').classList.add('d-none');
    }

    let codInterno = botao.getAttribute('data-cod_interno');
    const campoCodInterno = document.getElementById('formCodInterno');
    campoCodInterno.value = codInterno || "---";
    campoCodInterno.readOnly = true;

    let codForn = botao.getAttribute('data-cod_forn');
    document.getElementById('formCodFornVisual').value = codForn || "---";
    document.getElementById('formCodFornHidden').value = codForn || "";

    document.getElementById('formPrecoCusto').value = botao.getAttribute('data-custo').replace('.', ',');
    document.getElementById('formMargemLucro').value = botao.getAttribute('data-margem').replace('.', ',');
    document.getElementById('formPrecoVenda').value = botao.getAttribute('data-venda').replace('.', ',');
    document.getElementById('formMarca').value = botao.getAttribute('data-marca');
    document.getElementById('formFamilia').value = botao.getAttribute('data-familia');

    let status = botao.getAttribute('data-status');
    document.getElementById('formStatus').value = status ? status : "ATIVO";

    document.getElementById('formEstoque').value = botao.getAttribute('data-estoque');
    document.getElementById('formUnidade').value = botao.getAttribute('data-unidade');

    let origemProduto = botao.getAttribute('data-origem');
    document.getElementById('formOrigem').value = origemProduto ? origemProduto : "0";

    document.getElementById('formNcm').value = botao.getAttribute('data-ncm');
    document.getElementById('formCest').value = botao.getAttribute('data-cest');

    let csosn = botao.getAttribute('data-csosn');
    document.getElementById('formCsosn').value = csosn ? csosn : "";

    let cfop = botao.getAttribute('data-cfop');
    document.getElementById('formCfop').value = cfop ? cfop : "";

    // Blindagem caso o Módulo Tintométrico esteja desligado/travado
    let chkBase = document.getElementById('chkProdutoBase');
    if (chkBase) {
        let selBase = document.getElementById('formBaseTintometrica');
        let selTam = document.getElementById('formTamanhoTintometrico');
        if (window.MAPA_VINCULOS && codInterno && window.MAPA_VINCULOS[codInterno]) {
            let vinculoBase = window.MAPA_VINCULOS[codInterno];
            chkBase.checked = true;
            if (selBase) selBase.value = vinculoBase.base;
            if (selTam) selTam.value = vinculoBase.tamanho;
        } else {
            chkBase.checked = false;
            if (selBase) selBase.value = "";
            if (selTam) selTam.value = "";
        }
        toggleCamposTintometrico();
    }

    let chkCorante = document.getElementById('chkProdutoCorante');
    if (chkCorante) {
        let selCorante = document.getElementById('formCoranteTintometrico');
        if (window.MAPA_VINCULOS_PIGMENTOS && codInterno && window.MAPA_VINCULOS_PIGMENTOS[codInterno]) {
            chkCorante.checked = true;
            if (selCorante) selCorante.value = window.MAPA_VINCULOS_PIGMENTOS[codInterno];
        } else {
            chkCorante.checked = false;
            if (selCorante) selCorante.value = "";
        }
        toggleCamposCorante(true);
    }

    if (meuModalProduto) meuModalProduto.show();
}

// ==========================================
// 🚀 ENTRADA DE CARGA (BIPADOR)
// ==========================================
function processarBip(event, codigoBruto) {
    if (event.key === "Enter") {
        let codigoLimpo = codigoBruto.trim();
        if (codigoLimpo === "") return;

        let urlSegura = `/api/produto-por-codigo/?codigo=${codigoLimpo}&_nocache=${Date.now()}`;

        fetch(urlSegura)
            .then(res => {
                if (!res.ok) throw new Error("Erro na rota");
                return res.json();
            })
            .then(data => {
                if (data.status === 'ok') {
                    let item = itensEntrada.find(i => i.id === data.id);
                    if (item) {
                        item.qtd++;
                    } else {
                        itensEntrada.push({ id: data.id, nome: data.nome, codigo: codigoLimpo, qtd: 1 });
                    }
                    document.getElementById('bipador').value = '';
                    renderListaCarga();
                } else {
                    window.mostrarAviso(`O servidor não encontrou o produto! Código: "${codigoLimpo}"`, 'erro');
                    document.getElementById('bipador').value = '';
                }
            })
            .catch(error => window.mostrarAviso("Erro de conexão ao buscar o produto.", 'erro'));
    }
}

function renderListaCarga() {
    let html = '';
    itensEntrada.forEach(i => {
        html += `
        <tr>
            <td class="align-middle">${i.codigo}</td>
            <td class="text-start align-middle">${i.nome}</td>
            <td class="fw-bold text-success text-center align-middle" style="font-size: 1.2rem;">${i.qtd}</td>
            <td class="text-center align-middle">
                <button class="btn btn-sm btn-warning fw-bold shadow-sm me-1" onclick="editarQuantidadeCarga(${i.id}, '${i.nome.replace(/'/g, "\\'")}')" title="Editar Quantidade">✏️</button>
                <button class="btn btn-sm btn-danger fw-bold shadow-sm" onclick="removerItemCarga(${i.id}, '${i.nome.replace(/'/g, "\\'")}')" title="Excluir Produto">🗑️</button>
            </td>
        </tr>`;
    });
    document.getElementById('listaEntrada').innerHTML = html;
}

function editarQuantidadeCarga(idProduto, nomeProduto) {
    let item = itensEntrada.find(i => i.id === idProduto);
    if (item) {
        let novaQtd = prompt(`Digite a nova quantidade para:\n📦 ${nomeProduto}`, item.qtd);
        if (novaQtd !== null && novaQtd.trim() !== "") {
            let qtdConvertida = parseInt(novaQtd);
            if (qtdConvertida > 0) {
                item.qtd = qtdConvertida;
                renderListaCarga();
            } else {
                window.mostrarAviso("A quantidade deve ser maior que zero!", 'aviso');
            }
        }
    }
}

function removerItemCarga(idProduto, nomeProduto) {
    if (confirm(`Tem certeza que deseja remover "${nomeProduto}" da lista de entrada?`)) {
        itensEntrada = itensEntrada.filter(i => i.id !== idProduto);
        renderListaCarga();
    }
}

function prepararConferencia() {
    if (itensEntrada.length === 0) {
        window.mostrarAviso("Bipe algum produto antes de conferir!", 'aviso');
        return;
    }

    let html = '';
    let totalFisico = 0;

    itensEntrada.forEach(i => {
        html += `<tr><td>${i.codigo}</td><td class="text-start">${i.nome}</td><td class="fw-bold text-center">${i.qtd}</td></tr>`;
        totalFisico += i.qtd;
    });
    document.getElementById('listaConferencia').innerHTML = html;
    document.getElementById('totalItensBadge').innerText = totalFisico;

    let agora = new Date();
    document.getElementById('dataHoraAtual').innerText = agora.toLocaleString('pt-BR');

    var myModal = new bootstrap.Modal(document.getElementById('modalConferencia'));
    myModal.show();
}

function confirmarEfetivacao() {
    if (!window.CSRF_TOKEN) {
        window.mostrarAviso("Erro de segurança: Token CSRF não encontrado. Atualize a página e tente novamente.", 'erro');
        return;
    }

    let btn = document.getElementById('btnConfirmar');
    btn.disabled = true;
    btn.innerText = "⏳ Salvando...";

    fetch(`/api/efetivar-entrada/?_nocache=${Date.now()}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': window.CSRF_TOKEN },
        body: JSON.stringify({ itens: itensEntrada })
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'sucesso') {
                window.mostrarAviso("Estoque atualizado com sucesso!", 'sucesso');
                itensEntrada = [];
                renderListaCarga();

                var modalEl = document.getElementById('modalConferencia');
                var modalObj = bootstrap.Modal.getInstance(modalEl);
                modalObj.hide();

                btn.disabled = false;
                btn.innerText = "✅ Confirmar Entrada no Estoque";
            } else {
                window.mostrarAviso("Erro ao salvar: " + data.mensagem, 'erro');
                btn.disabled = false;
                btn.innerText = "✅ Confirmar Entrada no Estoque";
            }
        })
        .catch(error => {
            window.mostrarAviso("Erro ao tentar salvar no banco de dados.", 'erro');
            btn.disabled = false;
            btn.innerText = "✅ Confirmar Entrada no Estoque";
        });
}

function abrirAvisoProduto(id, aviso) {
    let modal = new bootstrap.Modal(document.getElementById('modalAvisoProduto'));
    let headerText = document.querySelector('#modalAvisoProduto .modal-title');
    let footer = document.querySelector('#modalAvisoProduto .modal-footer');

    if (aviso.startsWith('BAIXA_CUSTO|')) {
        let partes = aviso.split('|');
        let custoAntigo = parseFloat(partes[1]).toFixed(2).replace('.', ',');
        let novoCusto = parseFloat(partes[2]).toFixed(2).replace('.', ',');

        let nomeProd = document.getElementById('nome-prod-' + id).innerText;

        headerText.innerHTML = '<i class="bi bi-arrow-down-circle-fill"></i> Queda de Custo na NFe';
        document.getElementById('avisoProdNome').innerText = nomeProd;
        document.getElementById('textoAvisoProduto').innerText = `O preço de custo de R$ ${custoAntigo} foi para R$ ${novoCusto} na última NFe de entrada do fornecedor.\n\nDeseja continuar com o custo cadastrado ou atualizar para o novo valor?`;

        document.getElementById('avisoProdId').value = id;
        document.getElementById('avisoNovoCusto').value = partes[2];

        footer.innerHTML = `
            <button class="btn btn-outline-secondary fw-bold px-3 py-2 w-100" style="max-width: 200px;" onclick="resolverCusto(false)">Manter Custo Atual</button>
            <button class="btn btn-success fw-bold px-3 py-2 w-100 shadow-sm" style="max-width: 200px;" onclick="resolverCusto(true)">Atualizar Custo</button>
        `;

        modal.show();
    } else {
        headerText.innerHTML = '<i class="bi bi-bell-fill"></i> Aviso de Reajuste Automático';
        document.getElementById('avisoProdNome').innerText = "Atenção ao Histórico";
        document.getElementById('textoAvisoProduto').innerText = aviso;

        footer.innerHTML = '<button class="btn btn-warning fw-bold text-dark px-4" data-bs-dismiss="modal">Entendido</button>';

        modal.show();
    }
}

function resolverCusto(atualizar) {
    let id = document.getElementById('avisoProdId').value;
    let btnSucesso = document.querySelector('#modalAvisoProduto .btn-success');
    let btnManter = document.querySelector('#modalAvisoProduto .btn-outline-secondary');

    let textoOriginal = btnSucesso.innerHTML;
    btnSucesso.innerHTML = "⏳ Processando...";
    btnSucesso.disabled = true;
    btnManter.disabled = true;

    fetch('/api/resolver-alerta-custo/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': window.CSRF_TOKEN },
        body: JSON.stringify({ produto_id: id, atualizar: atualizar })
    })
        .then(res => res.json())
        .then(data => {
            if (data.sucesso) {
                let celulaAlerta = document.getElementById('celula-alerta-' + id);
                if (celulaAlerta) celulaAlerta.innerHTML = '<span class="text-muted">-</span>';

                if (atualizar) {
                    let novoCusto = parseFloat(document.getElementById('avisoNovoCusto').value);
                    let btnEditar = document.getElementById('btn-editar-' + id);
                    let margem = parseFloat(btnEditar.getAttribute('data-margem'));

                    let novaVenda = novoCusto + (novoCusto * (margem / 100));

                    document.getElementById('td-custo-' + id).innerText = 'R$ ' + novoCusto.toFixed(2).replace('.', ',');
                    document.getElementById('td-venda-' + id).innerText = 'R$ ' + novaVenda.toFixed(2).replace('.', ',');

                    btnEditar.setAttribute('data-custo', novoCusto.toFixed(2).replace('.', ','));
                    btnEditar.setAttribute('data-venda', novaVenda.toFixed(2).replace('.', ','));
                }

                let modalObj = bootstrap.Modal.getInstance(document.getElementById('modalAvisoProduto'));
                if (modalObj) modalObj.hide();

                window.mostrarAviso(atualizar ? "Custo e Venda atualizados com sucesso!" : "Custo mantido e aviso removido.", "sucesso");
            } else {
                window.mostrarAviso("Erro: " + data.erro, "erro");
            }
        })
        .catch(err => {
            window.mostrarAviso("Falha de conexão com o servidor.", "erro");
        })
        .finally(() => {
            btnSucesso.innerHTML = textoOriginal;
            btnSucesso.disabled = false;
            btnManter.disabled = false;
        });
}
