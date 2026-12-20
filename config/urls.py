from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

from auditoria import views as auditoria_views
from eventos import views as eventos_views
from usuarios import views as usuarios_views

urlpatterns = [
    path('django-admin/', admin.site.urls),

    # Landing comercial (directo en config/urls.py, sin app aparte)
    path('', TemplateView.as_view(template_name='landing/index.html'), name='landing'),

    # Autenticación (usuarios)
    path('login/', usuarios_views.organizador_login, name='login'),
    path('primer-acceso/', usuarios_views.cambiar_password, name='cambiar_password'),
    path('logout/', usuarios_views.cerrar_sesion, name='logout'),
    path('admin-oqentra/login/', usuarios_views.admin_login, name='admin_login'),

    # Panel administrativo Oqentra (auditoria)
    path('admin-oqentra/', auditoria_views.admin_dashboard, name='admin_dashboard'),

    # Organizador y Participante (eventos)
    path('dashboard/', eventos_views.organizador_dashboard, name='organizador_dashboard'),
    path('eventos/nuevo/', eventos_views.evento_crear, name='evento_crear'),
    path('eventos/<slug:slug>/', eventos_views.evento_panel, name='evento_panel'),
    path('eventos/<slug:slug>/editar/', eventos_views.evento_editar, name='evento_editar'),
    path('e/<slug:slug>/', eventos_views.participante_acceso, name='participante_acceso'),
    path('e/<slug:slug>/mi-panel/', eventos_views.participante_panel, name='participante_panel'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
