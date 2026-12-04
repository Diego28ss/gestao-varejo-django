from django.db import models
from inventario.models import Usuarios  # Importe para vincular quem criou o inventário


# 🚀 NOVA TABELA: ENDEREÇAMENTO INTELIGENTE (WMS)
class SessaoEstoque(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome


class Marca(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome


class Familia(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome


class UnidadeMedida(models.Model):
    nome = models.CharField(max_length=20, unique=True)
    criada_por_xml = models.BooleanField(default=False)

    class Meta:
        db_table = 'inventario_un'
        ordering = ['nome']

    def save(self, *args, **kwargs):
        if self.nome:
            self.nome = self.nome.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome


class Produtos(models.Model):
    nome = models.CharField(max_length=255)
    cod_barras = models.CharField(max_length=255, blank=True, null=True)
    codigo_barras_gerado = models.BooleanField(
        default=False,
        help_text="Indica se o código de barras foi gerado internamente pelo sistema"
    )
    cod_forn = models.CharField(max_length=100, blank=True, null=True)
    aviso_estoque = models.CharField(max_length=255, blank=True, null=True)
    preco_custo = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    margem_lucro = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    preco_venda = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    estoque_atual = models.IntegerField(default=0)
    qtd_em_transito = models.IntegerField(default=0)
    data_previsao_chegada = models.DateField(blank=True, null=True)
    unidade = models.CharField(max_length=10, default='UN')
    cod_interno = models.CharField(max_length=50, unique=True, blank=True, null=True)
    status = models.CharField(max_length=20, default='ATIVO')
    cor = models.CharField(max_length=100, blank=True, null=True)
    marca = models.ForeignKey(Marca, on_delete=models.SET_NULL, null=True, blank=True)
    familia = models.ForeignKey(Familia, on_delete=models.SET_NULL, null=True, blank=True)

    # 🚀 VÍNCULO DE APRENDIZADO: Onde este produto fica guardado?
    sessao_estoque = models.ForeignKey(
        'SessaoEstoque',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="produtos"
    )

    es_base_tintometrica = models.BooleanField(default=False)

    # ==========================================
    # 🚀 CAMPOS FISCAIS DO PRODUTO
    # ==========================================
    ncm = models.CharField(max_length=15, blank=True, null=True, help_text="Nomenclatura Comum do Mercosul")
    cest = models.CharField(max_length=10, blank=True, null=True, help_text="Exigido se houver Retenção ICMS (ST)")
    cst_csosn = models.CharField(max_length=4, blank=True, null=True, help_text="Ex: 102, 500. Se vazio, usa o da Loja.")
    cfop_especifico = models.CharField(max_length=4, blank=True, null=True, help_text="Ex: 5102, 5405. Se vazio, usa o da Loja.")
    origem = models.CharField(max_length=1, default='0', help_text="0 - Nacional, 1 - Estrangeira Importação Direta, etc.")
    aliquota_icms = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)
    unidade_tributavel = models.CharField(max_length=10, default='UN')

    def __str__(self):
        return f"{self.cod_interno} - {self.nome}"

    def save(self, *args, **kwargs):
        if not self.cod_interno:
            ultimo = Produtos.objects.all().order_by('id').last()
            self.cod_interno = (
                str(int(ultimo.cod_interno) + 1).zfill(6)
                if ultimo and ultimo.cod_interno and ultimo.cod_interno.isdigit()
                else "000001"
            )
        super().save(*args, **kwargs)


# ==========================================
# 🚀 NOVA TABELA: GESTÃO DE RUPTURA DE ESTOQUE
# ==========================================
class RupturaEstoque(models.Model):
    produto = models.ForeignKey(Produtos, on_delete=models.CASCADE, related_name="rupturas")
    quantidade_perdida = models.IntegerField(default=1)
    data_registro = models.DateTimeField(auto_now_add=True)
    resolvido = models.BooleanField(default=False)

    def __str__(self):
        return f"Ruptura: {self.produto.nome} ({self.quantidade_perdida} {self.produto.unidade})"


# ==========================================
# 🚀 NOVAS TABELAS: INVENTÁRIO POR SESSÃO
# ==========================================
class InventarioSessao(models.Model):
    STATUS_CHOICES = [
        ('ABERTO', 'Aberto (Em Contagem)'),
        ('FINALIZADO', 'Finalizado (Auditado)')
    ]

    data_inicio = models.DateTimeField(auto_now_add=True)
    data_finalizacao = models.DateTimeField(null=True, blank=True)
    criado_por = models.ForeignKey('Usuarios', on_delete=models.SET_NULL, null=True, related_name="inventarios_criados")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ABERTO')

    filtro_marca = models.ForeignKey(Marca, on_delete=models.SET_NULL, null=True, blank=True)
    filtro_familia = models.ForeignKey(Familia, on_delete=models.SET_NULL, null=True, blank=True)
    filtro_unidade = models.CharField(max_length=10, blank=True, null=True)

    # 🚀 PASSO 4: RESUMO FINANCEIRO
    valor_sobra = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    valor_perda = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def qtd_itens_contados(self):
        return self.itens_contados.filter(contado=True).count()

    def qtd_itens_esperados(self):
        return self.itens_contados.count()

    def __str__(self):
        return f"Rotativo #{self.id} - {self.status}"


class InventarioItem(models.Model):
    sessao = models.ForeignKey(InventarioSessao, on_delete=models.CASCADE, related_name="itens_contados")
    produto = models.ForeignKey(Produtos, on_delete=models.CASCADE)

    # Congela o estoque que o sistema achava que tinha no momento da criação (Snapshot)
    saldo_sistema = models.IntegerField(default=0)

    # Quantidade real que o operador contou na prateleira
    saldo_fisico = models.IntegerField(default=0)

    # 🚀 TRAVA DE OMISSOS: Diferencia "Contei zero" de "Esqueci de contar"
    contado = models.BooleanField(default=False)

    data_contagem = models.DateTimeField(auto_now_add=True)

    @property
    def divergencia(self):
        return self.saldo_fisico - self.saldo_sistema

    def __str__(self):
        return f"{self.produto.nome} | Físico: {self.saldo_fisico} vs Sis: {self.saldo_sistema}"


class Kardex(models.Model):
    data_movimento = models.DateTimeField(auto_now_add=True)
    tipo_movimento = models.CharField(max_length=20)
    quantidade = models.IntegerField()
    saldo_anterior = models.IntegerField()
    saldo_novo = models.IntegerField()
    motivo = models.CharField(max_length=255)
    custo_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    valor_total = models.DecimalField(max_digits=10, decimal_places=2)

    # Relações usando strings para evitar erros de importação circular
    operador = models.ForeignKey('Usuarios', on_delete=models.SET_NULL, null=True, blank=True)
    produto = models.ForeignKey('Produtos', on_delete=models.CASCADE)

    class Meta:
        db_table = 'inventario_kardex'


class AlertaPreco(models.Model):
    ORIGEM_CHOICES = [
        ('MANUAL', 'Manual (Cadastro)'),
        ('AUTOMATICA', 'Automática (XML NFe)')
    ]

    produto = models.ForeignKey(Produtos, on_delete=models.CASCADE, related_name="alertas_preco")

    # Custo
    custo_anterior = models.DecimalField(max_digits=10, decimal_places=2)
    custo_novo = models.DecimalField(max_digits=10, decimal_places=2)

    # Venda
    venda_anterior = models.DecimalField(max_digits=10, decimal_places=2)
    venda_novo = models.DecimalField(max_digits=10, decimal_places=2)

    origem = models.CharField(max_length=20, choices=ORIGEM_CHOICES)
    data_alteracao = models.DateTimeField(auto_now_add=True)

    # Controle de resolução
    resolvido = models.BooleanField(default=False)

    def __str__(self):
        return f"Alerta {self.produto.nome} - {self.origem} (Resolvido: {self.resolvido})"


# ==========================================
# 🚀 NOVA TABELA: AUDITORIA DE ESTOQUE (Fase 11)
# ==========================================
class AuditoriaEstoque(models.Model):
    TIPO_CHOICES = [
        ('ACERTO_MANUAL', 'Acerto Manual Livre'),
        ('BIPAGEM_ACERTO', 'Bipagem de Acerto'),
        ('CANCELAMENTO_NFE', 'Cancelamento de NFe'),
        ('ESTORNO_VENDA', 'Estorno de Venda/Pedido'),
        ('ENTRADA_NOTA', 'Entrada de NFe'),
        ('PERDA_AVARIA', 'Perda / Avaria'),
    ]

    produto = models.ForeignKey(Produtos, on_delete=models.CASCADE, related_name="historico_auditoria")
    usuario = models.ForeignKey(Usuarios, on_delete=models.SET_NULL, null=True, related_name="auditorias_realizadas")
    data_alteracao = models.DateTimeField(auto_now_add=True)

    tipo_operacao = models.CharField(max_length=50, choices=TIPO_CHOICES)
    motivo = models.CharField(max_length=255, help_text="Justificativa técnica da alteração")

    saldo_anterior = models.IntegerField()
    saldo_novo = models.IntegerField()
    variacao = models.IntegerField(help_text="Valor positivo (entrou no estoque) ou negativo (saiu)")

    def __str__(self):
        return f"Auditoria: {self.produto.nome} | {self.tipo_operacao} | {self.variacao} UN"


# ==========================================
# 🚀 NOVA TABELA: HISTÓRICO DE CÓDIGOS DE BARRAS (XML)
# ==========================================
class HistoricoCodigoBarras(models.Model):
    produto = models.ForeignKey(Produtos, on_delete=models.CASCADE, related_name="historico_codigos_barras")
    codigo_antigo = models.CharField(max_length=255)
    codigo_novo = models.CharField(max_length=255)
    numero_nfe = models.CharField(max_length=50, blank=True, null=True)
    usuario = models.ForeignKey(Usuarios, on_delete=models.SET_NULL, null=True, blank=True)
    data_alteracao = models.DateTimeField(auto_now_add=True)
    visto = models.BooleanField(default=False)

    class Meta:
        ordering = ['-data_alteracao']

    def __str__(self):
        return f"{self.produto.nome}: {self.codigo_antigo} -> {self.codigo_novo}"
    