import random
from django.db.models import Q
from inventario.models import Produtos, AlertaPreco


def gerar_auditoria_aleatoria(limite=5):
    """ Sorteia produtos ativos e com saldo para a missão matinal de contagem """
    produtos_elegiveis = Produtos.objects.filter(status='ATIVO', estoque_atual__gt=0)
    lista_produtos = list(produtos_elegiveis)

    if not lista_produtos:
        return []

    qtd_sorteio = min(len(lista_produtos), limite)
    return random.sample(lista_produtos, qtd_sorteio)


def resolver_alerta_gondola(alerta_id):
    """ Marca um alerta de preço como resolvido após a etiqueta ser impressa """
    alerta = AlertaPreco.objects.filter(id=alerta_id, resolvido=False).first()
    if not alerta:
        raise ValueError("Alerta não encontrado ou já resolvido.")

    alerta.resolvido = True
    alerta.save(update_fields=['resolvido'])

    if alerta.origem == 'AUTOMATICA':
        produto = alerta.produto
        if produto.aviso_estoque and 'BAIXA_CUSTO' in produto.aviso_estoque:
            produto.aviso_estoque = ""
            produto.save(update_fields=['aviso_estoque'])

    return True


def buscar_produto_para_etiqueta(termo):
    """ Busca produto por código de barras, código interno ou nome para a fila de etiquetas """
    termo_str = str(termo).strip()
    if not termo_str:
        return None, []

    # 1. Busca exata por código de barras ou código interno
    exato = Produtos.objects.filter(
        Q(cod_barras=termo_str) | Q(cod_interno=termo_str),
        status='ATIVO'
    ).first()
    if exato:
        return exato, []

    # 2. Busca parcial por nome ou código
    qs = Produtos.objects.filter(status='ATIVO')
    for palavra in termo_str.split():
        qs = qs.filter(
            Q(nome__icontains=palavra) |
            Q(cod_barras__icontains=palavra) |
            Q(cod_interno__icontains=palavra)
        )
    lista = list(qs.order_by('nome')[:15])
    if len(lista) == 1:
        return lista[0], []
    return None, lista
