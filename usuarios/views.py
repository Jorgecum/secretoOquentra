from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from auditoria.models import registrar_auditoria


def organizador_login(request):
    if request.user.is_authenticated:
        if request.user.es_admin:
            return redirect('admin_dashboard')
        return redirect('cambiar_password' if request.user.debe_cambiar_clave else 'organizador_dashboard')

    error = None
    if request.method == 'POST':
        correo = (request.POST.get('username') or '').strip().lower()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=correo, password=password)
        if user is not None and user.activo:
            login(request, user)
            if user.es_admin:
                return redirect('admin_dashboard')
            if user.debe_cambiar_clave:
                return redirect('cambiar_password')
            return redirect('organizador_dashboard')
        error = 'Correo o contraseña incorrectos. Verifica tus datos.'

    return render(request, 'organizador/login.html', {'error': error})


def admin_login(request):
    if request.user.is_authenticated and request.user.es_admin:
        return redirect('admin_dashboard')

    error = None
    if request.method == 'POST':
        correo = (request.POST.get('username') or '').strip().lower()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=correo, password=password)
        if user is not None and user.activo and user.es_admin:
            login(request, user)
            registrar_auditoria(
                accion='Inicio de sesión admin',
                entidad_tipo='usuario',
                entidad_id=user.id,
                detalle=f'Acceso a consola administrativa ({user.correo})',
                request=request,
            )
            return redirect('admin_dashboard')
        error = 'Credenciales inválidas o cuenta sin permisos de administrador.'

    return render(request, 'admin_oqentra/login.html', {'error': error})


@never_cache
@login_required
def cambiar_password(request):
    error = None
    if request.method == 'POST':
        actual = request.POST.get('old_password') or ''
        nueva1 = request.POST.get('new_password1') or ''
        nueva2 = request.POST.get('new_password2') or ''

        if not request.user.check_password(actual):
            error = 'La clave actual no es correcta.'
        elif len(nueva1) < 8:
            error = 'La nueva contraseña debe tener al menos 8 caracteres.'
        elif nueva1 != nueva2:
            error = 'Las contraseñas nuevas no coinciden.'
        else:
            request.user.set_password(nueva1)
            request.user.debe_cambiar_clave = False
            request.user.save(update_fields=['password', 'debe_cambiar_clave'])
            update_session_auth_hash(request, request.user)
            registrar_auditoria(
                accion='Contraseña actualizada',
                entidad_tipo='usuario',
                entidad_id=request.user.id,
                detalle='Cambio obligatorio completado en primer inicio',
                request=request,
            )
            messages.success(request, 'Tu nueva contraseña quedó guardada.')
            return redirect('organizador_dashboard')

    return render(request, 'organizador/cambiar_password.html', {'error': error})


@never_cache
def cerrar_sesion(request):
    es_admin = request.user.is_authenticated and request.user.es_admin
    logout(request)
    return redirect('admin_login' if es_admin else 'login')
