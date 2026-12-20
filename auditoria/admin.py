from django.contrib import admin

from .models import AuditoriaLog


@admin.register(AuditoriaLog)
class AuditoriaLogAdmin(admin.ModelAdmin):
    list_display = ('creado_en', 'actor_nombre', 'accion', 'entidad_tipo', 'entidad_id', 'detalle')
    list_filter = ('accion', 'entidad_tipo')
    search_fields = ('actor_nombre', 'detalle')
    readonly_fields = ('usuario', 'actor_nombre', 'accion', 'entidad_tipo', 'entidad_id', 'detalle', 'ip_origen', 'creado_en')
