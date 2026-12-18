import re
from django.db import connections, transaction
from django.db.models import Q
# IMPORTAÇÕES NECESSÁRIAS PARA LER O ESTOQUE PRINCIPAL
from inventario.models import Produtos, RelacaoEmbalagensTintometrico

# ==========================================
# GESTÃO DE BASES, TAMANHOS E LINHAS
# ==========================================

def obter_todas_bases_tamanhos():
    """
    Gera a grelha cruzando as Bases (garantidas pela tabela de formulas)
    com os Tamanhos de embalagens permitidos.
    """
    combinacoes = []
    ordem_embalagens = [1, 2, 3, 7, 8, 39, 21, 32, 9, 10, 28, 29, 30, 35, 36, 37, 38]

    with connections['tintometrico_db'].cursor() as cursor:
        # 1. Puxar Bases garantidas
        cursor.execute("""
            SELECT DISTINCT b.nome_base 
            FROM formulas f
            JOIN bases b ON f.id_base = b.id_base
            WHERE b.nome_base IS NOT NULL AND TRIM(b.nome_base) != ''
            ORDER BY b.nome_base
        """)
        bases = [str(row[0]).strip() for row in cursor.fetchall() if row[0]]

        # 2. Puxar Tamanhos
        placeholders = ', '.join(['%s'] * len(ordem_embalagens))
        cursor.execute(f"SELECT id_emb, tamanho FROM embalagens WHERE id_emb IN ({placeholders})", ordem_embalagens)
        embalagens_banco = {row[0]: str(row[1]).strip() for row in cursor.fetchall() if row[1]}

        tamanhos = []
        for id_emb in ordem_embalagens:
            if id_emb in embalagens_banco:
                tamanhos.append(embalagens_banco[id_emb])

        # 3. Criar a grelha
        for base in bases:
            for tamanho in tamanhos:
                combinacoes.append({
                    'base': base,
                    'tamanho': tamanho
                })

    return combinacoes


def obter_linhas_e_embalagens():
    """Puxa do banco de dados as opções, filtrando e ordenando as embalagens de forma customizada"""
    linhas, embalagens = [], []
    ordem_embalagens = [1, 2, 3, 7, 8, 39, 21, 32, 9, 10, 28, 29, 30, 35, 36, 37, 38, 40, 41, 42]
    
    with connections['tintometrico_db'].cursor() as cursor:
        cursor.execute("SELECT id_linha, nome_produto FROM linhas ORDER BY nome_produto")
        for row in cursor.fetchall():
            linhas.append({'id': row[0], 'nome': row[1]})
            
        placeholders = ', '.join(['%s'] * len(ordem_embalagens))
        cursor.execute(f"SELECT id_emb, tamanho FROM embalagens WHERE id_emb IN ({placeholders})", ordem_embalagens)
        embalagens_banco = {row[0]: row[1] for row in cursor.fetchall()}
        
        for id_emb in ordem_embalagens:
            if id_emb in embalagens_banco:
                embalagens.append({'id': id_emb, 'tamanho': embalagens_banco[id_emb]})
                
    return linhas, embalagens


# ==========================================
# CÁLCULOS QUÍMICOS E FINANCEIROS
# ==========================================

def calcular_formula(cor_busca, linha_id, embalagem_id, codigo_cor=''):
    """Calcula a base, corantes e valores escalando a partir da fórmula de 800ml (DNA)"""
    
    resultado = {
        'sucesso': False, 'erro': None, 'cor_encontrada': None, 'codigo_tecnico': None,
        'nome_base': None, 'preco_base': 0.0, 'corantes': [], 
        'custo_corantes': 0.0, 'venda_corantes': 0.0, 'valor_total': 0.0,
        'multiplicador_usado': 1.0 
    }

    try:
        linha_id = int(linha_id)
        embalagem_id = int(embalagem_id)
    except (ValueError, TypeError):
        resultado['erro'] = "Os filtros de Linha ou Embalagem são inválidos."
        return resultado

    with connections['tintometrico_db'].cursor() as cursor:
        
        cursor.execute("SELECT tamanho FROM embalagens WHERE id_emb = %s LIMIT 1", [embalagem_id])
        emb_row = cursor.fetchone()
        tamanho_str = emb_row[0].upper() if emb_row else "800ML"
        
        numeros = re.findall(r"[\d.,]+", tamanho_str)
        volume_desejado = 0.8 
        
        if numeros:
            val = float(numeros[0].replace(',', '.'))
            if 'ML' in tamanho_str:
                volume_desejado = val / 1000.0  
            else:
                volume_desejado = val           
                
        multiplicador = volume_desejado / 0.8
        resultado['multiplicador_usado'] = multiplicador

        codigo_limpo = (codigo_cor or '').strip()
        termo_limpo = (cor_busca or '').strip()
        cor = None

        # 1. PRIORIDADE MÁXIMA: Busca EXATA pelo código técnico (ex: RM825)
        if codigo_limpo:
            cursor.execute("""
                SELECT TRIM(nome_busca), TRIM(codigo_tecnico)
                FROM cores
                WHERE UPPER(TRIM(codigo_tecnico)) = UPPER(TRIM(%s))
                LIMIT 1
            """, [codigo_limpo])
            cor = cursor.fetchone()

        # 2. Fallback: se não veio código oculto, prioriza código exato e depois nome exato
        if not cor and termo_limpo:
            cursor.execute("""
                SELECT TRIM(nome_busca), TRIM(codigo_tecnico),
                    CASE 
                        WHEN UPPER(TRIM(codigo_tecnico)) = UPPER(TRIM(%s)) THEN 0
                        WHEN UPPER(TRIM(nome_busca)) = UPPER(TRIM(%s)) THEN 1
                        WHEN TRIM(nome_busca) LIKE %s THEN 2
                        ELSE 3
                    END as prioridade
                FROM cores 
                WHERE nome_busca LIKE %s OR codigo_tecnico LIKE %s 
                ORDER BY prioridade ASC, nome_busca ASC, codigo_tecnico ASC
                LIMIT 1
            """, [
                termo_limpo,
                termo_limpo,
                f"{termo_limpo}%",
                f"%{termo_limpo}%",
                f"%{termo_limpo}%"
            ])
            cor = cursor.fetchone()

        if not cor:
            resultado['erro'] = f"Cor '{cor_busca or codigo_cor}' não foi encontrada no catálogo."
            return resultado
        
        nome_encontrado = cor[0]
        codigo_tecnico = cor[1]
        
        resultado['cor_encontrada'] = nome_encontrado
        resultado['codigo_tecnico'] = codigo_tecnico  
        
        # Busca primeiro pelo codigo_cor = codigo_tecnico EXATO; só depois tenta pelo nome
        cursor.execute("""
            SELECT id_base, dosagem FROM formulas 
            WHERE UPPER(TRIM(codigo_cor)) = UPPER(TRIM(%s))
            AND id_linha = %s AND id_emb = 1 LIMIT 1
        """, [codigo_tecnico, linha_id])
        formula = cursor.fetchone()

        if not formula:
            cursor.execute("""
                SELECT id_base, dosagem FROM formulas 
                WHERE UPPER(TRIM(codigo_cor)) = UPPER(TRIM(%s))
                AND id_linha = %s AND id_emb = 1 LIMIT 1
            """, [nome_encontrado, linha_id])
            formula = cursor.fetchone()

        if not formula:
            resultado['erro'] = "Fórmula base de referência (DNA 800ml) não encontrada para gerar proporção."
            return resultado
        
        id_base, dosagem_str = formula
        
        cursor.execute("SELECT nome_base FROM bases WHERE id_base = %s LIMIT 1", [id_base])
        base_info = cursor.fetchone()
        
        if base_info:
            resultado['nome_base'] = base_info[0]
            resultado['preco_base'] = 0.0 
        else:
            resultado['nome_base'] = "Base Desconhecida"

        custo_total_corantes = 0.0
        venda_total_corantes = 0.0  
        
        if dosagem_str:
            partes = [p.strip() for p in str(dosagem_str).split(',')]
            
            for i in range(0, len(partes), 2):
                if i + 1 < len(partes):
                    letra = partes[i] 
                    qtd_str = partes[i+1]
                    
                    try:
                        qtd_dna = float(qtd_str.replace(',', '.'))
                    except ValueError:
                        continue 
                    
                    qtd_final_multiplicada = qtd_dna * multiplicador
                    
                    cursor.execute("""
                        SELECT nome_pigmento, letra_codigo, produto_cod_interno 
                        FROM corantes 
                        WHERE id_formula = %s OR UPPER(TRIM(letra_codigo)) = UPPER(TRIM(%s)) LIMIT 1
                    """, [letra, letra])
                    
                    corante_info = cursor.fetchone()
                    if corante_info:
                        nome_pigmento, letra_real, cod_interno_corante = corante_info
                        custo_ml = 0.0
                        venda_ml = 0.0  
                        
                        if cod_interno_corante:
                            produto_estoque = Produtos.objects.using('default').filter(cod_interno=cod_interno_corante).first()
                            
                            if produto_estoque:
                                if produto_estoque.preco_custo:
                                    preco_frasco_custo = float(produto_estoque.preco_custo)
                                    custo_ml = preco_frasco_custo / 946.0
                                
                                if produto_estoque.preco_venda:
                                    preco_frasco_venda = float(produto_estoque.preco_venda)
                                    venda_ml = preco_frasco_venda / 946.0
                        
                        fator_conversao = 0.4294
            
                        qtd_convertida = qtd_final_multiplicada * fator_conversao
                        
                        custo_parcial = qtd_convertida * custo_ml
                        venda_parcial = qtd_convertida * venda_ml
                        
                        custo_total_corantes += custo_parcial
                        venda_total_corantes += venda_parcial
                        
                        resultado['corantes'].append({
                            'letra_codigo': letra_real, 
                            'nome': nome_pigmento, 
                            'quantidade': qtd_final_multiplicada, 
                            'qtd_convertida': qtd_convertida,
                            'custo_parcial': custo_parcial,
                            'venda_parcial': venda_parcial
                        })
        
        resultado['custo_corantes'] = custo_total_corantes
        resultado['venda_corantes'] = venda_total_corantes
        
        resultado['valor_total'] = 0.0 
        resultado['sucesso'] = True

    return resultado


# ==========================================
# PESQUISAS E INTEGRAÇÕES DE VÍNCULOS DE STOCK
# ==========================================

def pesquisar_base_alternativa(query):
    """Busca produtos por nome, código de barras ou interno, retornando no máximo 15 ativos"""
    if len(query) < 3: return []
    
    produtos = Produtos.objects.using('default').filter(
        Q(nome__icontains=query) | Q(cod_barras__icontains=query) | Q(cod_interno__icontains=query)
    ).filter(status='ATIVO')[:15]
    
    return [{
        'cod_interno': p.cod_interno,
        'cod_barras': getattr(p, 'cod_barras', '---') or '---',
        'nome': p.nome,
        'estoque': p.estoque_atual,
        'preco_venda': float(p.preco_venda)
    } for p in produtos]


def buscar_detalhes_base(cod_interno_direto, base_exigida, tamanho):
    """Procura a base exata do catálogo ou através do relacionamento tintométrico (tamanho/base)"""
    produto, nome_substituto = None, None

    if cod_interno_direto:
        produto = Produtos.objects.using('default').filter(cod_interno=cod_interno_direto).first()
        if produto: nome_substituto = produto.nome

    elif base_exigida and tamanho:
        relacao = RelacaoEmbalagensTintometrico.objects.using('tintometrico_db').filter(
            codigo_base_tintometrico=base_exigida, tamanho_codigo=tamanho
        ).first()

        if not relacao:
            return {'status': 'nao_encontrado', 'mensagem': 'Esta combinação ainda não foi vinculada no inventário.'}
        
        produto = Produtos.objects.using('default').filter(cod_interno=relacao.produto_cod_interno_id).first()
    else:
        return {'status': 'erro', 'mensagem': 'Parâmetros insuficientes.'}

    if not produto:
        return {'status': 'erro', 'mensagem': 'O produto não foi encontrado no stock principal!'}

    dados = {
        'cod_interno': produto.cod_interno,
        'cod_barras': produto.cod_barras if produto.cod_barras else '---',
        'nome_base_real': produto.nome,
        'ncm': getattr(produto, 'ncm', ''),
        'csosn': getattr(produto, 'cst_csosn', ''),
        'preco_custo': float(produto.preco_custo),
        'preco_venda': float(produto.preco_venda),
        'estoque_atual': produto.estoque_atual,
        'unidade': produto.unidade
    }
    
    if nome_substituto: dados['nome_substituto'] = nome_substituto
    return {'status': 'sucesso', 'dados': dados}


def processar_salvamento_lote(bases, tamanhos, produtos_cods):
    """Salva múltiplos vínculos do catálogo no banco tintométrico utilizando transação atómica"""
    salvos, falhas = 0, []
    with transaction.atomic(using='tintometrico_db'):
        for base, tamanho, cod_produto in zip(bases, tamanhos, produtos_cods):
            cod_produto = cod_produto.strip()
            if cod_produto:
                try:
                    produto_obj = Produtos.objects.using('default').get(cod_interno=cod_produto)
                    RelacaoEmbalagensTintometrico.objects.using('tintometrico_db').update_or_create(
                        codigo_base_tintometrico=base, tamanho_codigo=tamanho,
                        defaults={'produto_cod_interno': produto_obj}
                    )
                    salvos += 1
                except Produtos.DoesNotExist:
                    falhas.append(cod_produto)
    return salvos, falhas


def obter_vinculo_embalagem(base, tamanho):
    """Consulta a relação entre base e tamanho para retornar o produto exato do stock"""
    relacao = RelacaoEmbalagensTintometrico.objects.using('tintometrico_db').filter(
        codigo_base_tintometrico__iexact=base, tamanho_codigo__iexact=tamanho
    ).first()
    
    if not relacao: return None
    return relacao.produto_cod_interno


def executar_pesquisa_cores(query, offset):
    """Pesquisa as cores no banco utilizando SQL puro com classificação de prioridades"""
    if len(query) < 2: return [], False
    
    resultados_dict = {}
    with connections['tintometrico_db'].cursor() as cursor:
        sql_busca = """
            SELECT TRIM(nome_busca), TRIM(codigo_tecnico),
                CASE 
                    WHEN TRIM(nome_busca) LIKE %s THEN 1
                    WHEN TRIM(nome_busca) LIKE %s THEN 2
                    ELSE 3
                END as prioridade
            FROM cores 
            WHERE nome_busca LIKE %s OR codigo_tecnico LIKE %s 
            ORDER BY prioridade ASC, nome_busca ASC
            LIMIT 26 OFFSET %s
        """
        cursor.execute(sql_busca, [query, f"{query}%", f"%{query}%", f"%{query}%", offset])
        cores_banco = cursor.fetchall()
        
        if not cores_banco: return [], False

        codigos_e_nomes_para_busca = []
        for nome, codigo, _ in cores_banco:
            chave = f"{nome}_{codigo}"
            resultados_dict[chave] = {'nome': nome, 'codigo': codigo, 'combinacoes_validas': []}
            codigos_e_nomes_para_busca.extend([nome.upper(), codigo.upper()])

        placeholders = ', '.join(['%s'] * len(codigos_e_nomes_para_busca))
        cursor.execute(f"""
            SELECT UPPER(TRIM(codigo_cor)), id_linha, id_emb 
            FROM formulas WHERE UPPER(TRIM(codigo_cor)) IN ({placeholders})
        """, codigos_e_nomes_para_busca)
        
        formulas_banco = cursor.fetchall()
        for codigo_cor_formula, id_linha, id_emb in formulas_banco:
            for chave, dados in resultados_dict.items():
                if dados['nome'].upper() == codigo_cor_formula or dados['codigo'].upper() == codigo_cor_formula:
                    dados['combinacoes_validas'].append({'linha': str(id_linha), 'embalagem': str(id_emb)})
                    
    todas_cores = list(resultados_dict.values())
    return todas_cores[:25], len(todas_cores) > 25

