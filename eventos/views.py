from datetime import timedelta
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.cache import never_cache

from auditoria.models import registrar_auditoria
from usuarios.models import Usuario

from .models import Asignacion, Deseo, Evento, Exclusion, Participante, Tematica, validar_imagen
from .services import ejecutar_sorteo, enviar_aviso_sorteo, enviar_pin_participante, normalizar_nombre


def _org_obligatorio(view_func):
    @never_cache
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.activo:
            logout(request)
            return redirect('login')
        if request.user.debe_cambiar_clave and not request.user.es_admin:
            return redirect('cambiar_password')
        return view_func(request, *args, **kwargs)
    return wrapper


def _session_key(slug: str) -> str:
    return f'participante_id_{slug}'


@_org_obligatorio
def organizador_dashboard(request):
    eventos = (
        Evento.objects.filter(organizador=request.user)
        .select_related('tematica')
        .annotate(
            total_participantes=Count('participantes', distinct=True),
            regalos_abiertos=Count('participantes', filter=Q(participantes__ha_revelado=True), distinct=True),
        )
    )
    for ev in eventos:
        ev.porcentaje_abiertos = round((ev.regalos_abiertos / ev.total_participantes) * 100) if ev.total_participantes else 0

    return render(request, 'organizador/dashboard.html', {
        'eventos': eventos,
        'creditos_disponibles': request.user.creditos_disponibles,
    })


@_org_obligatorio
def evento_crear(request):
    tematicas = list(Tematica.objects.all())
    if request.user.creditos_disponibles < 1 and not request.user.es_admin:
        messages.warning(request, 'Necesitas 1 crédito de evento (S/ 10) para crear un nuevo intercambio.')
        return redirect('organizador_dashboard')

    if request.method == 'POST':
        nombre = (request.POST.get('nombre') or '').strip()
        grupo = (request.POST.get('grupo') or '').strip()
        fecha_raw = request.POST.get('fecha_hora') or ''
        fecha_dt = parse_datetime(fecha_raw) or (timezone.now() + timedelta(days=7))
        if timezone.is_naive(fecha_dt):
            fecha_dt = timezone.make_aware(fecha_dt)
        tema_codigo = request.POST.get('tema') or 'divertida'
        tematica = Tematica.objects.filter(codigo=tema_codigo).first() or Tematica.objects.first()
        participa = request.POST.get('organizador_participa') == 'on'

        logo = request.FILES.get('logo')
        if logo:
            try:
                validar_imagen(logo)
            except ValidationError as err:
                messages.error(request, err.messages[0])
                return render(request, 'organizador/evento_form.html', {'evento': None, 'tematicas': tematicas})

        if not nombre or not grupo:
            messages.error(request, 'Nombre y grupo/institución son obligatorios.')
        elif not tematica:
            messages.error(request, 'No hay temáticas cargadas en la base de datos.')
        else:
            with transaction.atomic():
                if not request.user.es_admin:
                    updated = Usuario.objects.filter(pk=request.user.pk, creditos_disponibles__gte=1).update(
                        creditos_disponibles=F('creditos_disponibles') - 1
                    )
                    if not updated:
                        messages.error(request, 'No tienes créditos disponibles.')
                        return redirect('organizador_dashboard')

                evento = Evento.objects.create(
                    organizador=request.user,
                    tematica=tematica,
                    nombre=nombre,
                    grupo_institucion=grupo,
                    fecha_hora=fecha_dt,
                    lugar=(request.POST.get('lugar') or '').strip(),
                    enlace_mapa=(request.POST.get('link_mapa') or '').strip(),
                    presupuesto_sugerido=(request.POST.get('presupuesto') or '').strip(),
                    mensaje_personalizado=(request.POST.get('mensaje') or '').strip(),
                    fecha_limite_deseos=parse_date(request.POST.get('fecha_limite_deseos') or ''),
                    logo=logo,
                    organizador_participa=participa,
                )
                if participa:
                    p = Participante.objects.create(
                        evento=evento,
                        nombre=request.user.nombre_completo,
                        nombre_normalizado=normalizar_nombre(request.user.nombre_completo),
                        correo=request.user.correo.lower(),
                        telefono_whatsapp=request.user.telefono_whatsapp,
                        es_organizador=True,
                    )
                    enviar_pin_participante(p, url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/'))

                registrar_auditoria(
                    accion='Evento creado',
                    entidad_tipo='evento',
                    entidad_id=evento.id,
                    detalle=f'{evento.nombre} · temática {tematica.codigo}',
                    request=request,
                )
            messages.success(request, f'Evento "{evento.nombre}" creado correctamente.')
            return redirect('evento_panel', slug=evento.slug)

    return render(request, 'organizador/evento_form.html', {'evento': None, 'tematicas': tematicas})


@_org_obligatorio
def evento_editar(request, slug: str):
    evento = get_object_or_404(Evento, slug=slug, organizador=request.user)
    tematicas = list(Tematica.objects.all())

    if request.method == 'POST':
        evento.nombre = (request.POST.get('nombre') or evento.nombre).strip()
        evento.grupo_institucion = (request.POST.get('grupo') or evento.grupo_institucion).strip()
        fecha_dt = parse_datetime(request.POST.get('fecha_hora') or '')
        if fecha_dt:
            evento.fecha_hora = timezone.make_aware(fecha_dt) if timezone.is_naive(fecha_dt) else fecha_dt
        evento.lugar = (request.POST.get('lugar') or '').strip()
        evento.enlace_mapa = (request.POST.get('link_mapa') or '').strip()
        evento.presupuesto_sugerido = (request.POST.get('presupuesto') or '').strip()
        evento.mensaje_personalizado = (request.POST.get('mensaje') or '').strip()
        evento.fecha_limite_deseos = parse_date(request.POST.get('fecha_limite_deseos') or '')
        tema = Tematica.objects.filter(codigo=request.POST.get('tema')).first()
        if tema:
            evento.tematica = tema
        if request.FILES.get('logo'):
            try:
                validar_imagen(request.FILES['logo'])
                evento.logo = request.FILES['logo']
            except ValidationError as err:
                messages.error(request, err.messages[0])
                return render(request, 'organizador/evento_form.html', {'evento': evento, 'tematicas': tematicas})
        evento.save()
        messages.success(request, 'Datos del evento actualizados.')
        return redirect('evento_panel', slug=evento.slug)

    return render(request, 'organizador/evento_form.html', {'evento': evento, 'tematicas': tematicas})


@_org_obligatorio
def evento_panel(request, slug: str):
    evento = get_object_or_404(Evento.objects.select_related('tematica'), slug=slug, organizador=request.user)
    tab = request.GET.get('tab', 'participantes')

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'agregar_participante' and not evento.esta_sorteado:
            nombre = (request.POST.get('nombre') or '').strip()
            correo = (request.POST.get('correo') or '').strip().lower()
            telefono = (request.POST.get('telefono') or '').strip()
            norm = normalizar_nombre(nombre)
            if not nombre or not correo:
                messages.error(request, 'Nombre y correo son obligatorios.')
            elif Participante.objects.filter(evento=evento).filter(Q(correo=correo) | Q(nombre_normalizado=norm)).exists():
                messages.error(request, 'Ya existe un participante con ese nombre o correo en este evento.')
            else:
                p = Participante.objects.create(
                    evento=evento,
                    nombre=nombre,
                    nombre_normalizado=norm,
                    correo=correo,
                    telefono_whatsapp=telefono,
                )
                enviar_pin_participante(p, url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/'))
                messages.success(request, f'{nombre} agregado y PIN enviado a su correo.')
            return redirect(f'{request.path}?tab=participantes')

        elif accion == 'editar_participante' and not evento.esta_sorteado:
            p = get_object_or_404(Participante, pk=request.POST.get('participante_id'), evento=evento)
            if p.es_organizador:
                messages.error(request, 'No puedes editar tus propios datos de organizador desde aquí.')
            else:
                nombre = (request.POST.get('nombre') or '').strip()
                correo = (request.POST.get('correo') or '').strip().lower()
                telefono = (request.POST.get('telefono') or '').strip()
                norm = normalizar_nombre(nombre)
                if not nombre or not correo:
                    messages.error(request, 'Nombre y correo son obligatorios.')
                elif Participante.objects.filter(evento=evento).exclude(pk=p.pk).filter(Q(correo=correo) | Q(nombre_normalizado=norm)).exists():
                    messages.error(request, 'Ya existe otro participante con ese nombre o correo.')
                else:
                    p.nombre = nombre
                    p.nombre_normalizado = norm
                    p.correo = correo
                    p.telefono_whatsapp = telefono
                    p.save(update_fields=['nombre', 'nombre_normalizado', 'correo', 'telefono_whatsapp'])
                    messages.success(request, f'Participante {nombre} actualizado.')
            return redirect(f'{request.path}?tab=participantes')

        elif accion == 'eliminar_participante' and not evento.esta_sorteado:
            p = get_object_or_404(Participante, pk=request.POST.get('participante_id'), evento=evento)
            p.delete()
            messages.success(request, f'{p.nombre} eliminado del evento.')
            return redirect(f'{request.path}?tab=participantes')

        elif accion == 'carga_masiva' and not evento.esta_sorteado:
            raw = request.POST.get('lista') or ''
            creados = 0
            for linea in raw.splitlines():
                partes = [x.strip() for x in linea.split(',') if x.strip()]
                if len(partes) < 2:
                    continue
                nombre, correo = partes[0], partes[1].lower()
                telefono = partes[2] if len(partes) >= 3 else ''
                norm = normalizar_nombre(nombre)
                if Participante.objects.filter(evento=evento).filter(Q(correo=correo) | Q(nombre_normalizado=norm)).exists():
                    continue
                p = Participante.objects.create(
                    evento=evento, nombre=nombre, nombre_normalizado=norm, correo=correo, telefono_whatsapp=telefono
                )
                enviar_pin_participante(p, url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/'))
                creados += 1
            messages.success(request, f'{creados} participantes importados.')
            return redirect(f'{request.path}?tab=participantes')

        elif accion == 'reenviar_pin':
            p = get_object_or_404(Participante, pk=request.POST.get('participante_id'), evento=evento)
            if enviar_pin_participante(p, respetar_cooldown=False, url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/')):
                messages.success(request, f'Nuevo PIN enviado al correo de {p.nombre}.')
            return redirect(f'{request.path}?tab=participantes')

        elif accion == 'agregar_exclusion' and not evento.esta_sorteado:
            pa = get_object_or_404(Participante, pk=request.POST.get('participante_a'), evento=evento)
            pb = get_object_or_404(Participante, pk=request.POST.get('participante_b'), evento=evento)
            if pa.id == pb.id:
                messages.error(request, 'Una persona no puede excluirse a sí misma.')
            else:
                Exclusion.objects.get_or_create(evento=evento, participante_a=pa, participante_b=pb)
                messages.success(request, 'Regla de exclusión guardada.')
            return redirect(f'{request.path}?tab=sorteo')

        elif accion == 'eliminar_exclusion' and not evento.esta_sorteado:
            exc = get_object_or_404(Exclusion, pk=request.POST.get('exclusion_id'), evento=evento)
            exc.delete()
            messages.success(request, 'Regla eliminada.')
            return redirect(f'{request.path}?tab=sorteo')

        elif accion == 'ejecutar_sorteo':
            try:
                total = ejecutar_sorteo(evento)
                enviados = enviar_aviso_sorteo(
                    evento,
                    url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/'),
                )
                registrar_auditoria(
                    accion='Sorteo ejecutado',
                    entidad_tipo='evento',
                    entidad_id=evento.id,
                    detalle=f'{total} participantes emparejados en "{evento.nombre}" · {enviados}/{total} correos enviados',
                    request=request,
                )
                messages.success(request, f'Sorteo ejecutado con éxito ({total} participantes). {enviados} correos de aviso enviados.')
            except ValueError as err:
                messages.error(request, str(err))
            return redirect(f'{request.path}?tab=sorteo')

        elif accion == 'personalizacion':
            evento.grupo_institucion = (request.POST.get('grupo') or evento.grupo_institucion).strip()
            tema = Tematica.objects.filter(codigo=request.POST.get('tema')).first()
            if tema:
                evento.tematica = tema
            evento.nieve_sutil = request.POST.get('nieve_sutil') == 'on'
            if request.POST.get('quitar_logo') == '1':
                evento.logo = None
            elif request.FILES.get('logo'):
                try:
                    validar_imagen(request.FILES['logo'])
                    evento.logo = request.FILES['logo']
                except ValidationError as err:
                    messages.error(request, err.messages[0])
                    return redirect(f'{request.path}?tab=personalizacion')
            evento.save()
            messages.success(request, 'Personalización guardada.')
            return redirect(f'{request.path}?tab=personalizacion')

        elif accion == 'finalizar_evento':
            evento.estado = Evento.Estado.FINALIZADO
            evento.finalizado_en = timezone.now()
            evento.save(update_fields=['estado', 'finalizado_en'])
            registrar_auditoria(
                accion='Evento finalizado',
                entidad_tipo='evento',
                entidad_id=evento.id,
                detalle=f'Evento "{evento.nombre}" marcado como finalizado',
                request=request,
            )
            messages.success(request, 'Evento finalizado.')
            return redirect(f'{request.path}?tab=config')

    q = (request.GET.get('q') or '').strip()
    participantes = evento.participantes.annotate(num_deseos=Count('deseos'))
    if q:
        participantes = participantes.filter(Q(nombre__icontains=q) | Q(correo__icontains=q))
    total_part = evento.participantes.count()
    abiertos = evento.participantes.filter(ha_revelado=True).count()
    total_deseos = Deseo.objects.filter(participante__evento=evento).count()
    porcentaje = round((abiertos / total_part) * 100) if total_part else 0
    url_acceso = request.build_absolute_uri(f'/e/{evento.slug}/')
    mensaje_invitacion = (
        f'Hola equipo, ya está listo nuestro Amigo Secreto Navideño ({evento.nombre}).\n\n'
        f'Ingresa con tu nombre y tu PIN privado aquí:\n{url_acceso}'
    )

    return render(request, 'organizador/evento_panel.html', {
        'evento': evento,
        'tab_activa': tab,
        'participantes': participantes,
        'todos_participantes': evento.participantes.all(),
        'exclusiones': evento.exclusiones.select_related('participante_a', 'participante_b'),
        'tematicas': Tematica.objects.all(),
        'total_part': total_part,
        'abiertos': abiertos,
        'total_deseos': total_deseos,
        'porcentaje': porcentaje,
        'url_acceso': url_acceso,
        'mensaje_invitacion': mensaje_invitacion,
        'wa_invitacion': f'https://wa.me/?text={quote(mensaje_invitacion)}',
        'q': q,
    })


def participante_acceso(request, slug: str):
    evento = get_object_or_404(Evento.objects.select_related('tematica'), slug=slug)
    error = None
    if evento.estado == Evento.Estado.SUSPENDIDO:
        return render(request, 'participante/acceso.html', {
            'evento': evento,
            'tema': evento.tematica.codigo,
            'efectos_activos': False,
            'error': 'Este evento se encuentra temporalmente suspendido.',
        })

    if request.method == 'POST':
        if request.POST.get('accion') == 'reenviar_pin':
            norm = normalizar_nombre(request.POST.get('nombre') or '')
            p = Participante.objects.filter(evento=evento, nombre_normalizado=norm).first()
            if p:
                enviar_pin_participante(p, respetar_cooldown=True, url_acceso=request.build_absolute_uri(f'/e/{evento.slug}/'))
            messages.success(request, 'Si tu nombre coincide con el evento, enviamos un nuevo PIN a tu correo.')
            return redirect('participante_acceso', slug=slug)

        norm = normalizar_nombre(request.POST.get('nombre') or '')
        pin = (request.POST.get('pin') or '').strip()
        p = Participante.objects.filter(evento=evento, nombre_normalizado=norm).first()

        if not p:
            error = 'Nombre o PIN incorrectos.'
        elif p.pin_bloqueado_hasta and p.pin_bloqueado_hasta > timezone.now():
            error = 'Demasiados intentos fallidos. Espera unos minutos o solicita un nuevo PIN.'
        elif not p.pin_hash or not check_password(pin, p.pin_hash):
            p.pin_intentos_fallidos += 1
            if p.pin_intentos_fallidos >= 5:
                p.pin_bloqueado_hasta = timezone.now() + timedelta(minutes=10)
            p.save(update_fields=['pin_intentos_fallidos', 'pin_bloqueado_hasta'])
            error = 'Nombre o PIN incorrectos.'
        else:
            p.ha_ingresado = True
            p.pin_intentos_fallidos = 0
            p.pin_bloqueado_hasta = None
            p.save(update_fields=['ha_ingresado', 'pin_intentos_fallidos', 'pin_bloqueado_hasta'])
            request.session[_session_key(slug)] = p.id
            return redirect('participante_panel', slug=slug)

    return render(request, 'participante/acceso.html', {
        'evento': evento,
        'tema': evento.tematica.codigo,
        'efectos_activos': evento.nieve_sutil,
        'error': error,
    })


@never_cache
def participante_panel(request, slug: str):
    evento = get_object_or_404(Evento.objects.select_related('tematica'), slug=slug)
    if evento.estado == Evento.Estado.SUSPENDIDO:
        request.session.pop(_session_key(slug), None)
        return redirect('participante_acceso', slug=slug)
    pid = request.session.get(_session_key(slug))
    participante = Participante.objects.filter(pk=pid, evento=evento).first()
    if not participante:
        return redirect('participante_acceso', slug=slug)

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'salir':
            request.session.pop(_session_key(slug), None)
            return redirect('participante_acceso', slug=slug)

        elif accion == 'revelar':
            if evento.esta_sorteado and not participante.ha_revelado:
                participante.ha_revelado = True
                participante.revelado_en = timezone.now()
                participante.save(update_fields=['ha_revelado', 'revelado_en'])
            return redirect('participante_panel', slug=slug)

        elif accion == 'guardar_deseo':
            deseo_id = request.POST.get('deseo_id')
            titulo = (request.POST.get('descripcion') or '').strip()
            detalle = (request.POST.get('detalle') or '').strip()
            enlace = (request.POST.get('enlace') or '').strip()
            foto = request.FILES.get('foto')
            if foto:
                try:
                    validar_imagen(foto)
                except ValidationError as err:
                    messages.error(request, err.messages[0])
                    return redirect(f'{request.path}?tab=deseos')
            if titulo:
                with transaction.atomic():
                    Participante.objects.select_for_update().get(pk=participante.pk)
                    if deseo_id:
                        deseo = get_object_or_404(Deseo, pk=deseo_id, participante=participante)
                        deseo.titulo = titulo
                        deseo.detalle_talla_color = detalle
                        deseo.enlace_compra = enlace
                        if foto:
                            deseo.foto = foto
                        deseo.save()
                        messages.success(request, 'Deseo actualizado.')
                    else:
                        actuales = participante.deseos.count()
                        if actuales >= 3:
                            messages.error(request, 'Puedes registrar hasta 3 deseos como máximo.')
                        else:
                            Deseo.objects.create(
                                participante=participante,
                                titulo=titulo,
                                detalle_talla_color=detalle,
                                enlace_compra=enlace,
                                foto=foto,
                                orden=actuales + 1,
                            )
                            messages.success(request, 'Deseo guardado en tu lista.')
            return redirect(f'{request.path}?tab=deseos')

        elif accion == 'eliminar_deseo':
            deseo = get_object_or_404(Deseo, pk=request.POST.get('deseo_id'), participante=participante)
            deseo.delete()
            messages.success(request, 'Deseo eliminado.')
            return redirect(f'{request.path}?tab=deseos')

    asignacion = (
        Asignacion.objects.filter(evento=evento, dador=participante)
        .select_related('receptor')
        .first()
    )
    amigo_asignado = asignacion.receptor if (asignacion and participante.ha_revelado) else None
    deseos_amigo = amigo_asignado.deseos.all() if amigo_asignado else []
    mis_deseos = participante.deseos.all()
    tab_activa = request.GET.get('tab', 'regalo')

    return render(request, 'participante/mi_panel.html', {
        'evento': evento,
        'participante': participante,
        'tema': evento.tematica.codigo,
        'efectos_activos': evento.nieve_sutil,
        'ya_revelo': participante.ha_revelado,
        'amigo_asignado': amigo_asignado,
        'deseos_amigo': deseos_amigo,
        'mis_deseos': mis_deseos,
        'deseos_pct': round((len(mis_deseos) / 3) * 100),
        'tab_activa': tab_activa,
    })
