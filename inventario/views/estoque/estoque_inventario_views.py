import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum
from inventario.models import (
    InventarioSessao, InventarioItem,
    InventarioGeralSessao, InventarioGeralItem, InventarioGeralLancamento,
    get_inventario_geral_ativo,
    Produtos, Marca, Familia, Usuarios, Vendas
)

# Importa a inteligência do Service
from inventario.services.estoque.estoque_inventario_service import (
    criar_snapshot_dinamico,
    registrar_bipagem_dinamica,
    reduzir_bipagem_dinamica,
    atualizar_quantidade_dinamica,
    conciliar_e_finalizar_inventario,
    iniciar_inventario_geral,
    registrar_bipagem_geral,
    corrigir_lancamento_geral,
    gerar_previa_divergencias_geral,
    finalizar_e_sobrepor_inventario_geral,
    cancelar_inventario_geral,
)


def _obter_usuario_sessao(request):
    login = request.session.get('usuario_logado')
    if not login:
        return None
    return Usuarios.objects.filter(login=login).first()


# ==========================================
# PAINEL GERAL DO INVENTÁRIO DINÂMICO (ROTATIVO)
# ==========================================
def tela_inventario_dinamico(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev']:
        messages.error(request, "Acesso restrito a Gerentes, Supervisores e Desenvolvedores.")
        return redirect('tela_painel_estoque')

    status_filtro = request.GET.get('status', 'TODOS')

    inventarios_db = InventarioSessao.objects.select_related(
        'criado_por', 'filtro_marca', 'filtro_familia'
    ).exclude(filtro_unidade='AUDITORIA').order_by('-id')

    if status_filtro != 'TODOS':
        inventarios_db = inventarios_db.filter(status=status_filtro)

    lista_inventarios = []
    for inv in inventarios_db:
        filtros_usados = []
        if inv.filtro_marca:
            filtros_usados.append(f"Marca: {inv.filtro_marca.nome}")
        if inv.filtro_familia:
            filtros_usados.append(f"Família: {inv.filtro_familia.nome}")
        if inv.filtro_unidade:
            filtros_usados.append(f"Unidade: {inv.filtro_unidade}")

        lista_inventarios.append({
            'id': inv.id,
            'filtros': " | ".join(filtros_usados),
            'data_inicio': inv.data_inicio.strftime('%d/%m/%Y %H:%M'),
            'criado_por': inv.criado_por.login.upper() if inv.criado_por else 'SISTEMA',
            'qtd_contados': inv.qtd_itens_contados(),
            'qtd_esperados': inv.qtd_itens_esperados(),
            'status': inv.status,
            'valor_sobra': inv.valor_sobra,
            'valor_perda': inv.valor_perda
        })

    marcas = Marca.objects.all().order_by('nome')
    familias = Familia.objects.all().order_by('nome')
    unidades = Produtos.objects.values_list('unidade', flat=True).distinct()

    return render(request, 'inventario/inventario_dinamico.html', {
        'inventarios': lista_inventarios,
        'filtro_atual': status_filtro,
        'marcas': marcas,
        'familias': familias,
        'unidades': unidades
    })


def criar_novo_inventario_dinamico(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev']:
        messages.error(request, "Acesso restrito.")
        return redirect('tela_painel_estoque')

    if request.method == 'POST':
        marca_id = request.POST.get('filtro_marca')
        familia_id = request.POST.get('filtro_familia')
        unidade = request.POST.get('filtro_unidade')

        filtros_preenchidos = sum([1 for f in [marca_id, familia_id, unidade] if f])
        if filtros_preenchidos < 2:
            messages.error(request, "Selecione no mínimo 2 filtros para criar o lote (Ex: Marca + Unidade).")
            return redirect('tela_inventario_dinamico')

        marca_obj = Marca.objects.filter(id=marca_id).first() if marca_id else None
        familia_obj = Familia.objects.filter(id=familia_id).first() if familia_id else None
        usuario_logado = _obter_usuario_sessao(request)

        try:
            lote, qtd = criar_snapshot_dinamico(usuario_logado, marca_obj, familia_obj, unidade)
            messages.success(request, f"Lote #{lote.id} aberto! Snapshot congelado para {qtd} produtos.")
            return redirect('tela_contagem_dinamica', sessao_id=lote.id)
        except ValueError as ve:
            messages.error(request, str(ve))
            return redirect('tela_inventario_dinamico')

    return redirect('tela_inventario_dinamico')


# ==========================================
# INTERFACE DE CONTAGEM E APIS (ROTATIVO)
# ==========================================
def tela_contagem_dinamica(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev']:
        return redirect('tela_painel_estoque')

    sessao = get_object_or_404(InventarioSessao, id=sessao_id)
    if sessao.status == 'FINALIZADO':
        messages.warning(request, "Este inventário já foi fechado.")
        return redirect('tela_inventario_dinamico')

    itens_contados = InventarioItem.objects.filter(sessao=sessao).select_related(
        'produto', 'produto__marca', 'produto__familia'
    ).order_by('-contado', '-id')

    return render(request, 'inventario/inventario_contagemdin.html', {'sessao': sessao, 'itens': itens_contados})


def api_bipar_item_dinamico(request):
    if request.method == 'POST':
        try:
            dados = json.loads(request.body)
            produto = registrar_bipagem_dinamica(
                dados.get('sessao_id'),
                dados.get('codigo', '').strip(),
                int(dados.get('quantidade', 1))
            )
            return JsonResponse({'status': 'sucesso', 'produto_nome': produto.nome})
        except ValueError as ve:
            return JsonResponse({'status': 'erro', 'mensagem': str(ve)})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': f"Erro interno: {str(e)}"})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_reduzir_item_dinamico(request):
    if request.method == 'POST':
        try:
            dados = json.loads(request.body)
            reduzir_bipagem_dinamica(dados.get('sessao_id'), dados.get('produto_id'))
            return JsonResponse({'status': 'sucesso', 'mensagem': 'Unidade removida.'})
        except ValueError as ve:
            return JsonResponse({'status': 'erro', 'mensagem': str(ve)})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_atualizar_quantidade_dinamico(request):
    """ View Fina: Repassa a quantidade exata digitada para o Service """
    if request.method == 'POST':
        try:
            dados = json.loads(request.body)
            atualizar_quantidade_dinamica(
                dados.get('sessao_id'),
                dados.get('produto_id'),
                int(dados.get('quantidade', 0))
            )
            return JsonResponse({'status': 'sucesso', 'mensagem': 'Quantidade atualizada com sucesso.'})
        except ValueError as ve:
            return JsonResponse({'status': 'erro', 'mensagem': str(ve)})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_revisao_omissos(request, sessao_id):
    if request.method == 'GET':
        sessao = get_object_or_404(InventarioSessao, id=sessao_id)
        itens_omissos = InventarioItem.objects.filter(sessao=sessao, contado=False).select_related('produto')

        lista_omissos = [{
            'id': item.produto.id,
            'nome': item.produto.nome,
            'cod_interno': item.produto.cod_interno or item.produto.cod_barras,
            'saldo_sistema': item.produto.estoque_atual
        } for item in itens_omissos]

        return JsonResponse({'status': 'sucesso', 'omissos': lista_omissos})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_finalizar_inventario_dinamico(request, sessao_id):
    if request.method == 'POST':
        try:
            dados = json.loads(request.body)
            resultado = conciliar_e_finalizar_inventario(sessao_id, dados.get('acao_omissos'))

            if resultado.get('status') == 'pendente_omissos':
                return JsonResponse({
                    'status': 'pendente_omissos',
                    'quantidade': resultado['quantidade'],
                    'mensagem': f"Você esqueceu de contar {resultado['quantidade']} produto(s)."
                })

            return JsonResponse({'status': 'sucesso', 'url': '/estoquepainel/inventario-sessao/'})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_excluir_inventario(request, sessao_id):
    if request.method == 'POST':
        InventarioSessao.objects.filter(id=sessao_id).delete()
        return JsonResponse({'status': 'sucesso'})
    return JsonResponse({'status': 'erro'})


# ==========================================
# RELATÓRIOS E PDF DO INVENTÁRIO ROTATIVO
# ==========================================
def tela_relatorio_inventario(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return redirect('login')
    sessao = get_object_or_404(InventarioSessao, id=sessao_id)
    itens = InventarioItem.objects.filter(sessao=sessao).select_related('produto')
    return render(request, 'inventario/inventario_relatorio.html', {'sessao': sessao, 'itens': itens})


def gerar_pdf_inventario(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    sessao = get_object_or_404(InventarioSessao, id=sessao_id)
    itens_db = InventarioItem.objects.filter(sessao=sessao).select_related('produto')

    vendas_periodo = Vendas.objects.filter(
        status__in=['FATURADO', 'FINALIZADO'],
        data_venda__gte=sessao.data_inicio,
        data_venda__lte=sessao.data_finalizacao if sessao.data_finalizacao else timezone.now()
    )

    mapa_vendas = {}
    for v in vendas_periodo:
        if v.cupom_texto:
            try:
                for it in json.loads(v.cupom_texto):
                    p_id = int(it.get('id', 0))
                    if p_id > 0:
                        mapa_vendas[p_id] = mapa_vendas.get(p_id, 0) + int(it.get('qtd', 0))
            except Exception:
                pass

    itens_divergentes = []
    for item in itens_db:
        if not item.contado:
            continue

        qtd_vendida = mapa_vendas.get(item.produto.id, 0)
        esperado = item.saldo_sistema - qtd_vendida
        diferenca = item.saldo_fisico - esperado

        if diferenca != 0:
            custo = float(item.produto.preco_custo or 0.0)
            itens_divergentes.append({
                'produto': item.produto.nome,
                'codigo': item.produto.cod_interno or f"INT-{item.produto.id}",
                'snapshot': item.saldo_sistema,
                'vendas': qtd_vendida,
                'esperado': esperado,
                'fisico': item.saldo_fisico,
                'diferenca': diferenca,
                'custo': custo,
                'valor_diferenca': abs(diferenca) * custo,
                'tipo': 'SOBRA' if diferenca > 0 else 'PERDA'
            })

    itens_divergentes.sort(key=lambda x: x['diferenca'])

    contexto = {
        'sessao': sessao,
        'itens': itens_divergentes,
        'saldo_liquido': float(sessao.valor_sobra or 0) - float(sessao.valor_perda or 0)
    }
    return render(request, 'inventario/inventario_relatorio_pdf.html', contexto)


# ==============================================================================
# INVENTÁRIO GERAL (CONTAGEM CEGA MULTI-OPERADOR + SOBREPOSIÇÃO TOTAL)
# ==============================================================================

def tela_inventario_geral(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    perfil = request.session.get('perfil_usuario')
    sessao_ativa = get_inventario_geral_ativo()

    if perfil not in ['Gerente', 'Supervisor', 'Dev', 'DEV'] and not sessao_ativa:
        messages.error(request, "Acesso restrito a Gerentes, Supervisores e Desenvolvedores.")
        return redirect('tela_painel_estoque')

    sessoes = InventarioGeralSessao.objects.select_related(
        'iniciado_por', 'finalizado_por'
    ).order_by('-id')[:30]

    total_produtos_ativos = Produtos.objects.filter(status='ATIVO').count()

    return render(request, 'inventario/inventario_geral.html', {
        'sessao_ativa': sessao_ativa,
        'sessoes': sessoes,
        'total_produtos_ativos': total_produtos_ativos,
        'pode_gerenciar': perfil in ['Gerente', 'Supervisor', 'Dev', 'DEV'],
    })


def iniciar_novo_inventario_geral(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    perfil = request.session.get('perfil_usuario')
    if perfil not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        messages.error(request, "Apenas Gerentes, Supervisores ou Desenvolvedores podem iniciar um Inventário Geral.")
        return redirect('tela_inventario_geral')

    if request.method == 'POST':
        usuario = _obter_usuario_sessao(request)
        observacao = request.POST.get('observacao', '')
        try:
            sessao = iniciar_inventario_geral(usuario, observacao)
            messages.success(
                request,
                f"Inventário Geral #{sessao.id} iniciado! Vendas e movimentações estão bloqueadas até a finalização."
            )
            return redirect('tela_contagem_inventario_geral', sessao_id=sessao.id)
        except ValueError as ve:
            messages.error(request, str(ve))

    return redirect('tela_inventario_geral')


def tela_contagem_inventario_geral(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    sessao = get_object_or_404(InventarioGeralSessao, id=sessao_id)
    if sessao.status != 'EM_ANDAMENTO':
        messages.info(request, f"O Inventário Geral #{sessao.id} já está {sessao.get_status_display()}.")
        return redirect('tela_relatorio_inventario_geral', sessao_id=sessao.id)

    perfil = request.session.get('perfil_usuario')
    itens_consolidados = InventarioGeralItem.objects.filter(sessao=sessao).select_related(
        'produto'
    ).order_by('-ultima_atualizacao')

    ultimos_lancamentos = InventarioGeralLancamento.objects.filter(sessao=sessao).select_related(
        'produto', 'operador'
    ).order_by('-data_hora')[:25]

    ultimos_ops = {}
    for lanc in InventarioGeralLancamento.objects.filter(sessao=sessao).select_related('operador').order_by('data_hora'):
        ultimos_ops[lanc.produto_id] = lanc.operador.login.upper() if lanc.operador else 'SISTEMA'

    for item in itens_consolidados:
        item.ultimo_operador_nome = ultimos_ops.get(item.produto_id, '-')

    total_pecas = itens_consolidados.aggregate(total=Sum('qtd_contada'))['total'] or 0

    return render(request, 'inventario/inventario_geral_contagem.html', {
        'sessao': sessao,
        'itens_consolidados': itens_consolidados,
        'ultimos_lancamentos': ultimos_lancamentos,
        'total_skus': itens_consolidados.count(),
        'total_pecas': total_pecas,
        'pode_gerenciar': perfil in ['Gerente', 'Supervisor', 'Dev', 'DEV'],
    })


def api_bipar_inventario_geral(request):
    if 'usuario_logado' not in request.session:
        return JsonResponse({'sucesso': False, 'mensagem': 'Sessão expirada. Faça login novamente.'}, status=401)

    if request.method != 'POST':
        return JsonResponse({'sucesso': False, 'mensagem': 'Método inválido.'}, status=405)

    try:
        dados = json.loads(request.body)
        usuario = _obter_usuario_sessao(request)
        resultado = registrar_bipagem_geral(
            sessao_id=dados.get('sessao_id'),
            operador=usuario,
            codigo=dados.get('codigo', ''),
            quantidade=dados.get('quantidade', 1),
        )
        return JsonResponse({'sucesso': True, **resultado})
    except ValueError as ve:
        return JsonResponse({'sucesso': False, 'mensagem': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'sucesso': False, 'mensagem': f"Erro interno: {str(e)}"}, status=500)


def api_corrigir_lancamento_geral(request):
    if 'usuario_logado' not in request.session:
        return JsonResponse({'sucesso': False, 'mensagem': 'Sessão expirada.'}, status=401)

    if request.method != 'POST':
        return JsonResponse({'sucesso': False, 'mensagem': 'Método inválido.'}, status=405)

    try:
        dados = json.loads(request.body)
        resultado = corrigir_lancamento_geral(
            lancamento_id=dados.get('lancamento_id'),
            nova_quantidade=dados.get('nova_quantidade', 0),
        )
        return JsonResponse({'sucesso': True, **resultado})
    except ValueError as ve:
        return JsonResponse({'sucesso': False, 'mensagem': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'sucesso': False, 'mensagem': str(e)}, status=500)


def api_previa_inventario_geral(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return JsonResponse({'sucesso': False, 'mensagem': 'Sessão expirada.'}, status=401)

    perfil = request.session.get('perfil_usuario')
    if perfil not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        return JsonResponse({'sucesso': False, 'mensagem': 'Acesso restrito a Gerentes/Supervisores.'}, status=403)

    try:
        previa = gerar_previa_divergencias_geral(sessao_id)
        return JsonResponse({
            'sucesso': True,
            'resumo': previa['resumo'],
            'itens': previa['itens'],
        })
    except Exception as e:
        return JsonResponse({'sucesso': False, 'mensagem': str(e)}, status=500)


def api_finalizar_inventario_geral(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return JsonResponse({'sucesso': False, 'mensagem': 'Sessão expirada.'}, status=401)

    perfil = request.session.get('perfil_usuario')
    if perfil not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        return JsonResponse({'sucesso': False, 'mensagem': 'Acesso restrito a Gerentes/Supervisores.'}, status=403)

    if request.method != 'POST':
        return JsonResponse({'sucesso': False, 'mensagem': 'Método inválido.'}, status=405)

    try:
        usuario = _obter_usuario_sessao(request)
        sessao = finalizar_e_sobrepor_inventario_geral(sessao_id, usuario)
        return JsonResponse({
            'sucesso': True,
            'mensagem': f"Inventário Geral #{sessao.id} concluído! Estoque sobreposto e loja liberada.",
            'url': f"/estoquepainel/inventario-geral/relatorio/{sessao.id}/",
        })
    except ValueError as ve:
        return JsonResponse({'sucesso': False, 'mensagem': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'sucesso': False, 'mensagem': str(e)}, status=500)


def api_cancelar_inventario_geral(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return JsonResponse({'sucesso': False, 'mensagem': 'Sessão expirada.'}, status=401)

    perfil = request.session.get('perfil_usuario')
    if perfil not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        return JsonResponse({'sucesso': False, 'mensagem': 'Acesso restrito a Gerentes/Supervisores.'}, status=403)

    if request.method != 'POST':
        return JsonResponse({'sucesso': False, 'mensagem': 'Método inválido.'}, status=405)

    try:
        dados = json.loads(request.body or '{}')
        usuario = _obter_usuario_sessao(request)
        sessao = cancelar_inventario_geral(sessao_id, usuario, dados.get('motivo', ''))
        return JsonResponse({
            'sucesso': True,
            'mensagem': f"Inventário Geral #{sessao.id} cancelado. Nenhum saldo foi alterado e a loja foi liberada.",
            'url': '/estoquepainel/inventario-geral/',
        })
    except ValueError as ve:
        return JsonResponse({'sucesso': False, 'mensagem': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'sucesso': False, 'mensagem': str(e)}, status=500)


def tela_relatorio_inventario_geral(request, sessao_id):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    from inventario.models.configuracoes import ConfiguracaoSistema

    sessao = get_object_or_404(
        InventarioGeralSessao.objects.select_related('iniciado_por', 'finalizado_por'),
        id=sessao_id
    )
    config_loja = ConfiguracaoSistema.objects.first()

    itens_db = list(
        InventarioGeralItem.objects.filter(sessao=sessao)
        .select_related('produto')
        .order_by('produto__nome')
    )

    ultimos_ops = {}
    for lanc in InventarioGeralLancamento.objects.filter(sessao=sessao).select_related('operador').order_by('data_hora'):
        ultimos_ops[lanc.produto_id] = lanc.operador.login.upper() if lanc.operador else 'SISTEMA'

    total_auditados = len(itens_db)
    qtd_ok = 0
    qtd_sobras = 0
    qtd_perdas = 0
    qtd_zerados = 0
    valor_estoque_fisico = 0.0
    valor_estoque_anterior = 0.0

    for it in itens_db:
        it.ultimo_operador_nome = ultimos_ops.get(it.produto_id, '-')
        custo = float(it.produto.preco_custo or 0.0)
        it.custo_unitario = custo
        it.valor_fisico_total = round(it.qtd_contada * custo, 2)
        it.valor_diferenca = round(abs(it.divergencia) * custo, 2)

        valor_estoque_fisico += it.qtd_contada * custo
        valor_estoque_anterior += it.estoque_anterior * custo

        if it.divergencia == 0:
            qtd_ok += 1
            it.situacao_label = 'OK'
        elif it.divergencia > 0:
            qtd_sobras += 1
            it.situacao_label = 'SOBRA'
        else:
            qtd_perdas += 1
            if it.qtd_contada == 0 and it.estoque_anterior > 0:
                qtd_zerados += 1
                it.situacao_label = 'ZERADO'
            else:
                it.situacao_label = 'PERDA'

    acuracidade = round((qtd_ok / total_auditados) * 100, 1) if total_auditados > 0 else 100.0

    # Duração formatada do balanço
    duracao_str = '-'
    if sessao.data_inicio and sessao.data_finalizacao:
        delta = sessao.data_finalizacao - sessao.data_inicio
        total_min = int(delta.total_seconds() // 60)
        horas, minutos = divmod(total_min, 60)
        duracao_str = f"{horas}h {minutos:02d}min" if horas > 0 else f"{minutos} min"

    filtro = request.GET.get('filtro', 'DIVERGENTES')
    if filtro == 'DIVERGENTES':
        itens_exibidos = [it for it in itens_db if it.divergencia != 0]
    elif filtro == 'SOBRAS':
        itens_exibidos = [it for it in itens_db if it.divergencia > 0]
    elif filtro == 'PERDAS':
        itens_exibidos = [it for it in itens_db if it.divergencia < 0]
    elif filtro == 'ZERADOS':
        itens_exibidos = [it for it in itens_db if it.qtd_contada == 0 and it.estoque_anterior > 0]
    else:
        itens_exibidos = itens_db

    soma_anterior_exibidos = sum(it.estoque_anterior for it in itens_exibidos)
    soma_fisico_exibidos = sum(it.qtd_contada for it in itens_exibidos)
    soma_impacto_sobra = sum(it.valor_diferenca for it in itens_exibidos if it.divergencia > 0)
    soma_impacto_perda = sum(it.valor_diferenca for it in itens_exibidos if it.divergencia < 0)

    saldo_liquido = float(sessao.valor_sobra or 0) - float(sessao.valor_perda or 0)

    return render(request, 'inventario/inventario_geral_relatorio.html', {
        'sessao': sessao,
        'config_loja': config_loja,
        'itens': itens_exibidos,
        'filtro_atual': filtro,
        'saldo_liquido': saldo_liquido,
        'total_auditados': total_auditados,
        'qtd_ok': qtd_ok,
        'qtd_sobras': qtd_sobras,
        'qtd_perdas': qtd_perdas,
        'qtd_zerados': qtd_zerados,
        'acuracidade': acuracidade,
        'valor_estoque_fisico': valor_estoque_fisico,
        'valor_estoque_anterior': valor_estoque_anterior,
        'duracao_str': duracao_str,
        'soma_anterior_exibidos': soma_anterior_exibidos,
        'soma_fisico_exibidos': soma_fisico_exibidos,
        'soma_impacto_sobra': soma_impacto_sobra,
        'soma_impacto_perda': soma_impacto_perda,
    })

