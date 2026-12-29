from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from inventario.views.suporte import suporte_views

# 🚀 NOVOS MÓDULOS DE VIEWS DO ESTOQUE
from inventario.views.estoque import (
    estoque_entrada_views, estoque_inventario_views, estoque_catalogo_views,
    estoque_compras_views, estoque_operacoes_views
)

# 🚀 NOVOS MÓDULOS DE VIEWS DO BLOCO 1
from inventario.views.auth import auth_views
from inventario.views.dashboard import dashboard_views
from inventario.views.configuracoes import configuracoes_views, dev, auxiliares_views

# 🚀 NOVOS MÓDULOS DE VIEWS DO BLOCO 2 (Fase 8, 9 e 10)
from inventario.views.clientes import clientes_views
from inventario.views.rh import equipe_views, ponto_views, relatorios_rh_views

# 🚀 NOVOS MÓDULOS DE VIEWS DO BLOCO 3 (Fase 11, 12, Relatórios, Gerência e Tintométrico)
from inventario.views.vendas import retaguarda_views, pdv_views, relatorios_views
from inventario.views.gerencia import gerencia_views
from inventario.views.tintometrico import tintometrico_views

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # 🚀 FASE 6: AUTENTICAÇÃO E DASHBOARD
    path('', auth_views.tela_login, name='login'),
    path('logout/', auth_views.logout, name='logout'),
    path('painel/', dashboard_views.painel_principal, name='painel_principal'),

    # 🚀 FASE 7: ÁREA DE DESENVOLVEDOR
    path('dev/licenca/salvar/', dev.salvar_licenca_dev, name='salvar_licenca_dev'),
    path('dev/licenca/confirmar-pagamento/', dev.confirmar_pagamento_dev, name='confirmar_pagamento_dev'),
    path('api/dev/destravar-sistema/', dev.api_destravar_sistema_dev, name='api_destravar_sistema_dev'),
    path('dev/painel/', dev.tela_painel_dev, name='tela_painel_dev'),
    path('dev/loja/salvar/', dev.salvar_loja, name='salvar_loja'),
    path('dev/loja/excluir/<int:loja_id>/', dev.excluir_loja, name='excluir_loja'),
    path('dev/painel/salvar-ambientes/', dev.salvar_ambientes_dev, name='salvar_ambientes_dev'),

    # 🚀 FASE 7 e 9: DASHBOARD DE CONFIGURAÇÕES ERP (BLOCO B)
    path('gerenciapainel/configuracoes/', configuracoes_views.tela_configuracoes_sistema, name='tela_configuracoes_sistema'),
    path('gerenciapainel/configuracoes/salvar/', configuracoes_views.salvar_configuracoes_sistema, name='salvar_configuracoes_sistema'),
    path('gerenciapainel/configuracoes/loja/', configuracoes_views.config_loja, name='config_loja'),
    path('gerenciapainel/configuracoes/fidelidade/', configuracoes_views.config_fidelidade, name='config_fidelidade'),
    path('gerenciapainel/configuracoes/estoque/', configuracoes_views.config_estoque, name='config_estoque'),
    path('gerenciapainel/configuracoes/auxiliares/', configuracoes_views.config_auxiliares, name='config_auxiliares'),
    path('api/auxiliares/', configuracoes_views.api_gerenciar_auxiliares, name='api_gerenciar_auxiliares'),
    path('gerenciapainel/configuracoes/maquininha/', configuracoes_views.config_maquininha, name='config_maquininha'),

    # 🚀 FASE 8: CLIENTES E FIDELIDADE (CRM)
    path('clientes/', clientes_views.tela_consultar_clientes, name='tela_consultar_clientes'),
    path('clientes/editar/', clientes_views.salvar_edicao_cliente, name='salvar_edicao_cliente'),
    path('clientes/excluir/<int:id>/', clientes_views.excluir_cliente, name='excluir_cliente'),
    path('api/historico-cliente/', clientes_views.api_historico_cliente, name='api_historico_cliente'),
    path('api/clientes/<str:cliente_id>/historico/', clientes_views.api_historico_cliente, name='api_historico_cliente_legado'),
    path('gerencia/pontos/', clientes_views.tela_manutencao_pontos, name='tela_manutencao_pontos'),
    path('gerencia/pontos/salvar/', clientes_views.salvar_configuracao_pontos, name='salvar_configuracao_pontos'),

    # 🚀 FASE 9 e 10: RECURSOS HUMANOS (EQUIPE E PONTO)
    path('gerencia/colaboradores/', equipe_views.tela_colaboradores, name='tela_colaboradores'),
    path('gerencia/colaboradores/salvar/', equipe_views.salvar_colaborador, name='salvar_colaborador'),
    path('gerencia/colaboradores/excluir/<int:id>/', equipe_views.excluir_colaborador, name='excluir_colaborador'),
    path('ponto/', ponto_views.tela_ponto, name='tela_ponto'),
    path('ponto/registrar/', ponto_views.registrar_batida, name='registrar_batida'),
    path('api/relatorio-ponto/pdf/', relatorios_rh_views.gerar_pdf_ponto, name='gerar_pdf_ponto'),
    path('gerenciapainel/relatoriospainel/relatorioponto/', relatorios_rh_views.tela_relatorio_ponto, name='tela_relatorio_ponto'),
    path('api/relatorio-ponto/dados/', relatorios_rh_views.api_dados_ponto, name='api_dados_ponto'),
    path('api/relatorio-ponto/justificar/', relatorios_rh_views.api_salvar_justificativa, name='api_salvar_justificativa'),
    

    # ==========================================
    # 🚀 FASE 12: FRENTE DE CAIXA (PDV) E LOBBY DE CAIXAS
    # ==========================================
    path('pdv/', pdv_views.tela_pdv, name='tela_pdv'),
    path('api/consultar-pontos/', pdv_views.api_consultar_pontos, name='api_consultar_pontos'),
    path('api/salvar-venda/', pdv_views.api_salvar_venda, name='api_salvar_venda'),
    path('api/buscar-produtos/', pdv_views.api_buscar_produtos, name='api_buscar_produtos'),
    path('api/registrar-ruptura/', pdv_views.api_registrar_ruptura, name='api_registrar_ruptura'),
    path('api/situacao-estoque/<int:produto_id>/', pdv_views.api_consultar_situacao_estoque, name='api_consultar_situacao_estoque'),
    path('api/retomar-caixa/', pdv_views.api_retomar_caixa, name='api_retomar_caixa'),
    
    # 🚀 ROTA DO MOTOR FINANCEIRO
    path('api/taxas-maquininha/', pdv_views.api_taxas_maquininha, name='api_taxas_maquininha'),
    
    # NOVAS ROTAS DO CAIXA (BLOCO A)
    path('painelpdv/', pdv_views.tela_painel_pdv, name='tela_painel_pdv'),
    path('api/abrir-caixa/', pdv_views.api_abrir_caixa, name='api_abrir_caixa'),
    path('api/fechar-caixa/', pdv_views.api_fechar_caixa, name='api_fechar_caixa'),
    path('imprimir-cupom/<str:tipo>/<int:id_operacao>/', pdv_views.imprimir_comprovante_caixa, name='imprimir_comprovante_caixa'),
    path('api/sangria-caixa/', pdv_views.api_sangria_caixa, name='api_sangria_caixa'),
    

    # 🚀 FASE 3: CATÁLOGO DE PRODUTOS E PAINEL
    path('estoquepainel/', estoque_catalogo_views.tela_painel_estoque, name='tela_painel_estoque'),
    path('estoquepainel/estoque/', estoque_catalogo_views.tela_estoque_produtos, name='tela_estoque_produtos'),
    path('estoque/salvar/', estoque_catalogo_views.salvar_produto, name='salvar_produto'),
    path('estoque/excluir/<int:id>/', estoque_catalogo_views.excluir_produto, name='excluir_produto'),
    path('api/produto-por-codigo/', estoque_catalogo_views.api_produto_por_codigo, name='api_produto_por_codigo'),
    path('api/gerar-codigo-barras/', estoque_catalogo_views.api_gerar_codigo_barras, name='api_gerar_codigo_barras'),
    path('estoquepainel/relatorio-auditoria/', estoque_operacoes_views.tela_relatorio_auditoria, name='tela_relatorio_auditoria'),
    
    # 🚀 FASE 1: ENTRADA DE NFe E CARGAS
    path('estoquepainel/entrada-carga/', estoque_entrada_views.tela_entrada_carga, name='tela_entrada_carga'),
    path('api/importar-xml/', estoque_entrada_views.api_importar_xml, name='api_importar_xml'),
    path('api/pesquisar-produto-nfe/', estoque_entrada_views.api_pesquisar_produto_nfe, name='api_pesquisar_produto_nfe'),
    path('api/efetivar-nfe/', estoque_entrada_views.api_efetivar_nfe, name='api_efetivar_nfe'),
    path('api/estornar-nfe/', estoque_entrada_views.api_estornar_nfe, name='api_estornar_nfe'),
    
    # 🚀 FASE 2: INVENTÁRIO ROTATIVO DINÂMICO
    path('estoquepainel/inventario-sessao/', estoque_inventario_views.tela_inventario_dinamico, name='tela_inventario_dinamico'),
    path('estoquepainel/inventario-sessao/novo/', estoque_inventario_views.criar_novo_inventario_dinamico, name='criar_novo_inventario_dinamico'),
    path('estoquepainel/inventario-sessao/<int:sessao_id>/', estoque_inventario_views.tela_contagem_dinamica, name='tela_contagem_dinamica'),
    path('api/inventario/bipar-dinamico/', estoque_inventario_views.api_bipar_item_dinamico, name='api_bipar_item_dinamico'),
    path('api/inventario/revisao-omissos/<int:sessao_id>/', estoque_inventario_views.api_revisao_omissos, name='api_revisao_omissos'),
    path('api/inventario/atualizar-qtd-dinamico/', estoque_inventario_views.api_atualizar_quantidade_dinamico, name='api_atualizar_quantidade_dinamico'),
    path('api/inventario/reduzir-dinamico/', estoque_inventario_views.api_reduzir_item_dinamico, name='api_reduzir_item_dinamico'),
    path('api/inventario/finalizar-dinamico/<int:sessao_id>/', estoque_inventario_views.api_finalizar_inventario_dinamico, name='api_finalizar_inventario_dinamico'),
    path('api/inventario/excluir/<int:sessao_id>/', estoque_inventario_views.api_excluir_inventario, name='api_excluir_inventario'),
    path('estoquepainel/inventario-sessao/relatorio/<int:sessao_id>/', estoque_inventario_views.tela_relatorio_inventario, name='tela_relatorio_inventario'),
    path('estoquepainel/inventario-sessao/pdf/<int:sessao_id>/', estoque_inventario_views.gerar_pdf_inventario, name='gerar_pdf_inventario'),

    # 🚀 INVENTÁRIO GERAL (CONTAGEM CEGA MULTI-OPERADOR + SOBREPOSIÇÃO TOTAL)
    path('estoquepainel/inventario-geral/', estoque_inventario_views.tela_inventario_geral, name='tela_inventario_geral'),
    path('estoquepainel/inventario-geral/iniciar/', estoque_inventario_views.iniciar_novo_inventario_geral, name='iniciar_novo_inventario_geral'),
    path('estoquepainel/inventario-geral/<int:sessao_id>/', estoque_inventario_views.tela_contagem_inventario_geral, name='tela_contagem_inventario_geral'),
    path('estoquepainel/inventario-geral/relatorio/<int:sessao_id>/', estoque_inventario_views.tela_relatorio_inventario_geral, name='tela_relatorio_inventario_geral'),
    path('api/inventario-geral/bipar/', estoque_inventario_views.api_bipar_inventario_geral, name='api_bipar_inventario_geral'),
    path('api/inventario-geral/corrigir-lancamento/', estoque_inventario_views.api_corrigir_lancamento_geral, name='api_corrigir_lancamento_geral'),
    path('api/inventario-geral/previa/<int:sessao_id>/', estoque_inventario_views.api_previa_inventario_geral, name='api_previa_inventario_geral'),
    path('api/inventario-geral/finalizar/<int:sessao_id>/', estoque_inventario_views.api_finalizar_inventario_geral, name='api_finalizar_inventario_geral'),
    path('api/inventario-geral/cancelar/<int:sessao_id>/', estoque_inventario_views.api_cancelar_inventario_geral, name='api_cancelar_inventario_geral'),

    # 🚀 FASE 4: COMPRAS, VMD E RUPTURAS
    path('estoquepainel/suprir-estoque/', estoque_compras_views.tela_suprir_estoque, name='tela_suprir_estoque'),
    path('estoquepainel/suprir-estoque/pdf/', estoque_compras_views.gerar_pdf_suprimentos, name='gerar_pdf_suprimentos'),
    path('estoquepainel/carrinho-pedido/', estoque_compras_views.tela_carrinho_pedido, name='tela_carrinho_pedido'),
    path('api/resolver-ruptura/<int:produto_id>/', estoque_compras_views.api_resolver_ruptura, name='api_resolver_ruptura'),
    path('api/registrar-encomenda/<int:produto_id>/', estoque_compras_views.api_registrar_encomenda, name='api_registrar_encomenda'),
    path('api/finalizar-carrinho-gerente/', estoque_compras_views.api_finalizar_carrinho_gerente, name='api_finalizar_carrinho_gerente'),

    # ==========================================
    # 🚀 FASE 5 E 12: OPERAÇÕES (AUDITORIA, ACERTO E ETIQUETAS)
    # ==========================================
    path('estoquepainel/auditoria-diaria/', estoque_operacoes_views.tela_auditoria_diaria, name='tela_auditoria_diaria'),
    path('estoquepainel/auditoria-diaria/gerar/', estoque_operacoes_views.gerar_missao_matinal, name='gerar_missao_matinal'),
    path('estoquepainel/alertas-preco/', estoque_operacoes_views.tela_alertas_preco, name='tela_alertas_preco'),
    path('api/inventario/resolver-alerta-preco/<int:alerta_id>/', estoque_operacoes_views.api_resolver_alerta_preco, name='api_resolver_alerta_preco'),
    path('api/resolver-alerta-custo/', estoque_operacoes_views.api_resolver_alerta_custo, name='api_resolver_alerta_custo'), 
    path('estoquepainel/etiquetas/', estoque_operacoes_views.tela_imprimir_etiquetas, name='tela_imprimir_etiquetas'),
    path('api/etiquetas/buscar-produto/', estoque_operacoes_views.api_buscar_produto_etiqueta, name='api_buscar_produto_etiqueta'),
    path('api/etiquetas/gerar-pdf/', estoque_operacoes_views.api_gerar_pdf_etiquetas, name='api_gerar_pdf_etiquetas'),
    
    # 🚀 NOVAS ROTAS DO BLOCO 5 - ACERTO DE ESTOQUE E AUDITORIA (FASE 12)
    path('estoquepainel/acerto-estoque/', estoque_operacoes_views.tela_acerto_estoque, name='tela_acerto_estoque'),
    path('api/processar-acerto-estoque/', estoque_operacoes_views.api_processar_acerto, name='api_processar_acerto_estoque'),

    # ==========================================
    # 🚀 FASE 11: RETAGUARDA DE PEDIDOS
    # ==========================================
    path('paineldepedidos/', retaguarda_views.tela_painel_pedidos, name='painel_pedidos'),
    path('paineldepedidos_alias/', retaguarda_views.tela_painel_pedidos, name='tela_painel_pedidos'),
    path('gerarpedido/', retaguarda_views.gerar_novo_pedido, name='gerar_novo_pedido'),
    path('novopedido/', retaguarda_views.tela_novo_pedido, name='tela_novo_pedido'),
    path('novopedido/<int:pedido_id>/', retaguarda_views.tela_novo_pedido, name='tela_novo_pedido_reabrir'),
    path('api/pdv/cancelar-pedido/<int:pedido_id>/', retaguarda_views.api_cancelar_pedido, name='api_cancelar_pedido'),
    path('api/pdv/pedidos-pendentes/', retaguarda_views.api_pedidos_pendentes, name='api_pedidos_pendentes'),
    path('api/pdv/importar-pedido/<int:pedido_id>/', retaguarda_views.api_importar_pedido, name='api_importar_pedido'),
    path('api/pdv/faturar-pedido/<int:pedido_id>/', retaguarda_views.api_faturar_pedido, name='api_faturar_pedido'),
    path('api/pedidos/cancelar/<int:pedido_id>/', retaguarda_views.api_cancelar_pedido, name='api_cancelar_pedido_painel'),
    path('api/pedidos/reabrir/<int:pedido_id>/', retaguarda_views.api_reabrir_pedido, name='api_reabrir_pedido'),
    path('api/pedidos/estornar/<int:pedido_id>/', retaguarda_views.api_estornar_faturamento, name='api_estornar_faturamento'),
    path('venda/ticket-pedido/<int:pedido_id>/', retaguarda_views.imprimir_ticket_pedido, name='imprimir_ticket_pedido'),
    
    # 🚀 FASE 13: CONFIGURAÇÕES E AUXILIARES
    path('gerencia/auxiliares/', auxiliares_views.tela_marcas, name='tela_gerencia_auxiliares'),
    path('gerencia/marcas/', auxiliares_views.tela_marcas, name='tela_marcas'),
    path('gerencia/familias/', auxiliares_views.tela_familias, name='tela_familias'),
    path('gerencia/auxiliares/marca/salvar/', auxiliares_views.salvar_marca, name='salvar_marca'),
    path('gerencia/auxiliares/marca/excluir/<int:id>/', auxiliares_views.excluir_marca, name='excluir_marca'),
    path('gerencia/auxiliares/family/salvar/', auxiliares_views.salvar_familia, name='salvar_familia'),
    path('gerencia/auxiliares/family/excluir/<int:id>/', auxiliares_views.excluir_familia, name='excluir_familia'),

    # 🚀 RELATÓRIOS E CUPÕES
    path('gerencia/relatorios/', relatorios_views.tela_relatorios, name='tela_relatorios'),
    path('venda/cupom/<int:id>/', relatorios_views.imprimir_cupom, name='imprimir_cupom'),
    path('venda/cupom-a4/<int:id>/', relatorios_views.imprimir_cupom_a4, name='imprimir_cupom_a4'),
    path('cupom_a4/<int:id>/', relatorios_views.imprimir_cupom_a4, name='atalho_cupom_a4'),
    
    # 🚀 GERÊNCIA E MÓDULO FISCAL
    path('gerenciapainel/', gerencia_views.tela_painel_gerencia, name='tela_painel_gerencia'),
    path('gerenciapainel/centrofiscal/', gerencia_views.tela_centro_fiscal, name='tela_centro_fiscal'),
    path('gerenciapainel/relatoriospainel/', gerencia_views.tela_relatorios_painel, name='tela_relatorios_painel'),
    path('gerenciapainel/relatoriospainel/comissao/', gerencia_views.relatorio_comissao, name='relatorio_comissao'),
    path('gerenciapainel/relatoriospainel/codigos-barras-xml/', gerencia_views.tela_relatorio_codigos_barras_xml, name='tela_relatorio_codigos_barras_xml'),
    path('gerenciapainel/emitirnota/', gerencia_views.emitir_notas, name='emitir_notas'),
    path('gerenciapainel/consultanfe/', gerencia_views.tela_consulta_nfe, name='tela_consulta_nfe'),
    path('gerenciapainel/consultanfce/', gerencia_views.tela_consulta_nfce, name='tela_consulta_nfce'), 
    path('gerenciapainel/devolucoes/', gerencia_views.tela_devolucoes, name='tela_devolucoes'),

    # APIs Fiscais e Webhooks
    path('api/fiscal/acionar-emissao/', gerencia_views.api_acionar_emissao, name='api_acionar_emissao'),
    path('api/fiscal/detalhes-venda/', gerencia_views.api_detalhes_venda, name='api_detalhes_venda'),
    path('api/fiscal/buscar-cliente/', gerencia_views.api_buscar_cliente, name='api_buscar_cliente'),
    path('api/fiscal/consultar-status/', gerencia_views.api_consultar_status_nfe, name='api_consultar_status_nfe'),
    path('api/fiscal/cancelar-nota/', gerencia_views.api_cancelar_nota, name='api_cancelar_nota'),
    path('api/fiscal/imprimir-danfe/<int:venda_id>/', gerencia_views.imprimir_danfe_nfe, name='imprimir_danfe_nfe'),
    path('api/fiscal/baixar-xml/<int:venda_id>/', gerencia_views.baixar_xml_nfe, name='baixar_xml_nfe'),
    path('api/fiscal/enviar-email-nota/', gerencia_views.api_enviar_email_nota, name='api_enviar_email_nota'),
    path('api/fiscal/emitir-devolucao/', gerencia_views.api_emitir_devolucao, name='api_emitir_devolucao'),
    path('api/fiscal/exportar-xmls/', gerencia_views.api_exportar_xmls, name='api_exportar_xmls'),
    path('api/webhook-notaas/', gerencia_views.api_webhook_notaas, name='webhook_notaas'),

    # ==========================================
    # 🚀 TINTOMÉTRICO (Bloco 4)
    # ==========================================
    path('tintometricopainel/', tintometrico_views.tela_painel_tintometrico, name='painel_tintometrico'),
    path('tintometricopainel/<str:marca>/', tintometrico_views.tela_tintometrico, name='tela_tintometrico'),
    path('api/buscar-cores/', tintometrico_views.api_buscar_cores, name='api_buscar_cores'),
    path('consultar-dados-embalagem/', tintometrico_views.consultar_dados_embalagem, name='consultar_dados_embalagem'),
    path('cadastrar-vinculo/', tintometrico_views.cadastrar_tintometrico, name='lista_tintometrico'),
    path('api/buscar-detalhes-base/', tintometrico_views.api_buscar_detalhes_base, name='api_buscar_detalhes_base'),
    path('api/pesquisar-base-alternativa/', tintometrico_views.api_pesquisar_base_alternativa, name='api_pesquisar_base_alternativa'),
    path('api/vincular-base/', tintometrico_views.api_vincular_base, name='api_vincular_base'),
    path('api/desvincular-base/', tintometrico_views.api_desvincular_base, name='api_desvincular_base'),
    
    # 🤖 SUPORTE INTELIGENTE 24H (GEMINI)
    path('api/suporte-ia/', suporte_views.api_chat_suporte, name='api_chat_suporte'),
    path('api/suporte-ia/feedback/', suporte_views.api_feedback_suporte, name='api_feedback_suporte'),
    path('api/suporte-ia/ensinar/', suporte_views.api_ensinar_ia, name='api_ensinar_ia'),
    path('gerenciapainel/aprendizado-ia/', suporte_views.tela_aprendizado_ia, name='tela_aprendizado_ia'),
    path('api/verificar-estoques-nfe/', estoque_entrada_views.api_verificar_estoques_nfe, name='api_verificar_estoques_nfe'),
    path('dev/salvar-modulos/', dev.salvar_modulos_dev, name='salvar_modulos_dev'),
    path('gerenciapainel/configuracoes/loja/', configuracoes_views.configuracoes_loja, name='configuracoes_loja'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
    