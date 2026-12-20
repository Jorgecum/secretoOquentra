from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models


class UsuarioManager(BaseUserManager):
    def create_user(self, correo: str, nombre_completo: str, password: str | None = None, **extra):
        if not correo:
            raise ValueError('El correo electrónico es obligatorio.')
        correo = self.normalize_email(correo).lower()
        user = self.model(correo=correo, nombre_completo=nombre_completo.strip(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, correo: str, nombre_completo: str = 'Admin Oqentra', password: str | None = None, **extra):
        extra.setdefault('rol', Usuario.Rol.ADMIN)
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('debe_cambiar_clave', False)
        return self.create_user(correo, nombre_completo, password, **extra)


class Usuario(AbstractBaseUser, PermissionsMixin):
    class Rol(models.TextChoices):
        ADMIN = 'admin', 'Administrador'
        ORGANIZADOR = 'organizador', 'Organizador'

    nombre_completo = models.CharField(max_length=150)
    correo = models.EmailField(max_length=150, unique=True, db_index=True)
    telefono_whatsapp = models.CharField(max_length=20, blank=True)
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.ORGANIZADOR, db_index=True)
    creditos_disponibles = models.PositiveIntegerField(default=0)
    debe_cambiar_clave = models.BooleanField(default=True)
    activo = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'correo'
    REQUIRED_FIELDS = ['nombre_completo']

    objects = UsuarioManager()

    class Meta:
        db_table = 'usuarios'
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def __str__(self) -> str:
        return f'{self.nombre_completo} ({self.correo})'

    @property
    def is_active(self) -> bool:
        return self.activo

    @property
    def es_admin(self) -> bool:
        return self.rol == self.Rol.ADMIN or self.is_superuser


class PagoCredito(models.Model):
    class Estado(models.TextChoices):
        APROBADO = 'aprobado', 'Aprobado'
        ANULADO = 'anulado', 'Anulado'

    organizador = models.ForeignKey(
        Usuario,
        on_delete=models.PROTECT,
        related_name='pagos_creditos',
    )
    admin = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='creditos_otorgados',
    )
    creditos_agregados = models.PositiveIntegerField(default=1)
    monto = models.DecimalField(max_digits=10, decimal_places=2, default=10.00)
    metodo_pago = models.CharField(max_length=50, default='Yape / WhatsApp')
    nota = models.CharField(max_length=255, blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.APROBADO)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'pagos_creditos'
        ordering = ['-creado_en']
        verbose_name = 'Pago / crédito'
        verbose_name_plural = 'Pagos y créditos'

    def __str__(self) -> str:
        return f'{self.organizador.nombre_completo} · S/ {self.monto}'
