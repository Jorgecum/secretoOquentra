from django.contrib import admin

from .models import PagoCredito, Usuario


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('nombre_completo', 'correo', 'rol', 'creditos_disponibles', 'activo', 'creado_en')
    list_filter = ('rol', 'activo')
    search_fields = ('nombre_completo', 'correo')


@admin.register(PagoCredito)
class PagoCreditoAdmin(admin.ModelAdmin):
    list_display = ('organizador', 'monto', 'creditos_agregados', 'metodo_pago', 'estado', 'creado_en')
    list_filter = ('estado',)
    search_fields = ('organizador__nombre_completo', 'organizador__correo', 'nota')
