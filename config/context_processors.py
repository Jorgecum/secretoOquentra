from django.conf import settings


def plataforma(request):
    return {
        'WHATSAPP_SOPORTE': getattr(settings, 'WHATSAPP_SOPORTE', '51999999999'),
    }
