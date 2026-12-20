import io
import random
import secrets
import string
import unicodedata
from datetime import timedelta
from email.mime.image import MIMEImage

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from PIL import Image, ImageDraw

from .models import Asignacion, Evento, Participante


def normalizar_nombre(valor: str) -> str:
    limpio = unicodedata.normalize('NFD', str(valor or ''))
    sin_tildes = ''.join(ch for ch in limpio if unicodedata.category(ch) != 'Mn')
    return ' '.join(sin_tildes.lower().strip().split())


def generar_pin(longitud: int = 6) -> str:
    return ''.join(str(secrets.randbelow(10)) for _ in range(longitud))


def generar_clave_temporal(longitud: int = 10) -> str:
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'
    return ''.join(secrets.choice(alphabet) for _ in range(longitud))


def _generar_icono_regalo_png(color_acento: str = '#C8A96A') -> bytes:
    # Supersampled transparent PNG so the gift icon renders sharply in Gmail (which strips inline SVGs).
    s = 256
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    fill_soft = (255, 255, 255, 42)
    fill_lid = (255, 255, 255, 62)

    # Box body & lid
    d.rounded_rectangle([40, 108, 216, 228], radius=22, fill=fill_soft, outline=white, width=10)
    d.rounded_rectangle([26, 74, 230, 114], radius=16, fill=fill_lid, outline=white, width=10)
    # Center ribbon
    d.rectangle([112, 74, 144, 228], fill=color_acento)
    # Bow loops
    d.ellipse([70, 26, 128, 76], outline=color_acento, width=12)
    d.ellipse([128, 26, 186, 76], outline=color_acento, width=12)

    img = img.resize((104, 104), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def _contexto_tema_email(evento: Evento) -> dict:
    tema = evento.tematica
    color_primario = tema.color_primario or '#047857'
    color_acento = tema.color_acento or '#D4AF37'
    es_oscura = bool(tema.es_oscura)
    return {
        'color_primario': color_primario,
        'color_acento': color_acento,
        'color_pin': color_acento if es_oscura else color_primario,
        'color_btn_bg': color_acento if es_oscura else color_primario,
        'color_btn_txt': '#18181B' if es_oscura else '#FFFFFF',
        'color_eyebrow': color_acento if es_oscura else '#FFFFFF',
        'icon_src': 'cid:gift_icon',
    }


def _adjuntar_icono_regalo(msg: EmailMultiAlternatives, png_bytes: bytes) -> None:
    regalo_img = MIMEImage(png_bytes, _subtype='png')
    regalo_img.add_header('Content-ID', '<gift_icon>')
    regalo_img.add_header('Content-Disposition', 'inline', filename='regalo.png')
    msg.attach(regalo_img)


def enviar_pin_participante(participante: Participante, *, respetar_cooldown: bool = False, url_acceso: str = '') -> bool:
    ahora = timezone.now()
    if respetar_cooldown and participante.pin_reenviado_en:
        if ahora - participante.pin_reenviado_en < timedelta(seconds=60):
            return False

    pin = generar_pin(6)
    participante.pin_hash = make_password(pin)
    participante.pin_enviado_en = ahora
    participante.pin_reenviado_en = ahora
    participante.pin_intentos_fallidos = 0
    participante.pin_bloqueado_hasta = None
    participante.save(update_fields=[
        'pin_hash', 'pin_enviado_en', 'pin_reenviado_en',
        'pin_intentos_fallidos', 'pin_bloqueado_hasta',
    ])

    evento = participante.evento
    url_final = url_acceso or f'http://127.0.0.1:8000/e/{evento.slug}/'
    asunto = f'Tu PIN privado · {evento.nombre}'
    texto_plano = (
        f'Hola {participante.nombre},\n\n'
        f'Este es tu PIN privado para ingresar al intercambio "{evento.nombre}" ({evento.grupo_institucion}):\n\n'
        f'    {pin}\n\n'
        f'Ingresa aquí: {url_final}\n'
        f'No compartas este código con nadie.\n\n'
        f'— Amigo Secreto · Oqentra Group'
    )
    ctx_tema = _contexto_tema_email(evento)
    html_cuerpo = render_to_string('emails/pin_participante.html', {
        'evento': evento,
        'participante': participante,
        'pin': pin,
        'url_acceso': url_final,
        **ctx_tema,
    })

    msg = EmailMultiAlternatives(
        subject=asunto,
        body=texto_plano,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[participante.correo],
    )
    msg.attach_alternative(html_cuerpo, 'text/html')
    _adjuntar_icono_regalo(msg, _generar_icono_regalo_png(ctx_tema['color_acento']))

    msg.send(fail_silently=True)
    return True


def enviar_aviso_sorteo(evento: Evento, url_acceso: str = '') -> int:
    url_final = url_acceso or f'http://127.0.0.1:8000/e/{evento.slug}/'
    ctx_tema = _contexto_tema_email(evento)
    png_bytes = _generar_icono_regalo_png(ctx_tema['color_acento'])
    asunto = f'¡Ya se realizó el sorteo! · {evento.nombre}'
    participantes = list(evento.participantes.all())
    if not participantes:
        return 0

    mensajes = []
    for p in participantes:
        texto_plano = (
            f'Hola {p.nombre},\n\n'
            f'¡Ya se realizó el sorteo de "{evento.nombre}" ({evento.grupo_institucion})!\n'
            f'Ingresa con tu nombre y tu mismo PIN privado para abrir tu regalo:\n\n'
            f'{url_final}\n\n'
            f'¿Perdiste tu PIN? Puedes pedir uno nuevo desde la pantalla de ingreso.\n\n'
            f'— Amigo Secreto · Oqentra Group'
        )
        html_cuerpo = render_to_string('emails/sorteo_realizado.html', {
            'evento': evento,
            'participante': p,
            'url_acceso': url_final,
            **ctx_tema,
        })
        msg = EmailMultiAlternatives(
            subject=asunto,
            body=texto_plano,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[p.correo],
        )
        msg.attach_alternative(html_cuerpo, 'text/html')
        _adjuntar_icono_regalo(msg, png_bytes)
        mensajes.append(msg)

    with get_connection(fail_silently=True) as conn:
        enviados = conn.send_messages(mensajes) or 0
    return enviados


def ejecutar_sorteo(evento: Evento) -> int:
    """Ejecuta un sorteo aleatorio válido respetando exclusiones y unicidad."""
    with transaction.atomic():
        evento = Evento.objects.select_for_update().get(pk=evento.pk)
        if evento.esta_sorteado:
            raise ValueError('Este evento ya fue sorteado.')

        participantes = list(evento.participantes.all())
        if len(participantes) < 3:
            raise ValueError('Se necesitan al menos 3 participantes para ejecutar el sorteo.')

        ids = [p.id for p in participantes]
        excluidos = set(
            evento.exclusiones.values_list('participante_a_id', 'participante_b_id')
        )

        solucion = _buscar_asignacion(ids, excluidos)
        if solucion is None:
            raise ValueError('No existe un sorteo posible con las reglas de exclusión actuales. Revisa las restricciones.')

        Asignacion.objects.filter(evento=evento).delete()
        Asignacion.objects.bulk_create([
            Asignacion(evento=evento, dador_id=dador_id, receptor_id=receptor_id)
            for dador_id, receptor_id in solucion.items()
        ])

        evento.estado = Evento.Estado.SORTEADO
        evento.sorteado_en = timezone.now()
        evento.save(update_fields=['estado', 'sorteado_en'])
        return len(solucion)


def _buscar_asignacion(ids: list[int], excluidos: set[tuple[int, int]]) -> dict[int, int] | None:
    # Backtracking con heurística (más restringido primero) y orden aleatorio.
    rng = random.SystemRandom()
    opciones = {
        d: [r for r in ids if r != d and (d, r) not in excluidos]
        for d in ids
    }
    if any(not v for v in opciones.values()):
        return None

    orden = sorted(ids, key=lambda d: len(opciones[d]))
    usados: set[int] = set()
    resultado: dict[int, int] = {}

    def backtrack(idx: int) -> bool:
        if idx == len(orden):
            return True
        dador = orden[idx]
        candidatos = [r for r in opciones[dador] if r not in usados]
        rng.shuffle(candidatos)
        for receptor in candidatos:
            resultado[dador] = receptor
            usados.add(receptor)
            if backtrack(idx + 1):
                return True
            usados.remove(receptor)
            del resultado[dador]
        return False

    return resultado if backtrack(0) else None
