from django.db import models
from django.utils import timezone
from django_cryptography.fields import encrypt
from datetime import timedelta



class ConfiguracaoEmissor(models.Model):
    razao_social = models.CharField(max_length=255, default="TECVAREJO")
    cnpj = models.CharField(max_length=20)
    inscricao_estadual = models.CharField(max_length=50)
    email = models.EmailField(blank=True, null=True)
    cep = models.CharField(max_length=10)
    endereco = models.CharField(max_length=255)
    numero = models.CharField(max_length=20)
    bairro = models.CharField(max_length=100)
    cidade = models.CharField(max_length=100)
    estado = models.CharField(max_length=2)
    codigo_ibge = models.CharField(max_length=15)
    telefone = models.CharField(max_length=20, blank=True, null=True)

    token_gnf = encrypt(models.CharField(max_length=255, blank=True, null=True, verbose_name="Token Gerando Nota Fácil (NotaaS)"))

    AMBIENTE_CHOICES = (
        ('producao', 'Produção (Com Valor Fiscal)'),
        ('homologacao', 'Homologação (Testes)'),
    )
    ambiente_nfe = models.CharField(
        max_length=20,
        choices=[('homologacao', 'Homologação'), ('producao', 'Produção')],
        default='homologacao',
        verbose_name="Ambiente NF-e (Modelo 55)"
    )
    ambiente_nfce = models.CharField(
        max_length=20,
        choices=[('homologacao', 'Homologação'), ('producao', 'Produção')],
        default='homologacao',
        verbose_name="Ambiente NFC-e (Modelo 65)"
    )

    CRT_CHOICES = (
        ('1', '1 - Simples Nacional'),
        ('2', '2 - Simples Nacional - Excesso de Sublimite'),
        ('3', '3 - Regime Normal (Lucro Presumido/Real)'),
        ('4', '4 - Simples Nacional (MEI)'),
    )
    crt = models.CharField(max_length=1, choices=CRT_CHOICES, default='1', verbose_name="Código de Regime Tributário")

    cfop_padrao_interno = models.CharField(max_length=4, default='5102', verbose_name="CFOP Padrão (Dentro do Estado)")
    cfop_padrao_externo = models.CharField(max_length=4, default='6102', verbose_name="CFOP Padrão (Fora do Estado)")
    csosn_padrao = models.CharField(max_length=4, default='102', verbose_name="CSOSN Padrão", help_text="Ex: 102 (Tributada pelo Simples Nacional)")
    natureza_operacao_padrao = models.CharField(max_length=100, default='VENDA DE MERCADORIA', verbose_name="Natureza da Operação")

    csc_id = encrypt(models.CharField(max_length=10, blank=True, null=True, verbose_name="ID do CSC (Token Sefaz)"))
    csc_token = encrypt(models.CharField(max_length=50, blank=True, null=True, verbose_name="Código CSC (Token Sefaz)"))

    def __str__(self):
        return f"{self.razao_social} - {self.cnpj}"

    class Meta:
        verbose_name = "Configuração do Emissor"
        verbose_name_plural = "Configurações do Emissor"


class ConfiguracaoPontos(models.Model):
    tipo_usuario = models.CharField(max_length=20, unique=True)
    pontos_por_real = models.IntegerField(default=1)
    pontos_necessarios_resgate = models.IntegerField(default=30)
    valor_resgate_reais = models.DecimalField(max_digits=10, decimal_places=2, default=1.00)


class ConfiguracaoSistema(models.Model):
    MODULO_STATUS_CHOICES = [
        ('ATIVO', 'Ativo'),
        ('DESLIGADO', 'Desligado'),
        ('TRAVADO', 'Travado (Comercial)'),
    ]

    dias_seguranca_estoque = models.IntegerField(default=15, verbose_name="Dias de Segurança do Estoque")
    modulo_pontuacao_cliente_ativo = models.BooleanField(default=True, verbose_name="Ativar Pontuação para Clientes")
    modulo_pontuacao_pintor_ativo = models.BooleanField(default=True, verbose_name="Ativar Pontuação para Indicantes")
    modulo_tintometrico_ativo = models.BooleanField(default=False, verbose_name="Ativar Módulo Tintométrico (Legado)")
    status_modulo_tintometrico = models.CharField(
        max_length=15,
        choices=MODULO_STATUS_CHOICES,
        default='DESLIGADO',
        verbose_name="Status Módulo Tintométrico"
    )
    status_modulo_fiscal = models.CharField(
        max_length=15,
        choices=MODULO_STATUS_CHOICES,
        default='ATIVO',
        verbose_name="Status Módulo Fiscal"
    )

    # 🔒 Controle de Pagamento / Licenciamento (Etapa 0)
    data_base_pagamento = models.DateField(
        null=True,
        blank=True,
        verbose_name="Data Base de Pagamento",
        help_text="Ex: 30/11/2026. O bloqueio automático ocorre apenas no dia seguinte ao vencimento (30 dias)."
    )
    sistema_travado_manual = models.BooleanField(
        default=False,
        verbose_name="Sistema Travado Manualmente"
    )
    motivo_bloqueio = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Motivo do Bloqueio"
    )

    def data_vencimento(self):
        if not self.data_base_pagamento:
            return None
        return self.data_base_pagamento + timedelta(days=30)

    def status_licenca(self):
        hoje = timezone.localdate()

        if self.sistema_travado_manual:
            return {
                'status': 'BLOQUEADO',
                'manual': True,
                'motivo': self.motivo_bloqueio or 'Sistema bloqueado manualmente pelo desenvolvedor.',
                'vencimento': self.data_vencimento(),
                'dias_restantes': None,
            }

        vencimento = self.data_vencimento()
        if not vencimento:
            return {
                'status': 'SEM_DATA',
                'manual': False,
                'motivo': None,
                'vencimento': None,
                'dias_restantes': None,
            }

        dias_restantes = (vencimento - hoje).days

        # Só bloqueia no dia SEGUINTE ao vencimento (dias_restantes < 0)
        if dias_restantes < 0:
            return {
                'status': 'BLOQUEADO',
                'manual': False,
                'motivo': f'Pagamento em atraso. Vencimento em {vencimento.strftime("%d/%m/%Y")}.',
                'vencimento': vencimento,
                'dias_restantes': dias_restantes,
            }

        if dias_restantes <= 7:
            return {
                'status': 'AVISO',
                'manual': False,
                'motivo': None,
                'vencimento': vencimento,
                'dias_restantes': dias_restantes,
            }

        return {
            'status': 'EM_DIA',
            'manual': False,
            'motivo': None,
            'vencimento': vencimento,
            'dias_restantes': dias_restantes,
        }

    def confirmar_pagamento(self, data_pagamento=None):
        """
        Regra de renovação inteligente:
        - Pago em atraso (após a data base): nova data base = data do pagamento.
        - Pago antes ou na data base: mantém a data base atual.
        """
        data_pag = data_pagamento or timezone.localdate()

        if not self.data_base_pagamento or data_pag > self.data_base_pagamento:
            self.data_base_pagamento = data_pag

        self.sistema_travado_manual = False
        self.motivo_bloqueio = None
        self.save()

    class Meta:
        verbose_name = "Configuração do Sistema"
        verbose_name_plural = "Configurações do Sistema"


class LojaFilial(models.Model):
    nome = models.CharField(max_length=100, unique=True, help_text="Ex: Matriz Centro")
    codigo_ibge = models.CharField(max_length=10, help_text="Ex: 3550308")
    ultima_busca_feriados = models.DateField(null=True, blank=True)

    def precisa_atualizar_feriados(self):
        if not self.ultima_busca_feriados:
            return True
        dias_passados = (timezone.now().date() - self.ultima_busca_feriados).days
        return dias_passados >= 90

    def __str__(self):
        return self.nome


class FeriadoLocal(models.Model):
    loja = models.ForeignKey(LojaFilial, on_delete=models.CASCADE, related_name="feriados")
    data = models.DateField()
    nome = models.CharField(max_length=150)
    tipo = models.CharField(max_length=50)

    class Meta:
        unique_together = ('loja', 'data')

    def __str__(self):
        return f"{self.data.strftime('%d/%m/%Y')} - {self.nome} ({self.loja.nome})"


class TaxasMaquininha(models.Model):
    METODO_CHOICES = [
        ('CARTAO_DEBITO', 'Cartão de Débito'),
        ('CARTAO_CREDITO', 'Cartão de Crédito'),
    ]
    metodo = models.CharField(max_length=20, choices=METODO_CHOICES)
    parcelas = models.IntegerField(default=1, help_text="1 para à vista, 2 até 12 para parcelado")
    taxa_percentual = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, help_text="Ex: 3.50 para 3,5%")
    taxa_fixa = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, help_text="Taxa fixa em R$ por transação (opcional)")

    valor_minimo = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, help_text="Valor mínimo da compra para liberar esta parcela")
    valor_maximo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Valor máximo (Deixe em branco para sem limite)")

    class Meta:
        db_table = 'inventario_taxas_maquininha'
        unique_together = ('metodo', 'parcelas')
        verbose_name = "Taxa de Maquininha"
        verbose_name_plural = "Taxas de Maquininha"

    def __str__(self):
        tipo_pagamento = "Débito" if self.metodo == 'CARTAO_DEBITO' else "Crédito"
        vista_ou_parcela = "À Vista" if self.parcelas == 1 else f"{self.parcelas}x"
        return f"{tipo_pagamento} {vista_ou_parcela} - {self.taxa_percentual}%"


class AuditoriaSistema(models.Model):
    ACAO_CHOICES = [
        ('ABERTURA_CAIXA', 'Abertura de Caixa'),
        ('FECHAMENTO_CAIXA', 'Fechamento de Caixa'),
        ('SANGRIA', 'Sangria de Caixa'),
        ('DESBLOQUEIO', 'Desbloqueio / Pausa de Caixa'),
        ('ESTORNO', 'Estorno de Venda'),
        ('ALTERACAO_PRECO', 'Alteração de Preço / Cadastro'),
        ('ACESSO_NEGADO', 'Tentativa de Acesso Negado'),
    ]

    data_hora = models.DateTimeField(default=timezone.now)
    usuario = models.CharField(max_length=100)
    perfil = models.CharField(max_length=50)
    acao = models.CharField(max_length=50, choices=ACAO_CHOICES)
    descricao = models.TextField()
    autorizador = models.CharField(max_length=100, blank=True, null=True)
    ip_origem = models.GenericIPAddressField(blank=True, null=True)

    class Meta:
        db_table = 'inventario_auditoria_sistema'
        ordering = ['-data_hora']
        verbose_name = "Auditoria do Sistema"
        verbose_name_plural = "Auditorias do Sistema"

    def __str__(self):
        return f"[{self.data_hora.strftime('%d/%m/%Y %H:%M')}] {self.usuario} ({self.acao})"
    