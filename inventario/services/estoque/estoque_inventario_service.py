import json
from django.utils import timezone
from django.db.models import Q, F, Sum
from django.db import transaction
from inventario.models import (
    InventarioSessao, InventarioItem,
    InventarioGeralSessao, InventarioGeralItem, InventarioGeralLancamento,
    get_inventario_geral_ativo,
    Vendas, Kardex, Produtos, RupturaEstoque, AuditoriaEstoque
)


# ==============================================================================
# 1. INVENTÁRIO ROTATIVO (POR MARCA / FAMÍLIA / UNIDADE)
# ==============================================================================

def criar_snapshot_dinamico(usuario, marca_obj, familia_obj, unidade):
    """ Cria o lote e congela o estoque atual para auditoria """
    if get_inventario_geral_ativo():
        raise ValueError("BLOQUEIO: Há um Inventário Geral EM ANDAMENTO. Finalize ou cancele-o antes de abrir um inventário rotativo.")

    query = Q(status='ATIVO')
    if marca_obj:
        query &= Q(marca=marca_obj)
    if familia_obj:
        query &= Q(familia=familia_obj)
    if unidade:
        query &= Q(unidade__iexact=unidade.strip())

    produtos_alvo = Produtos.objects.filter(query)

    # TRAVA: Sobreposição de Área
    produtos_em_contagem = InventarioItem.objects.filter(
        sessao__status='ABERTO',
        produto__in=produtos_alvo
    ).values_list('produto__nome', flat=True)

    if produtos_em_contagem.exists():
        nomes_conflito = ", ".join(list(produtos_em_contagem)[:2])
        raise ValueError(f"BLOQUEIO: Produtos já estão noutro inventário aberto (Ex: {nomes_conflito}...). Termine-o primeiro.")

    novo_lote = InventarioSessao.objects.create(
        criado_por=usuario, status='ABERTO',
        filtro_marca=marca_obj, filtro_familia=familia_obj, filtro_unidade=unidade
    )

    itens_snapshot = [
        InventarioItem(sessao=novo_lote, produto=p, saldo_sistema=p.estoque_atual, saldo_fisico=0, contado=False)
        for p in produtos_alvo
    ]
    InventarioItem.objects.bulk_create(itens_snapshot)

    return novo_lote, len(itens_snapshot)


def registrar_bipagem_dinamica(sessao_id, codigo, qtd):
    """ Adiciona contagem física a um item do lote via Leitor de Código de Barras """
    produto = Produtos.objects.filter(Q(cod_barras=codigo) | Q(cod_interno=codigo)).first()
    if not produto:
        raise ValueError(f'Código {codigo} não encontrado.')

    item = InventarioItem.objects.filter(sessao_id=sessao_id, produto=produto).first()
    if not item:
        raise ValueError(f'O produto {produto.nome} não pertence aos filtros deste lote!')

    item.saldo_fisico += qtd
    item.contado = True
    item.save(update_fields=['saldo_fisico', 'contado'])
    return produto


def reduzir_bipagem_dinamica(sessao_id, produto_id):
    """ Remove 1 unidade da contagem física (correção de erro do utilizador) """
    item = InventarioItem.objects.filter(sessao_id=sessao_id, produto_id=produto_id).first()
    if not item:
        raise ValueError('Item não encontrado neste lote.')

    if item.saldo_fisico > 0:
        item.saldo_fisico -= 1
        if item.saldo_fisico == 0:
            item.contado = False
        item.save(update_fields=['saldo_fisico', 'contado'])
        return True
    raise ValueError('A contagem já está zerada.')


def atualizar_quantidade_dinamica(sessao_id, produto_id, nova_qtd):
    """ Atualiza a quantidade exata digitada diretamente na tabela """
    item = InventarioItem.objects.filter(sessao_id=sessao_id, produto_id=produto_id).first()
    if not item:
        raise ValueError('Item não encontrado neste lote.')

    item.saldo_fisico = nova_qtd
    item.contado = nova_qtd > 0
    item.save(update_fields=['saldo_fisico', 'contado'])
    return True


def conciliar_e_finalizar_inventario(sessao_id, acao_omissos):
    """ A Grande Matemática: Reconciliação do Físico com as Vendas durante a contagem """
    sessao = InventarioSessao.objects.get(id=sessao_id)

    if not acao_omissos:
        qtd_omissos = InventarioItem.objects.filter(sessao=sessao, contado=False).count()
        if qtd_omissos > 0:
            return {'status': 'pendente_omissos', 'quantidade': qtd_omissos}
        acao_omissos = 'IGNORAR'

    sessao.status = 'FINALIZADO'
    sessao.data_finalizacao = timezone.now()

    vendas_periodo = Vendas.objects.filter(
        status__in=['FATURADO', 'FINALIZADO'],
        data_venda__gte=sessao.data_inicio,
        data_venda__lte=sessao.data_finalizacao
    )

    mapa_vendas = {}
    for v in vendas_periodo:
        if v.cupom_texto:
            try:
                carrinho = json.loads(v.cupom_texto)
                for it in carrinho:
                    p_id = int(it.get('id', 0))
                    if p_id > 0:
                        mapa_vendas[p_id] = mapa_vendas.get(p_id, 0) + int(it.get('qtd', 0))
            except Exception:
                pass

    total_sobra = 0.0
    total_perda = 0.0
    kardex_list = []
    ids_contados = []

    itens = InventarioItem.objects.filter(sessao=sessao).select_related('produto')

    with transaction.atomic():
        for item in itens:
            produto = item.produto

            if not item.contado and acao_omissos == 'ZERAR':
                item.saldo_fisico = 0
                item.contado = True
                item.save(update_fields=['saldo_fisico', 'contado'])

            if not item.contado:
                continue

            ids_contados.append(produto.id)
            qtd_vendida = mapa_vendas.get(produto.id, 0)

            esperado_na_prateleira = item.saldo_sistema - qtd_vendida
            qtd_ajuste = item.saldo_fisico - esperado_na_prateleira

            novo_estoque = item.saldo_fisico - qtd_vendida
            if novo_estoque < 0:
                novo_estoque = 0

            if qtd_ajuste != 0:
                custo = float(produto.preco_custo or 0.0)
                valor_ajuste = abs(qtd_ajuste) * custo

                if qtd_ajuste > 0:
                    total_sobra += valor_ajuste
                    tipo_mov = 'AJUSTE (SOBRA)'
                else:
                    total_perda += valor_ajuste
                    tipo_mov = 'AJUSTE (PERDA)'

                kardex_list.append(Kardex(
                    produto=produto,
                    tipo_movimento=tipo_mov,
                    quantidade=qtd_ajuste,
                    saldo_anterior=item.saldo_sistema,
                    saldo_novo=novo_estoque,
                    motivo=f"Inventário Rotativo #{sessao.id}",
                    operador=sessao.criado_por,
                    custo_unitario=custo,
                    valor_total=valor_ajuste
                ))

            produto.estoque_atual = novo_estoque
            produto.save(update_fields=['estoque_atual'])

        if kardex_list:
            Kardex.objects.bulk_create(kardex_list)

        sessao.valor_sobra = total_sobra
        sessao.valor_perda = total_perda
        sessao.save(update_fields=['status', 'data_finalizacao', 'valor_sobra', 'valor_perda'])

        if ids_contados:
            RupturaEstoque.objects.filter(produto_id__in=ids_contados, resolvido=False).update(resolvido=True)

    return {'status': 'sucesso'}


# ==============================================================================
# 2. INVENTÁRIO GERAL (CONTAGEM CEGA MULTI-OPERADOR + BLOQUEIO DE LOJA)
# ==============================================================================

def iniciar_inventario_geral(usuario, observacao=''):
    """
    Inicia um Inventário Geral na loja, ativando imediatamente o bloqueio global
    de vendas, pedidos e movimentações de estoque.
    """
    sessao_ativa = get_inventario_geral_ativo()
    if sessao_ativa:
        raise ValueError(f"Já existe um Inventário Geral em andamento (#{sessao_ativa.id}).")

    if InventarioSessao.objects.filter(status='ABERTO').exists():
        raise ValueError(
            "Existem lotes de Inventário Rotativo abertos. Finalize-os antes de iniciar o Inventário Geral."
        )

    sessao = InventarioGeralSessao.objects.create(
        iniciado_por=usuario,
        status='EM_ANDAMENTO',
        observacao=(observacao or '').strip(),
    )
    return sessao


def registrar_bipagem_geral(sessao_id, operador, codigo, quantidade=1):
    """
    Registra uma bipagem cega incremental de um operador (1 unidade por bipagem).
    Soma atomicamente no consolidado do produto para suportar múltiplos operadores simultâneos.
    """
    codigo_limpo = str(codigo or '').strip()
    if not codigo_limpo:
        raise ValueError("Informe ou bipe um código de barras ou código interno.")

    try:
        qtd = int(quantidade)
    except (TypeError, ValueError):
        qtd = 1

    if qtd <= 0:
        qtd = 1

    sessao = InventarioGeralSessao.objects.filter(id=sessao_id, status='EM_ANDAMENTO').first()
    if not sessao:
        raise ValueError("Este Inventário Geral não está mais em andamento.")

    produto = Produtos.objects.filter(
        Q(cod_barras=codigo_limpo) | Q(cod_interno=codigo_limpo)
    ).first()

    if not produto:
        raise ValueError(f"Nenhum produto encontrado com o código '{codigo_limpo}'.")

    origem = 'COD_BARRAS' if (produto.cod_barras and produto.cod_barras == codigo_limpo) else 'COD_INTERNO'

    with transaction.atomic():
        item, _ = InventarioGeralItem.objects.select_for_update().get_or_create(
            sessao=sessao,
            produto=produto,
            defaults={
                'qtd_contada': 0,
                'estoque_anterior': int(produto.estoque_atual or 0),
            }
        )

        InventarioGeralItem.objects.filter(id=item.id).update(
            qtd_contada=F('qtd_contada') + qtd,
            ultima_atualizacao=timezone.now(),
        )

        lancamento = InventarioGeralLancamento.objects.create(
            sessao=sessao,
            item=item,
            produto=produto,
            operador=operador,
            quantidade=qtd,
            origem=origem,
        )

        item.refresh_from_db()

    hora_local = timezone.localtime(lancamento.data_hora).strftime('%H:%M:%S')

    return {
        'produto_id': produto.id,
        'produto_nome': produto.nome,
        'cod_interno': produto.cod_interno or '',
        'cod_barras': produto.cod_barras or '',
        'unidade': produto.unidade or 'UN',
        'quantidade_bipada': qtd,
        'total_consolidado': item.qtd_contada,
        'lancamento_id': lancamento.id,
        'operador_nome': operador.login.upper() if operador else 'SISTEMA',
        'criado_em': hora_local,
    }


def corrigir_lancamento_geral(lancamento_id, nova_quantidade):
    """
    Permite corrigir (ou zerar/excluir se nova_quantidade == 0) um lançamento específico
    de um operador e recalcula o total consolidado do produto.
    """
    try:
        nova_qtd = int(nova_quantidade)
    except (TypeError, ValueError):
        raise ValueError("Quantidade inválida.")

    if nova_qtd < 0:
        raise ValueError("A quantidade não pode ser negativa.")

    with transaction.atomic():
        lancamento = InventarioGeralLancamento.objects.select_related('sessao', 'item', 'produto').filter(
            id=lancamento_id
        ).first()

        if not lancamento:
            raise ValueError("Lançamento não encontrado.")

        if lancamento.sessao.status != 'EM_ANDAMENTO':
            raise ValueError("Não é possível editar lançamentos de um inventário já encerrado.")

        item = lancamento.item

        if nova_qtd == 0:
            lancamento.delete()
        else:
            lancamento.quantidade = nova_qtd
            lancamento.save(update_fields=['quantidade'])

        soma = InventarioGeralLancamento.objects.filter(item=item).aggregate(
            total=Sum('quantidade')
        )['total'] or 0

        if soma <= 0:
            item.delete()
            total_atual = 0
        else:
            item.qtd_contada = soma
            item.save(update_fields=['qtd_contada', 'ultima_atualizacao'])
            total_atual = soma

    return {'total_consolidado': total_atual}


def gerar_previa_divergencias_geral(sessao_id):
    """
    Compara a contagem física consolidada com o saldo atual do sistema antes da aprovação final.
    Retorna resumo financeiro e lista de divergências + produtos que serão zerados.
    """
    sessao = InventarioGeralSessao.objects.get(id=sessao_id)
    itens_contados = {
        it.produto_id: it
        for it in InventarioGeralItem.objects.filter(sessao=sessao).select_related('produto')
    }

    # Mapa do último operador por produto
    ultimos_ops = {}
    for lanc in InventarioGeralLancamento.objects.filter(sessao=sessao).select_related('operador').order_by('data_hora'):
        ultimos_ops[lanc.produto_id] = lanc.operador.login.upper() if lanc.operador else 'SISTEMA'

    todos_produtos = Produtos.objects.filter(
        Q(status='ATIVO') | Q(id__in=itens_contados.keys())
    ).order_by('nome')

    lista_comparativo = []
    qtd_sem_divergencia = 0
    qtd_sobras = 0
    qtd_perdas = 0
    qtd_zerados = 0
    valor_sobra = 0.0
    valor_perda = 0.0

    for prod in todos_produtos:
        item_contado = itens_contados.get(prod.id)
        fisico = item_contado.qtd_contada if item_contado else 0
        foi_bipado = item_contado is not None
        sistema = int(prod.estoque_atual or 0)
        diferenca = fisico - sistema
        custo = float(prod.preco_custo or 0.0)
        valor_diff = abs(diferenca) * custo

        if not foi_bipado and sistema > 0:
            status_item = 'NAO_CONTADO_ZERAR'
            qtd_zerados += 1
            qtd_perdas += 1
            valor_perda += valor_diff
        elif diferenca > 0:
            status_item = 'SOBRA'
            qtd_sobras += 1
            valor_sobra += valor_diff
        elif diferenca < 0:
            status_item = 'PERDA'
            qtd_perdas += 1
            valor_perda += valor_diff
        else:
            status_item = 'OK'
            qtd_sem_divergencia += 1

        lista_comparativo.append({
            'produto_id': prod.id,
            'cod_interno': prod.cod_interno or '',
            'cod_barras': prod.cod_barras or '',
            'nome': prod.nome,
            'unidade': prod.unidade or 'UN',
            'saldo_sistema': sistema,
            'saldo_fisico': fisico,
            'diferenca': diferenca,
            'valor_diferenca': round(valor_diff, 2),
            'status_item': status_item,
            'foi_bipado': foi_bipado,
            'ultimo_operador': ultimos_ops.get(prod.id, '-'),
        })

    return {
        'sessao': sessao,
        'resumo': {
            'total_skus_bipados': len(itens_contados),
            'qtd_sem_divergencia': qtd_sem_divergencia,
            'qtd_sobras': qtd_sobras,
            'qtd_perdas': qtd_perdas,
            'qtd_zerados': qtd_zerados,
            'valor_sobra': round(valor_sobra, 2),
            'valor_perda': round(valor_perda, 2),
        },
        'itens': lista_comparativo,
    }


def finalizar_e_sobrepor_inventario_geral(sessao_id, usuario_aprovador):
    """
    Aprova e encerra o Inventário Geral:
    - Sobrepõe o estoque_atual de TODOS os produtos ativos pela contagem física (zerando os não bipados).
    - Registra Kardex e AuditoriaEstoque para cada alteração.
    - Libera o bloqueio global da loja.
    """
    with transaction.atomic():
        sessao = InventarioGeralSessao.objects.select_for_update().filter(id=sessao_id).first()
        if not sessao:
            raise ValueError("Sessão de Inventário Geral não encontrada.")
        if sessao.status != 'EM_ANDAMENTO':
            raise ValueError("Este Inventário Geral já foi finalizado ou cancelado.")

        itens_contados = {
            it.produto_id: it
            for it in InventarioGeralItem.objects.filter(sessao=sessao).select_related('produto')
        }

        todos_produtos = Produtos.objects.select_for_update().filter(
            Q(status='ATIVO') | Q(id__in=itens_contados.keys())
        )

        kardex_bulk = []
        auditoria_bulk = []
        itens_snapshot_bulk = []
        ids_com_estoque_positivo = []

        total_sobra = 0.0
        total_perda = 0.0
        total_zerados = 0
        total_pecas = 0

        for prod in todos_produtos:
            item = itens_contados.get(prod.id)
            saldo_anterior = int(prod.estoque_atual or 0)
            saldo_novo = item.qtd_contada if item else 0
            diferenca = saldo_novo - saldo_anterior
            total_pecas += saldo_novo

            if item:
                item.estoque_anterior = saldo_anterior
                item.save(update_fields=['estoque_anterior'])
            else:
                if saldo_anterior > 0:
                    total_zerados += 1
                if sessao.zerar_nao_bipados and saldo_anterior != 0:
                    itens_snapshot_bulk.append(
                        InventarioGeralItem(
                            sessao=sessao,
                            produto=prod,
                            qtd_contada=0,
                            estoque_anterior=saldo_anterior,
                        )
                    )

            if saldo_novo > 0:
                ids_com_estoque_positivo.append(prod.id)

            if diferenca != 0:
                custo = float(prod.preco_custo or 0.0)
                valor_ajuste = abs(diferenca) * custo

                if diferenca > 0:
                    total_sobra += valor_ajuste
                    tipo_mov = 'AJUSTE (SOBRA)'
                else:
                    total_perda += valor_ajuste
                    tipo_mov = 'AJUSTE (PERDA)'

                kardex_bulk.append(
                    Kardex(
                        produto=prod,
                        tipo_movimento=tipo_mov,
                        quantidade=diferenca,
                        saldo_anterior=saldo_anterior,
                        saldo_novo=saldo_novo,
                        motivo=f"Inventário Geral #{sessao.id} (Sobreposição Total)",
                        operador=usuario_aprovador,
                        custo_unitario=custo,
                        valor_total=valor_ajuste,
                    )
                )

                auditoria_bulk.append(
                    AuditoriaEstoque(
                        produto=prod,
                        usuario=usuario_aprovador,
                        tipo_operacao='INVENTARIO_GERAL',
                        saldo_anterior=saldo_anterior,
                        saldo_novo=saldo_novo,
                        variacao=diferenca,
                        motivo=f"Inventário Geral #{sessao.id}",
                    )
                )

                prod.estoque_atual = saldo_novo
                prod.save(update_fields=['estoque_atual'])

        if itens_snapshot_bulk:
            InventarioGeralItem.objects.bulk_create(itens_snapshot_bulk)
        if kardex_bulk:
            Kardex.objects.bulk_create(kardex_bulk)
        if auditoria_bulk:
            AuditoriaEstoque.objects.bulk_create(auditoria_bulk)

        if ids_com_estoque_positivo:
            RupturaEstoque.objects.filter(
                produto_id__in=ids_com_estoque_positivo,
                resolvido=False
            ).update(resolvido=True)

        sessao.status = 'FINALIZADO'
        sessao.finalizado_por = usuario_aprovador
        sessao.data_finalizacao = timezone.now()
        sessao.total_produtos_bipados = len(itens_contados)
        sessao.total_pecas_contadas = total_pecas
        sessao.total_itens_zerados = total_zerados
        sessao.valor_sobra = round(total_sobra, 2)
        sessao.valor_perda = round(total_perda, 2)
        sessao.save(update_fields=[
            'status', 'finalizado_por', 'data_finalizacao',
            'total_produtos_bipados', 'total_pecas_contadas', 'total_itens_zerados',
            'valor_sobra', 'valor_perda'
        ])

    return sessao


def cancelar_inventario_geral(sessao_id, usuario_cancelamento, motivo=''):
    """
    Cancela o Inventário Geral em andamento SEM alterar nenhum saldo do estoque
    e libera imediatamente as operações da loja.
    """
    sessao = InventarioGeralSessao.objects.filter(id=sessao_id, status='EM_ANDAMENTO').first()
    if not sessao:
        raise ValueError("Sessão de Inventário Geral não encontrada ou já encerrada.")

    sessao.status = 'CANCELADO'
    sessao.finalizado_por = usuario_cancelamento
    sessao.data_finalizacao = timezone.now()
    if motivo:
        obs_atual = sessao.observacao or ''
        sessao.observacao = f"{obs_atual} | Cancelado: {motivo.strip()}".strip(' |')
    sessao.save(update_fields=['status', 'finalizado_por', 'data_finalizacao', 'observacao'])
    return sessao
