from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from inventario.models.configuracoes import LojaFilial, ConfiguracaoSistema
from inventario.models import ConfiguracaoEmissor
from datetime import datetime
from django.http import JsonResponse
from inventario.models.pessoas import Usuarios
from django.utils import timezone





def tela_painel_dev(request):
    if request.session.get('perfil_usuario') != 'DEV':
        messages.error(request, "⚠️ Acesso Negado: Área de sistema restrita a Desenvolvedores.")
        return redirect('painel_principal')

    lojas = LojaFilial.objects.all().order_by('id')
    emissor = ConfiguracaoEmissor.objects.first()
    config, _ = ConfiguracaoSistema.objects.get_or_create(id=1)
    licenca_info = config.status_licenca()

    return render(request, 'inventario/painel_dev.html', {
        'lojas': lojas,
        'emissor': emissor,
        'config': config,
        'licenca_info': licenca_info,
        'data_hoje': timezone.localdate().strftime('%Y-%m-%d'),
    })



def salvar_modulos_dev(request):
    if request.method == 'POST':
        if request.session.get('perfil_usuario') != 'DEV':
            return redirect('painel_principal')

        status_tinto = request.POST.get('status_modulo_tintometrico', 'DESLIGADO').strip().upper()
        status_fiscal = request.POST.get('status_modulo_fiscal', 'ATIVO').strip().upper()

        estados_validos = {'ATIVO', 'DESLIGADO', 'TRAVADO'}
        if status_tinto not in estados_validos:
            status_tinto = 'DESLIGADO'
        if status_fiscal not in estados_validos:
            status_fiscal = 'ATIVO'

        config, _ = ConfiguracaoSistema.objects.get_or_create(id=1)
        config.status_modulo_tintometrico = status_tinto
        config.modulo_tintometrico_ativo = (status_tinto == 'ATIVO')
        config.status_modulo_fiscal = status_fiscal
        config.save()

        messages.success(
            request,
            f"Módulos atualizados! Tintométrico: {status_tinto} | Fiscal: {status_fiscal}"
        )

    return redirect('tela_painel_dev')


def salvar_loja(request):
    if request.method == 'POST':
        if request.session.get('perfil_usuario') != 'DEV':
            return redirect('painel_principal')

        loja_id = request.POST.get('loja_id')
        nome = request.POST.get('nome', '').strip()
        codigo_ibge = request.POST.get('codigo_ibge', '').strip()

        try:
            if loja_id:
                loja = get_object_or_404(LojaFilial, id=loja_id)
                loja.nome = nome
                loja.codigo_ibge = codigo_ibge
                loja.save()
                messages.success(request, f"Loja '{nome}' atualizada com sucesso!")
            else:
                LojaFilial.objects.create(nome=nome, codigo_ibge=codigo_ibge)
                messages.success(request, f"Nova filial '{nome}' cadastrada! O robô já pode buscar os feriados pelo IBGE {codigo_ibge}.")
        except Exception as e:
            messages.error(request, f"Erro ao salvar loja: {str(e)}")

    return redirect('tela_painel_dev')


def excluir_loja(request, loja_id):
    if request.session.get('perfil_usuario') != 'DEV':
        return redirect('painel_principal')

    try:
        loja = get_object_or_404(LojaFilial, id=loja_id)
        nome = loja.nome
        loja.delete()
        messages.success(request, f"Loja '{nome}' e todos os seus vínculos de feriados foram removidos do sistema.")
    except Exception as e:
        messages.error(request, f"Erro ao excluir loja: {str(e)}")

    return redirect('tela_painel_dev')


def salvar_ambientes_dev(request):
    if request.method == 'POST':
        if request.session.get('perfil_usuario') != 'DEV':
            return redirect('painel_principal')

        ambiente_nfe = request.POST.get('ambiente_nfe', 'homologacao')
        ambiente_nfce = request.POST.get('ambiente_nfce', 'homologacao')

        emissor = ConfiguracaoEmissor.objects.first()
        if not emissor:
            emissor = ConfiguracaoEmissor()

        emissor.ambiente_nfe = ambiente_nfe
        emissor.ambiente_nfce = ambiente_nfce
        emissor.save()

        messages.success(request, f"Ambientes fiscais atualizados! NF-e: {ambiente_nfe.upper()} | NFC-e: {ambiente_nfce.upper()}")

    return redirect('tela_painel_dev')

def salvar_licenca_dev(request):
    if request.method == 'POST':
        if request.session.get('perfil_usuario') != 'DEV':
            return redirect('painel_principal')

        config, _ = ConfiguracaoSistema.objects.get_or_create(id=1)
        acao = request.POST.get('acao', 'salvar_data').strip()

        if acao == 'travar_manual':
            motivo = request.POST.get('motivo_bloqueio', '').strip()
            config.sistema_travado_manual = True
            config.motivo_bloqueio = motivo or 'Sistema bloqueado manualmente pelo desenvolvedor.'
            config.save()
            messages.warning(request, "🔒 Sistema travado manualmente com sucesso!")
        elif acao == 'destravar_manual':
            config.sistema_travado_manual = False
            config.motivo_bloqueio = None
            config.save()
            messages.success(request, "🔓 Trava manual removida com sucesso!")
        else:
            data_str = request.POST.get('data_base_pagamento', '').strip()
            if data_str:
                try:
                    config.data_base_pagamento = datetime.strptime(data_str, '%Y-%m-%d').date()
                    config.save()
                    messages.success(
                        request,
                        f"Data base de pagamento atualizada para {config.data_base_pagamento.strftime('%d/%m/%Y')}!"
                    )
                except ValueError:
                    messages.error(request, "Data inválida. Use o seletor de data corretamente.")
            else:
                config.data_base_pagamento = None
                config.save()
                messages.info(request, "Data base de pagamento removida.")

    return redirect('tela_painel_dev')


def confirmar_pagamento_dev(request):
    if request.method == 'POST':
        if request.session.get('perfil_usuario') != 'DEV':
            return redirect('painel_principal')

        config, _ = ConfiguracaoSistema.objects.get_or_create(id=1)
        data_pag_str = request.POST.get('data_pagamento', '').strip()
        data_pag = None
        if data_pag_str:
            try:
                data_pag = datetime.strptime(data_pag_str, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, "Data de pagamento inválida.")
                return redirect('tela_painel_dev')

        base_anterior = config.data_base_pagamento
        config.confirmar_pagamento(data_pagamento=data_pag)
        base_nova = config.data_base_pagamento

        if base_anterior == base_nova:
            messages.success(
                request,
                f"✅ Pagamento confirmado! Como foi em dia/antecipado, a data base permaneceu {base_nova.strftime('%d/%m/%Y')}."
            )
        else:
            messages.success(
                request,
                f"✅ Pagamento confirmado e sistema liberado! Nova data base definida para {base_nova.strftime('%d/%m/%Y')}."
            )

    return redirect('tela_painel_dev')


def api_destravar_sistema_dev(request):
    if request.method != 'POST':
        return JsonResponse({'sucesso': False, 'erro': 'Método não permitido.'}, status=405)

    login_dev = request.POST.get('login', '').strip()
    senha_dev = request.POST.get('senha', '').strip()
    renovar_pagamento = request.POST.get('renovar_pagamento', 'true').lower() == 'true'

    if not login_dev or not senha_dev:
        return JsonResponse({'sucesso': False, 'erro': 'Informe login e senha do perfil DEV.'}, status=400)

    usuario = Usuarios.objects.filter(login=login_dev, perfil='DEV').first()

    if not usuario or usuario.senha != senha_dev:
        return JsonResponse({'sucesso': False, 'erro': 'Credenciais inválidas ou sem permissão DEV.'}, status=403)

    config, _ = ConfiguracaoSistema.objects.get_or_create(id=1)
    if renovar_pagamento:
        config.confirmar_pagamento()
    else:
        config.sistema_travado_manual = False
        config.motivo_bloqueio = None
        config.save()

    return JsonResponse({
        'sucesso': True,
        'mensagem': 'Sistema destravado com sucesso!',
        'nova_data_base': config.data_base_pagamento.strftime('%d/%m/%Y') if config.data_base_pagamento else None,
    })

