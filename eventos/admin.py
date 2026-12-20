from django.contrib import admin

from .models import Asignacion, Deseo, Evento, Exclusion, Participante, Tematica


@admin.register(Tematica)
class TematicaAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'color_primario', 'color_acento', 'es_oscura')


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'organizador', 'tematica', 'estado', 'fecha_hora')
    list_filter = ('estado', 'tematica')
    search_fields = ('nombre', 'grupo_institucion', 'slug')


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'correo', 'telefono_whatsapp', 'evento', 'ha_ingresado', 'ha_revelado')
    list_filter = ('ha_ingresado', 'ha_revelado')
    search_fields = ('nombre', 'correo')


@admin.register(Exclusion)
class ExclusionAdmin(admin.ModelAdmin):
    list_display = ('evento', 'participante_a', 'participante_b')


@admin.register(Asignacion)
class AsignacionAdmin(admin.ModelAdmin):
    list_display = ('evento', 'creado_en')
    exclude = ('dador', 'receptor')


@admin.register(Deseo)
class DeseoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'participante', 'orden', 'creado_en')
