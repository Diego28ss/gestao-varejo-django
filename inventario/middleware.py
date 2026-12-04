from django.shortcuts import redirect
from django.contrib import messages
from inventario.models.configuracoes import ConfiguracaoSistema


class ControleModulosMiddleware:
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

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # Ignora APIs internas e usuário DEV
        if request.session.get('perfil_usuario') != 'DEV':
            eh_tinto = any(path.startswith(r) for r in self.ROTAS_TINTOMETRICO)
            eh_fiscal = any(path.startswith(r) for r in self.ROTAS_FISCAL)

            if eh_tinto or eh_fiscal:
                try:
                    config = ConfiguracaoSistema.objects.first()
                except Exception:
                    config = None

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
    