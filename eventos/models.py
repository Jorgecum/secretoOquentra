from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils.text import slugify

MAX_IMAGE_SIZE_MB = 2
MAX_IMAGE_SIZE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp']


def validar_imagen(archivo) -> None:
    if not archivo:
        return
    if archivo.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError(f'La imagen supera el límite permitido de {MAX_IMAGE_SIZE_MB} MB.')
    ext = archivo.name.rsplit('.', 1)[-1].lower() if '.' in archivo.name else ''
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError('Formato no permitido. Usa JPG, PNG o WEBP.')


class Tematica(models.Model):
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=60)
    color_primario = models.CharField(max_length=7)
    color_secundario = models.CharField(max_length=7)
    color_acento = models.CharField(max_length=7)
    color_fondo = models.CharField(max_length=7)
    es_oscura = models.BooleanField(default=False)

    class Meta:
        db_table = 'tematicas'
        verbose_name = 'Temática'
        verbose_name_plural = 'Temáticas'

    def __str__(self) -> str:
        return self.nombre


class Evento(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        SORTEADO = 'sorteado', 'Sorteado'
        FINALIZADO = 'finalizado', 'Finalizado'
        SUSPENDIDO = 'suspendido', 'Suspendido'

    organizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='eventos',
    )
    tematica = models.ForeignKey(
        Tematica,
        on_delete=models.PROTECT,
        related_name='eventos',
    )
    slug = models.SlugField(max_length=120, unique=True)
    nombre = models.CharField(max_length=150)
    grupo_institucion = models.CharField(max_length=150)
    fecha_hora = models.DateTimeField()
    lugar = models.CharField(max_length=200, blank=True)
    enlace_mapa = models.URLField(max_length=255, blank=True)
    presupuesto_sugerido = models.CharField(max_length=60, blank=True)
    mensaje_personalizado = models.TextField(blank=True)
    fecha_limite_deseos = models.DateField(null=True, blank=True)
    logo = models.ImageField(
        upload_to='logos/',
        blank=True,
        null=True,
        validators=[validar_imagen, FileExtensionValidator(ALLOWED_IMAGE_EXTENSIONS)],
    )
    nieve_sutil = models.BooleanField(default=True)
    organizador_participa = models.BooleanField(default=False)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    sorteado_en = models.DateTimeField(null=True, blank=True)
    suspendido_en = models.DateTimeField(null=True, blank=True)
    motivo_suspension = models.CharField(max_length=255, blank=True)
    finalizado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'eventos'
        ordering = ['-creado_en']
        verbose_name = 'Evento'
        verbose_name_plural = 'Eventos'

    def __str__(self) -> str:
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.nombre)[:100] or 'evento'
            slug = base
            i = 2
            while Evento.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f'{base}-{i}'
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def esta_sorteado(self) -> bool:
        return self.estado in (self.Estado.SORTEADO, self.Estado.FINALIZADO) or self.sorteado_en is not None


class Participante(models.Model):
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name='participantes')
    nombre = models.CharField(max_length=150)
    nombre_normalizado = models.CharField(max_length=150)
    correo = models.EmailField(max_length=150)
    telefono_whatsapp = models.CharField(max_length=20, blank=True)
    pin_hash = models.CharField(max_length=255, blank=True)
    es_organizador = models.BooleanField(default=False)
    ha_ingresado = models.BooleanField(default=False)
    ha_revelado = models.BooleanField(default=False)
    revelado_en = models.DateTimeField(null=True, blank=True)
    pin_enviado_en = models.DateTimeField(null=True, blank=True)
    pin_intentos_fallidos = models.PositiveSmallIntegerField(default=0)
    pin_bloqueado_hasta = models.DateTimeField(null=True, blank=True)
    pin_reenviado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'participantes'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['evento', 'correo'], name='uq_participante_evento_correo'),
            models.UniqueConstraint(fields=['evento', 'nombre_normalizado'], name='uq_participante_evento_nombre'),
        ]
        verbose_name = 'Participante'
        verbose_name_plural = 'Participantes'

    def __str__(self) -> str:
        return f'{self.nombre} ({self.evento.nombre})'


class Exclusion(models.Model):
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name='exclusiones')
    participante_a = models.ForeignKey(Participante, on_delete=models.CASCADE, related_name='exclusiones_salida')
    participante_b = models.ForeignKey(Participante, on_delete=models.CASCADE, related_name='exclusiones_entrada')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'exclusiones'
        constraints = [
            models.UniqueConstraint(
                fields=['evento', 'participante_a', 'participante_b'],
                name='uq_exclusion',
            ),
        ]
        verbose_name = 'Exclusión'
        verbose_name_plural = 'Exclusiones'

    def __str__(self) -> str:
        return f'{self.participante_a.nombre} no regala a {self.participante_b.nombre}'


class Asignacion(models.Model):
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name='asignaciones')
    dador = models.ForeignKey(Participante, on_delete=models.CASCADE, related_name='asignacion_dador')
    receptor = models.ForeignKey(Participante, on_delete=models.CASCADE, related_name='asignacion_receptor')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'asignaciones'
        constraints = [
            models.UniqueConstraint(fields=['evento', 'dador'], name='uq_asignacion_dador'),
            models.UniqueConstraint(fields=['evento', 'receptor'], name='uq_asignacion_receptor'),
        ]
        verbose_name = 'Asignación'
        verbose_name_plural = 'Asignaciones'


class Deseo(models.Model):
    participante = models.ForeignKey(Participante, on_delete=models.CASCADE, related_name='deseos')
    titulo = models.CharField(max_length=160)
    detalle_talla_color = models.CharField(max_length=150, blank=True)
    enlace_compra = models.URLField(max_length=500, blank=True)
    foto = models.ImageField(
        upload_to='deseos/',
        blank=True,
        null=True,
        validators=[validar_imagen, FileExtensionValidator(ALLOWED_IMAGE_EXTENSIONS)],
    )
    orden = models.PositiveSmallIntegerField(default=1)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'deseos'
        ordering = ['orden', 'creado_en']
        verbose_name = 'Deseo'
        verbose_name_plural = 'Deseos'

    def __str__(self) -> str:
        return f'{self.titulo} ({self.participante.nombre})'
