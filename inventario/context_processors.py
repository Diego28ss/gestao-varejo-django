from inventario.models.configuracoes import ConfiguracaoSistema


def configuracoes_globais(request):
    try:
        config = ConfiguracaoSistema.objects.first()
        status_tinto = getattr(config, 'status_modulo_tintometrico', None) or (
            'ATIVO' if (config and config.modulo_tintometrico_ativo) else 'DESLIGADO'
        )
        status_fiscal = getattr(config, 'status_modulo_fiscal', None) or 'ATIVO'
    except Exception:
        status_tinto = 'DESLIGADO'
        status_fiscal = 'ATIVO'

    return {
        'status_modulo_tintometrico': status_tinto,
        'status_modulo_fiscal': status_fiscal,
        'modulo_tintometrico_ativo': status_tinto == 'ATIVO',
    }
