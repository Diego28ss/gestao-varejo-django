import json
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib import messages
from django.db import transaction
from inventario.models import AlertaPreco, Produtos, AuditoriaEstoque, Usuarios, ConfiguracaoEmissor

from inventario.services.estoque.estoque_operacoes_service import (
    gerar_auditoria_aleatoria,
    resolver_alerta_gondola,
    buscar_produto_para_etiqueta
)


# ==========================================
# MISSÃO MATINAL / AUDITORIA DIÁRIA
# ==========================================
def tela_auditoria_diaria(request):
    """ Painel visual do Histórico de Auditorias Diárias """
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        messages.error(request, "Acesso restrito a Gerentes, Supervisores e Desenvolvedores.")
        return redirect('painel_principal')

    status_filtro = request.GET.get('status', 'TODOS')
    from inventario.models import InventarioSessao

    auditorias_db = InventarioSessao.objects.filter(filtro_unidade='AUDITORIA').select_related('criado_por').order_by('-id')
    if status_filtro != 'TODOS':
        auditorias_db = auditorias_db.filter(status=status_filtro)

    lista_auditorias = []
    for aud in auditorias_db:
        lista_auditorias.append({
            'id': aud.id,
            'data_inicio': aud.data_inicio.strftime('%d/%m/%Y %H:%M'),
            'criado_por': aud.criado_por.login.upper() if aud.criado_por else 'SISTEMA',
            'qtd_contados': aud.qtd_itens_contados(),
            'qtd_esperados': aud.qtd_itens_esperados(),
            'status': aud.status,
            'valor_sobra': aud.valor_sobra,
            'valor_perda': aud.valor_perda
        })

    return render(request, 'inventario/inventario_auditoria_painel.html', {
        'inventarios': lista_auditorias,
        'filtro_atual': status_filtro
    })


def gerar_missao_matinal(request):
    """ Coleta Rupturas Pendentes e Estoques Negativos e cria um lote instantâneo """
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        messages.error(request, "Acesso restrito.")
        return redirect('painel_principal')

    if request.method == 'POST':
        from inventario.models import InventarioSessao, InventarioItem, RupturaEstoque

        ids_ruptura = list(RupturaEstoque.objects.filter(resolvido=False).values_list('produto_id', flat=True))
        ids_negativos = list(Produtos.objects.filter(estoque_atual__lt=0, status='ATIVO').values_list('id', flat=True))
        ids_problematicos = list(set(ids_ruptura + ids_negativos))

        if not ids_problematicos:
            messages.success(request, "Loja impecável! Não há rupturas pendentes ou estoques negativos para contar.")
            return redirect('tela_auditoria_diaria')

        produtos_em_contagem = InventarioItem.objects.filter(
            sessao__status='ABERTO',
            produto_id__in=ids_problematicos
        ).values_list('produto_id', flat=True)

        ids_finais = [pid for pid in ids_problematicos if pid not in produtos_em_contagem]

        if not ids_finais:
            messages.warning(request, "Os itens problemáticos já estão sendo contados em outro Inventário em andamento!")
            return redirect('tela_auditoria_diaria')

        auditorias_abertas = InventarioSessao.objects.filter(status='ABERTO', filtro_unidade='AUDITORIA')
        if auditorias_abertas.exists():
            lote_aberto = auditorias_abertas.first()
            messages.warning(request, f"A Missão Matinal #{lote_aberto.id} já está em andamento. Conclua-a primeiro!")
            return redirect('tela_auditoria_diaria')

        usuario_logado = Usuarios.objects.filter(login=request.session.get('usuario_logado')).first()
        novo_lote = InventarioSessao.objects.create(
            criado_por=usuario_logado, status='ABERTO', filtro_unidade='AUDITORIA'
        )

        produtos_alvo = Produtos.objects.filter(id__in=ids_finais)

        itens_snapshot = [
            InventarioItem(sessao=novo_lote, produto=p, saldo_sistema=p.estoque_atual, saldo_fisico=0, contado=False)
            for p in produtos_alvo
        ]
        InventarioItem.objects.bulk_create(itens_snapshot)

        messages.success(request, f"Missão Matinal #{novo_lote.id} gerada! Existem {len(itens_snapshot)} itens problemáticos para contar.")
        return redirect('tela_contagem_dinamica', sessao_id=novo_lote.id)

    return redirect('tela_auditoria_diaria')


# ==========================================
# ALERTAS DE PREÇO E CUSTO
# ==========================================
def tela_alertas_preco(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')

    alertas_pendentes = AlertaPreco.objects.filter(resolvido=False).select_related('produto').order_by('-data_alteracao')
    return render(request, 'inventario/alertas_preco.html', {'alertas': alertas_pendentes})


def api_resolver_alerta_preco(request, alerta_id):
    if request.method == 'POST':
        try:
            resolver_alerta_gondola(alerta_id)
            return JsonResponse({'status': 'sucesso'})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


def api_resolver_alerta_custo(request):
    """ View Fina: Resolve alertas gerados automaticamente por divergência de custo nas NFes """
    if request.method == 'POST':
        try:
            body_unicode = request.body.decode('utf-8')
            dados = json.loads(body_unicode) if body_unicode else request.POST
            alerta_id = dados.get('alerta_id') or request.POST.get('alerta_id')

            resolver_alerta_gondola(alerta_id)
            return JsonResponse({'status': 'sucesso'})
        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})
    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


# ==========================================
# IMPRESSÃO DE ETIQUETAS
# ==========================================
def tela_imprimir_etiquetas(request):
    if 'usuario_logado' not in request.session:
        return redirect('login')
    return render(request, 'inventario/etiquetas_preco.html')


def _serializar_produto_etiqueta(p):
    codigo_principal = (
        p.cod_barras if (p.cod_barras and p.cod_barras.upper() != 'SEM GTIN')
        else (p.cod_interno or str(p.id))
    )
    return {
        'id': p.id,
        'nome': p.nome,
        'codigo': codigo_principal,
        'cod_interno': p.cod_interno or '---',
        'preco': f"{float(p.preco_venda or 0):.2f}".replace('.', ',')
    }


def api_buscar_produto_etiqueta(request):
    try:
        termo = ''
        if request.method == 'POST':
            dados = json.loads(request.body) if request.body else {}
            termo = dados.get('termo') or dados.get('codigo') or request.POST.get('termo', '')
        elif request.method == 'GET':
            termo = request.GET.get('termo') or request.GET.get('codigo', '')

        exato, lista = buscar_produto_para_etiqueta(termo)

        if exato:
            return JsonResponse({
                'status': 'exato',
                'produto': _serializar_produto_etiqueta(exato)
            })
        elif lista:
            return JsonResponse({
                'status': 'lista',
                'produtos': [_serializar_produto_etiqueta(p) for p in lista]
            })
        return JsonResponse({'status': 'erro', 'mensagem': f"Código '{termo}' não encontrado!"})
    except Exception as e:
        return JsonResponse({'status': 'erro', 'mensagem': f"Erro interno: {str(e)}"})


def desenhar_etiqueta(c, x, y, w, h, produto, modelo, nome_loja="TECVAREJO"):
    """ Desenha o conteúdo de uma única etiqueta com códigos maiores e visíveis """
    from reportlab.lib import colors
    from reportlab.lib.utils import simpleSplit
    from reportlab.lib.units import mm

    c.setLineWidth(0.5)
    c.setStrokeColor(colors.lightgrey)
    c.rect(x, y, w, h)

    nome_completo = produto.get('nome', '').upper()
    preco = str(produto.get('preco', '0,00'))
    codigo_barras = str(produto.get('codigo', ''))
    cod_interno = str(produto.get('cod_interno', ''))

    c.setFillColor(colors.black)

    if modelo == 'PEQUENO':
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(x + w / 2, y + h - 4.5 * mm, nome_loja[:24])

        c.setFont("Helvetica-Bold", 7)
        linhas_nome = simpleSplit(nome_completo, "Helvetica-Bold", 7, w - 4 * mm)
        y_nome = y + h - 9.5 * mm
        for linha in linhas_nome[:2]:
            c.drawCentredString(x + w / 2, y_nome, linha)
            y_nome -= 3.5 * mm

        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(x + w / 2, y + 12 * mm, f"R$ {preco}")

        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString(x + w / 2, y + 6.5 * mm, codigo_barras)

        c.setFont("Helvetica-BoldOblique", 6.5)
        c.drawCentredString(x + w / 2, y + 2 * mm, f"Cód Interno: {cod_interno or '---'}")

    elif modelo == 'MEDIO':
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(x + w / 2, y + h - 8 * mm, nome_loja[:30])

        c.setFont("Helvetica-Bold", 9)
        linhas_nome = simpleSplit(nome_completo, "Helvetica-Bold", 9, w - 6 * mm)
        y_nome = y + h - 15 * mm
        for linha in linhas_nome[:3]:
            c.drawCentredString(x + w / 2, y_nome, linha)
            y_nome -= 4.5 * mm

        c.setFont("Helvetica-Bold", 34)
        c.drawCentredString(x + w / 2, y + h / 2 - 4 * mm, f"R$ {preco}")

        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(x + w / 2, y + 9.5 * mm, codigo_barras)

        c.setFont("Helvetica-BoldOblique", 8.5)
        c.drawCentredString(x + w / 2, y + 3.5 * mm, f"Cód Interno: {cod_interno or '---'}")

    elif modelo == 'GRANDE':
        c.setFont("Helvetica-Bold", 26)
        c.drawCentredString(x + w / 2, y + h - 20 * mm, nome_loja[:32])

        c.setFont("Helvetica-Bold", 20)
        linhas_nome = simpleSplit(nome_completo, "Helvetica-Bold", 20, w - 20 * mm)
        y_nome = y + h - 38 * mm
        for linha in linhas_nome[:4]:
            c.drawCentredString(x + w / 2, y_nome, linha)
            y_nome -= 8 * mm

        c.setFont("Helvetica-Bold", 110)
        c.drawCentredString(x + w / 2, y + h / 2 - 15 * mm, f"R$ {preco}")

        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(x + w / 2, y + 18 * mm, f"CÓDIGO DE BARRAS: {codigo_barras}")

        c.setFont("Helvetica-BoldOblique", 13)
        c.drawCentredString(x + w / 2, y + 9 * mm, f"CÓDIGO INTERNO: {cod_interno or '---'}")


def api_gerar_pdf_etiquetas(request):
    """ Recebe a fila de impressão e gera o PDF final fatiado em A4 usando ReportLab """
    if request.method == 'POST':
        try:
            import io
            from django.http import HttpResponse
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm

            payload = request.POST.get('payload')
            if payload:
                dados = json.loads(payload)
            else:
                dados = json.loads(request.body)

            modelo = dados.get('modelo', 'PEQUENO')
            produtos_req = dados.get('produtos', [])

            emissor = ConfiguracaoEmissor.objects.first()
            nome_loja = (emissor.razao_social.strip().upper() if emissor and emissor.razao_social else "TECVAREJO")

            fila = []
            for p in produtos_req:
                qtd = int(p.get('qtd', 1))
                for _ in range(qtd):
                    fila.append(p)

            if not fila:
                return HttpResponse("Fila vazia", status=400)

            buffer = io.BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)
            width_a4, height_a4 = A4

            if modelo == 'PEQUENO':
                lbl_w, lbl_h = 50 * mm, 40 * mm
                cols, rows = 4, 7
            elif modelo == 'MEDIO':
                lbl_w, lbl_h = 100 * mm, 60 * mm
                cols, rows = 2, 4
            else:
                lbl_w, lbl_h = 190 * mm, 277 * mm
                cols, rows = 1, 1

            margin_x = (width_a4 - (cols * lbl_w)) / 2.0
            margin_y = (height_a4 - (rows * lbl_h)) / 2.0

            idx_fila = 0

            while idx_fila < len(fila):
                for r in range(rows):
                    for col in range(cols):
                        if idx_fila >= len(fila):
                            break

                        produto = fila[idx_fila]
                        x = margin_x + (col * lbl_w)
                        y = height_a4 - margin_y - ((r + 1) * lbl_h)

                        desenhar_etiqueta(c, x, y, lbl_w, lbl_h, produto, modelo, nome_loja=nome_loja)
                        idx_fila += 1

                    if idx_fila >= len(fila):
                        break

                if idx_fila < len(fila):
                    c.showPage()

            c.save()
            buffer.seek(0)

            response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename="etiquetas_{modelo.lower()}.pdf"'
            return response

        except Exception as e:
            return JsonResponse({'status': 'erro', 'mensagem': str(e)})

    return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})


# ==========================================
# 🚀 ACERTO DE ESTOQUE E AUDITORIA (Fase 12)
# ==========================================
def tela_acerto_estoque(request):
    """ Renderiza a tela de acerto individual de produtos """
    if 'usuario_logado' not in request.session:
        return redirect('login')
    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        messages.error(request, "Apenas Gerentes e Supervisores podem fazer acerto direto de estoque.")
        return redirect('painel_principal')

    return render(request, 'inventario/acerto_estoque.html')


def api_processar_acerto(request):
    """
    Recebe as alterações da tela de acerto e grava a Auditoria da Caixa Preta.
    Usa 'transaction.atomic' para garantir que ou salva tudo, ou não salva nada.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'erro', 'mensagem': 'Método inválido.'})

    try:
        dados = json.loads(request.body)
        lote_acertos = dados.get('itens', [])
        login_usuario = request.session.get('usuario_logado')

        if not lote_acertos:
            return JsonResponse({'status': 'erro', 'mensagem': 'Nenhum produto enviado para acerto.'})

        usuario = Usuarios.objects.filter(login=login_usuario).first()
        if not usuario:
            return JsonResponse({'status': 'erro', 'mensagem': 'Usuário inválido ou sessão expirada.'})

        itens_auditados = 0

        with transaction.atomic():
            for item in lote_acertos:
                produto_id = item.get('id')
                nova_qtd = item.get('nova_qtd')
                motivo = item.get('motivo', 'Sem justificativa')

                if produto_id is None or nova_qtd is None or nova_qtd == '':
                    continue

                produto = Produtos.objects.select_for_update().get(id=produto_id)
                saldo_anterior = produto.estoque_atual
                saldo_novo = int(nova_qtd)
                variacao = saldo_novo - saldo_anterior

                if variacao != 0:
                    produto.estoque_atual = saldo_novo
                    produto.save()

                    AuditoriaEstoque.objects.create(
                        produto=produto,
                        usuario=usuario,
                        tipo_operacao='ACERTO_MANUAL',
                        motivo=motivo,
                        saldo_anterior=saldo_anterior,
                        saldo_novo=saldo_novo,
                        variacao=variacao
                    )
                    itens_auditados += 1

        return JsonResponse({'status': 'sucesso', 'mensagem': f'{itens_auditados} produtos foram acertados e auditados com sucesso!'})

    except Produtos.DoesNotExist:
        return JsonResponse({'status': 'erro', 'mensagem': 'Um ou mais produtos não foram encontrados no banco.'})
    except Exception as e:
        return JsonResponse({'status': 'erro', 'mensagem': f'Erro interno: {str(e)}'})


# ==========================================
# 🚀 RELATÓRIO DA CAIXA PRETA (Fase 13)
# ==========================================
def tela_relatorio_auditoria(request):
    """ 
    Renderiza o relatório gerencial com todo o histórico de alterações de estoque.
    Traz os registos da AuditoriaEstoque ordenados do mais recente para o mais antigo.
    """
    if 'usuario_logado' not in request.session:
        return redirect('login')

    if request.session.get('perfil_usuario') not in ['Gerente', 'Supervisor', 'Dev', 'DEV']:
        messages.error(request, "Acesso restrito à Gestão. Não tem permissão para ver a auditoria.")
        return redirect('painel_principal')

    registros_auditoria = AuditoriaEstoque.objects.select_related('produto', 'usuario').order_by('-data_alteracao')[:500]

    return render(request, 'inventario/relatorio_auditoria.html', {
        'registros': registros_auditoria
    })
