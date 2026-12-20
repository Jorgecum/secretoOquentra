from datetime import datetime, time, timedelta
from decimal import Decimal
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import logout
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.cache import never_cache

from eventos.models import Evento, Participante
from eventos.services import generar_clave_temporal, normalizar_nombre
from usuarios.models import PagoCredito, Usuario

from .models import AuditoriaLog, registrar_auditoria


def _requiere_admin(view_func):
    @never_cache
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.es_admin:
            return redirect('admin_login')
        if not request.user.activo:
            logout(request)
            return redirect('admin_login')
        return view_func(request, *args, **kwargs)
    return wrapper


@_requiere_admin
def admin_dashboard(request):
    seccion = request.GET.get('tab', 'resumen')

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'crear_organizador':
            nombre = (request.POST.get('nombre') or '').strip()
            correo = (request.POST.get('correo') or '').strip().lower()
            telefono = (request.POST.get('telefono') or '').strip()
            clave_temp = (request.POST.get('clave_temporal') or '').strip() or generar_clave_temporal()

            if not nombre or not correo:
                messages.error(request, 'Nombre y correo son obligatorios.')
            elif Usuario.objects.filter(correo=correo).exists():
                messages.error(request, 'Ya existe un usuario con ese correo.')
            else:
                with transaction.atomic():
                    org = Usuario.objects.create_user(
                        correo=correo,
                        nombre_completo=nombre,
                        password=clave_temp,
                        telefono_whatsapp=telefono,
                        rol=Usuario.Rol.ORGANIZADOR,
                        creditos_disponibles=1,
                        debe_cambiar_clave=True,
                    )
                    PagoCredito.objects.create(
                        organizador=org,
                        admin=request.user,
                        creditos_agregados=1,
                        monto=Decimal('10.00'),
                        metodo_pago='Yape / WhatsApp',
                        nota='Alta de organizador',
                    )
                    registrar_auditoria(
                        accion='Organizador creado',
                        entidad_tipo='usuario',
                        entidad_id=org.id,
                        detalle=f'Cuenta activada para {correo} con +1 crédito (S/ 10)',
                        request=request,
                    )
                login_url = request.build_absolute_uri('/login/')
                mensaje_wa = (
                    f'Hola {nombre}, tu cuenta en Amigo Secreto Navideño (Oqentra Group) ya está activa con 1 crédito de evento (S/ 10).\n\n'
                    f'Ingreso: {login_url}\nCorreo: {correo}\nClave temporal: {clave_temp}\n\n'
                    f'Al iniciar sesión por primera vez el sistema te pedirá crear tu contraseña definitiva.'
                )
                request.session['ultimo_org_wa'] = {
                    'titulo': f'Organizador "{nombre}" creado',
                    'nombre': nombre,
                    'clave': clave_temp,
                    'mensaje': mensaje_wa,
                    'wa_url': f'https://wa.me/?text={quote(mensaje_wa)}',
                }
                messages.success(request, f'Organizador {nombre} creado con 1 crédito.')
                return redirect(f'{request.path}?tab=organizadores')

        elif accion == 'editar_organizador':
            org = get_object_or_404(Usuario, pk=request.POST.get('organizador_id'), rol=Usuario.Rol.ORGANIZADOR)
            nombre = (request.POST.get('nombre') or '').strip()
            correo = (request.POST.get('correo') or '').strip().lower()
            telefono = (request.POST.get('telefono') or '').strip()
            activo = request.POST.get('activo') == 'on'

            if not nombre or not correo:
                messages.error(request, 'Nombre y correo son obligatorios.')
            elif Usuario.objects.exclude(pk=org.pk).filter(correo=correo).exists():
                messages.error(request, 'Ya existe otro usuario con ese correo.')
            else:
                try:
                    with transaction.atomic():
                        correo_anterior = org.correo
                        org.nombre_completo = nombre
                        org.correo = correo
                        org.telefono_whatsapp = telefono
                        org.activo = activo
                        org.save(update_fields=['nombre_completo', 'correo', 'telefono_whatsapp', 'activo'])
                        # Sincroniza los datos del organizador en eventos donde también participa
                        Participante.objects.filter(
                            evento__organizador=org,
                            es_organizador=True,
                        ).update(
                            nombre=nombre,
                            nombre_normalizado=normalizar_nombre(nombre),
                            correo=correo,
                            telefono_whatsapp=telefono,
                        )
                        detalle = f'Datos actualizados ({correo_anterior} → {correo})' if correo_anterior != correo else f'Datos actualizados para {correo}'
                        registrar_auditoria(
                            accion='Organizador editado',
                            entidad_tipo='usuario',
                            entidad_id=org.id,
                            detalle=detalle,
                            request=request,
                        )
                    messages.success(request, f'Organizador {nombre} actualizado.')
                except IntegrityError:
                    messages.error(request, 'El nuevo nombre o correo ya está usado por otro participante en uno de sus eventos.')
            return redirect(f'{request.path}?tab=organizadores')

        elif accion == 'sumar_credito':
            org = get_object_or_404(Usuario, pk=request.POST.get('organizador_id'), rol=Usuario.Rol.ORGANIZADOR)
            with transaction.atomic():
                Usuario.objects.filter(pk=org.pk).update(creditos_disponibles=F('creditos_disponibles') + 1)
                PagoCredito.objects.create(
                    organizador=org,
                    admin=request.user,
                    creditos_agregados=1,
                    monto=Decimal('10.00'),
                    metodo_pago='Yape / WhatsApp',
                    nota='Recarga manual desde Panel Admin',
                )
                registrar_auditoria(
                    accion='Crédito agregado',
                    entidad_tipo='usuario',
                    entidad_id=org.id,
                    detalle=f'+1 crédito de evento (S/ 10) añadido a {org.nombre_completo}',
                    request=request,
                )
            messages.success(request, f'+1 crédito (S/ 10) añadido a {org.nombre_completo}.')
            return redirect(f'{request.path}?tab=organizadores')

        elif accion == 'resetear_clave':
            org = get_object_or_404(Usuario, pk=request.POST.get('organizador_id'), rol=Usuario.Rol.ORGANIZADOR)
            clave_temp = generar_clave_temporal()
            org.set_password(clave_temp)
            org.debe_cambiar_clave = True
            org.save(update_fields=['password', 'debe_cambiar_clave'])
            registrar_auditoria(
                accion='Clave reseteada',
                entidad_tipo='usuario',
                entidad_id=org.id,
                detalle=f'Nueva clave temporal generada para {org.correo}',
                request=request,
            )
            login_url = request.build_absolute_uri('/login/')
            mensaje_wa = (
                f'Hola {org.nombre_completo}, tu nueva clave temporal para Amigo Secreto Navideño es:\n\n'
                f'Ingreso: {login_url}\nCorreo: {org.correo}\nClave temporal: {clave_temp}\n\n'
                f'Al iniciar sesión te pediremos crear tu contraseña definitiva.'
            )
            request.session['ultimo_org_wa'] = {
                'titulo': f'Nueva clave temporal para "{org.nombre_completo}"',
                'clave': clave_temp,
                'mensaje': mensaje_wa,
                'wa_url': f'https://wa.me/?text={quote(mensaje_wa)}',
            }
            return redirect(f'{request.path}?tab=organizadores')

        elif accion == 'toggle_suspender':
            evento = get_object_or_404(Evento, pk=request.POST.get('evento_id'))
            if evento.estado == Evento.Estado.SUSPENDIDO:
                evento.estado = Evento.Estado.SORTEADO if evento.sorteado_en else Evento.Estado.PENDIENTE
                evento.suspendido_en = None
                evento.motivo_suspension = ''
                accion_log = 'Evento reactivado'
            else:
                evento.estado = Evento.Estado.SUSPENDIDO
                evento.suspendido_en = timezone.now()
                evento.motivo_suspension = 'Suspendido por administración'
                accion_log = 'Evento suspendido'
            evento.save(update_fields=['estado', 'suspendido_en', 'motivo_suspension'])
            registrar_auditoria(
                accion=accion_log,
                entidad_tipo='evento',
                entidad_id=evento.id,
                detalle=f'Estado actualizado a {evento.get_estado_display()} ({evento.nombre})',
                request=request,
            )
            messages.success(request, f'{evento.nombre}: {evento.get_estado_display()}.')
            return redirect(f'{request.path}?tab=eventos')

    q_org = (request.GET.get('q_org') or '').strip()
    organizadores = (
        Usuario.objects.filter(rol=Usuario.Rol.ORGANIZADOR)
        .annotate(num_eventos=Count('eventos'))
        .order_by('-creado_en')
    )
    if q_org:
        organizadores = organizadores.filter(
            Q(nombre_completo__icontains=q_org) | Q(correo__icontains=q_org)
        )

    q_ev = (request.GET.get('q_ev') or '').strip()
    estado_ev = (request.GET.get('estado_ev') or '').strip()
    eventos = (
        Evento.objects.select_related('organizador', 'tematica')
        .annotate(num_participantes=Count('participantes'))
        .order_by('-creado_en')
    )
    if q_ev:
        eventos = eventos.filter(Q(nombre__icontains=q_ev) | Q(organizador__nombre_completo__icontains=q_ev))
    if estado_ev in Evento.Estado.values:
        eventos = eventos.filter(estado=estado_ev)

    pagos_qs = PagoCredito.objects.select_related('organizador').order_by('-creado_en')
    auditoria_qs = AuditoriaLog.objects.all()
    actividad_reciente = auditoria_qs[:5]

    organizadores = Paginator(organizadores, 15).get_page(request.GET.get('page_org'))
    eventos = Paginator(eventos, 15).get_page(request.GET.get('page_ev'))
    pagos = Paginator(pagos_qs, 15).get_page(request.GET.get('page_pago'))
    auditoria = Paginator(auditoria_qs, 15).get_page(request.GET.get('page_aud'))

    ingresos_total = PagoCredito.objects.filter(estado=PagoCredito.Estado.APROBADO).aggregate(total=Sum('monto'))['total'] or Decimal('0.00')
    eventos_activos = Evento.objects.exclude(estado=Evento.Estado.SUSPENDIDO).count()
    total_orgs = Usuario.objects.filter(rol=Usuario.Rol.ORGANIZADOR).count()

    # Venta semanal / filtro por rango de fechas (usa rangos datetime para evitar CONVERT_TZ nulo en MySQL)
    _MESES = ('', 'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre')
    tz = timezone.get_current_timezone()
    hoy = timezone.localtime().date()
    desde_raw = (request.GET.get('desde') or '').strip()
    hasta_raw = (request.GET.get('hasta') or '').strip()
    fecha_desde = parse_date(desde_raw) if desde_raw else (hoy - timedelta(days=6))
    fecha_hasta = parse_date(hasta_raw) if hasta_raw else hoy
    if not fecha_desde:
        fecha_desde = hoy - timedelta(days=6)
    if not fecha_hasta:
        fecha_hasta = hoy
    if fecha_desde > fecha_hasta:
        fecha_desde, fecha_hasta = fecha_hasta, fecha_desde
    filtro_fechas_activo = bool(desde_raw or hasta_raw)

    dt_desde = timezone.make_aware(datetime.combine(fecha_desde, time.min), tz)
    dt_hasta = timezone.make_aware(datetime.combine(fecha_hasta, time.max), tz)
    pagos_rango = PagoCredito.objects.filter(
        estado=PagoCredito.Estado.APROBADO,
        creado_en__gte=dt_desde,
        creado_en__lte=dt_hasta,
    )
    total_rango = pagos_rango.aggregate(total=Sum('monto'))['total'] or Decimal('0.00')

    dias_rango = (fecha_hasta - fecha_desde).days + 1
    semanas = []
    max_monto = Decimal('10.00')
    if dias_rango <= 14:
        for i in range(dias_rango):
            dia = fecha_desde + timedelta(days=i)
            dia_ini = timezone.make_aware(datetime.combine(dia, time.min), tz)
            dia_fin = timezone.make_aware(datetime.combine(dia, time.max), tz)
            total_dia = pagos_rango.filter(creado_en__gte=dia_ini, creado_en__lte=dia_fin).aggregate(total=Sum('monto'))['total'] or Decimal('0.00')
            if total_dia > max_monto:
                max_monto = total_dia
            semanas.append({
                'label': 'Hoy' if dia == hoy else str(dia.day),
                'monto': total_dia,
                'es_actual': dia == hoy,
            })
    else:
        # Agrupa en bloques semanales cuando el rango supera 14 días
        cursor = fecha_desde
        idx = 1
        while cursor <= fecha_hasta:
            fin = min(cursor + timedelta(days=6), fecha_hasta)
            sem_ini = timezone.make_aware(datetime.combine(cursor, time.min), tz)
            sem_fin = timezone.make_aware(datetime.combine(fin, time.max), tz)
            total_sem = pagos_rango.filter(creado_en__gte=sem_ini, creado_en__lte=sem_fin).aggregate(total=Sum('monto'))['total'] or Decimal('0.00')
            if total_sem > max_monto:
                max_monto = total_sem
            semanas.append({
                'label': f'S{idx}',
                'monto': total_sem,
                'es_actual': cursor <= hoy <= fin,
            })
            cursor = fin + timedelta(days=1)
            idx += 1

    for s in semanas:
        # Entero para evitar coma decimal en locale es-pe dentro de style="height:...%"
        s['altura'] = round((float(s['monto']) / float(max_monto)) * 88) if (max_monto and s['monto'] > 0) else 0

    ultimo_org_wa = request.session.pop('ultimo_org_wa', None)

    if fecha_desde.month == fecha_hasta.month and fecha_desde.year == fecha_hasta.year:
        mes_label = f'{_MESES[fecha_desde.month]} {fecha_desde.year}'
    elif fecha_desde.year == fecha_hasta.year:
        mes_label = f'{_MESES[fecha_desde.month]} – {_MESES[fecha_hasta.month]} {fecha_hasta.year}'
    else:
        mes_label = f'{_MESES[fecha_desde.month]} {fecha_desde.year} – {_MESES[fecha_hasta.month]} {fecha_hasta.year}'

    return render(request, 'admin_oqentra/dashboard.html', {
        'seccion_activa': seccion,
        'ingresos_total': ingresos_total,
        'eventos_activos': eventos_activos,
        'total_orgs': total_orgs,
        'organizadores': organizadores,
        'eventos': eventos,
        'pagos': pagos,
        'auditoria': auditoria,
        'actividad_reciente': actividad_reciente,
        'semanas': semanas,
        'mes_label': mes_label,
        'max_monto': max_monto,
        'fecha_desde': fecha_desde.isoformat(),
        'fecha_hasta': fecha_hasta.isoformat(),
        'total_rango': total_rango,
        'filtro_fechas_activo': filtro_fechas_activo,
        'q_org': q_org,
        'q_ev': q_ev,
        'estado_ev': estado_ev,
        'clave_sugerida': generar_clave_temporal(),
        'ultimo_org_wa': ultimo_org_wa,
    })
