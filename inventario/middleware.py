from django.shortcuts import redirect
from django.contrib import messages
from django.http import JsonResponse
from inventario.models.configuracoes import ConfiguracaoSistema
from inventario.models.produtos import get_inventario_geral_ativo


class ControleModulosMiddleware:
    ROTAS_LIVRES_BLOQUEIO = (
        '/static/',
        '/media/',
        '/admin/',
        '/logout/',
        '/api/dev/destravar-sistema/',
    )

    ROTAS_TINTOMETRICO = (
        '/tintometricopainel/',
    )
    ROTAS_FISCAL = (
        '/gerenciapainel/centrofiscal/',
        '/emitirnota/',
        '/consultanfe/',
        '/consultanfce/',
        '/devolucoes/',
    )

    # Rotas bloqueadas automaticamente enquanto houver Inventário Geral EM_ANDAMENTO
    ROTAS_BLOQUEADAS_INVENTARIO_GERAL = (
        # Frente de Caixa (PDV) e Lobby de Caixas
        '/pdv/',
        '/painelpdv/',
        '/api/salvar-venda/',
        '/api/abrir-caixa/',
        '/api/fechar-caixa/',
        '/api/sangria-caixa/',
        '/api/retomar-caixa/',
        # Retaguarda de Pedidos
        '/paineldepedidos/',
        '/paineldepedidos_alias/',
        '/gerarpedido/',
        '/novopedido/',
        '/api/pdv/',
        '/api/pedidos/',
        # Movimentações de Estoque, NFe, Devolução e Inventário Rotativo
        '/estoquepainel/entrada-carga/',
        '/estoquepainel/acerto-estoque/',
        '/estoquepainel/inventario-sessao/',
        '/api/importar-xml/',
        '/api/efetivar-nfe/',
        '/api/estornar-nfe/',
        '/api/processar-acerto-estoque/',
        '/api/fiscal/emitir-devolucao/',
        '/api/inventario/',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # 0. Trava Global de Licenciamento / Pagamento
        try:
            config = ConfiguracaoSistema.objects.first()
            licenca_info = config.status_licenca() if config else {'status': 'SEM_DATA', 'manual': False, 'motivo': None, 'vencimento': None, 'dias_restantes': None}
        except Exception:
            config = None
            licenca_info = {'status': 'SEM_DATA', 'manual': False, 'motivo': None, 'vencimento': None, 'dias_restantes': None}

        request.licenca_info = licenca_info

        if licenca_info.get('status') == 'BLOQUEADO':
            eh_rota_livre = (path == '/' or any(path.startswith(r) for r in self.ROTAS_LIVRES_BLOQUEIO))
            if not eh_rota_livre:
                msg_bloqueio = licenca_info.get('motivo') or "Sistema bloqueado. Entre em contato com o desenvolvedor."
                if path.startswith('/api/'):
                    return JsonResponse({
                        'sucesso': False,
                        'status': 'erro',
                        'erro': msg_bloqueio,
                        'mensagem': msg_bloqueio,
                        'sistema_bloqueado': True,
                    }, status=402)

                # Encerra a sessão para evitar loop infinito entre '/' e '/painel/'
                if request.session.get('usuario_id') or request.session.get('perfil_usuario'):
                    request.session.flush()
                return redirect('login')

            # Se acessar '/' com sessão antiga ainda ativa enquanto bloqueado, limpa a sessão
            if path == '/' and (request.session.get('usuario_id') or request.session.get('perfil_usuario')):
                request.session.flush()

        # 1. Trava Global de Inventário Geral (aplica-se a TODOS os usuários da loja)
        # Mantém rotas /api/inventario-geral/ e /estoquepainel/inventario-geral/ totalmente livres
        if not path.startswith('/api/inventario-geral/') and not path.startswith('/estoquepainel/inventario-geral/'):
            if any(path.startswith(r) for r in self.ROTAS_BLOQUEADAS_INVENTARIO_GERAL):
                try:
                    inv_geral = get_inventario_geral_ativo()
                except Exception:
                    inv_geral = None

                if inv_geral:
                    msg_bloqueio = (
                        f"🔒 Operação bloqueada: o Inventário Geral #{inv_geral.id} está EM ANDAMENTO. "
                        f"Vendas, pedidos e movimentações de estoque estão suspensos até a conclusão da contagem."
                    )
                    if path.startswith('/api/'):
                        return JsonResponse({
                            'sucesso': False,
                            'status': 'erro',
                            'erro': msg_bloqueio,
                            'mensagem': msg_bloqueio,
                            'bloqueio_inventario_geral': True,
                            'inventario_geral_id': inv_geral.id,
                        }, status=423)

                    messages.error(request, msg_bloqueio)
                    return redirect('painel_principal')

        # 2. Controle de Módulos Contratados (ignora usuário DEV)
        if request.session.get('perfil_usuario') != 'DEV':
            eh_tinto = any(path.startswith(r) for r in self.ROTAS_TINTOMETRICO)
            eh_fiscal = any(path.startswith(r) for r in self.ROTAS_FISCAL)

            if eh_tinto or eh_fiscal:
                if eh_tinto:
                    status = getattr(config, 'status_modulo_tintometrico', 'DESLIGADO') if config else 'DESLIGADO'
                    if status == 'DESLIGADO':
                        messages.warning(request, "O Módulo Tintométrico está desativado para esta loja.")
                        return redirect('painel_principal')
                    elif status == 'TRAVADO':
                        messages.warning(
                            request,
                            "🔒 Módulo Tintométrico bloqueado no plano atual. Entre em contato com o suporte/desenvolvedor para liberar."
                        )
                        return redirect('painel_principal')

                if eh_fiscal:
                    status = getattr(config, 'status_modulo_fiscal', 'ATIVO') if config else 'ATIVO'
                    if status == 'DESLIGADO':
                        messages.warning(request, "O Módulo Fiscal está desativado para esta loja.")
                        return redirect('painel_principal')
                    elif status == 'TRAVADO':
                        messages.warning(
                            request,
                            "🔒 Módulo Fiscal bloqueado no plano atual. Entre em contato com o suporte/desenvolvedor para liberar."
                        )
                        return redirect('painel_principal')

        return self.get_response(request)
    