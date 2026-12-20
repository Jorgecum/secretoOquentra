from django.conf import settings
from django.db import models


class AuditoriaLog(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logs_auditoria',
    )
    actor_nombre = models.CharField(max_length=150)
    accion = models.CharField(max_length=80, db_index=True)
    entidad_tipo = models.CharField(max_length=60)
    entidad_id = models.PositiveIntegerField(null=True, blank=True)
    detalle = models.CharField(max_length=500, blank=True)
    ip_origen = models.GenericIPAddressField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'auditoria_logs'
        ordering = ['-creado_en']
        verbose_name = 'Registro de auditoría'
        verbose_name_plural = 'Registros de auditoría'

    def __str__(self) -> str:
        return f'{self.accion} · {self.entidad_tipo} ({self.actor_nombre})'


def registrar_auditoria(
    *,
    accion: str,
    entidad_tipo: str,
    entidad_id: int | None = None,
    detalle: str = '',
    usuario=None,
    actor_nombre: str | None = None,
    request=None,
) -> AuditoriaLog:
    if usuario is None and request is not None and getattr(request, 'user', None) and request.user.is_authenticated:
        usuario = request.user
    if not actor_nombre:
        actor_nombre = getattr(usuario, 'nombre_completo', None) or getattr(usuario, 'correo', None) or 'Sistema'
    ip = None
    if request is not None:
        fwd = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = fwd.split(',')[0].strip() if fwd else request.META.get('REMOTE_ADDR')
    return AuditoriaLog.objects.create(
        usuario=usuario,
        actor_nombre=actor_nombre,
        accion=accion,
        entidad_tipo=entidad_tipo,
        entidad_id=entidad_id,
        detalle=detalle[:500],
        ip_origen=ip,
    )
