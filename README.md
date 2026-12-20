# Amigo Secreto Navideño · Oqentra Group

Plataforma SaaS en **Django + MySQL** para organizar intercambios de Amigo Secreto con sorteo confidencial, PIN privado por correo, lista de deseos con foto y 4 temáticas visuales (`clasica`, `elegante`, `divertida`, `corporativa`).

## Estructura

- `config/` — Configuración Django (`settings.py`, `urls.py`, `context_processors.py`).
- `usuarios/` — Autenticación, roles (`admin` / `organizador`), cambio obligatorio de clave y pagos de créditos (`S/ 10`).
- `eventos/` — Eventos, temáticas, participantes, exclusiones, sorteo secreto, deseos y envío de correos HTML (PIN y aviso de sorteo).
- `auditoria/` — Panel administrativo Oqentra, gráficos de venta semanal y registro de auditoría.
- `templates/` y `static/` — Interfaz responsiva mobile-first y plantillas de correo.

## Puesta en marcha local

```bash
python3 -m venv venv
source venv/bin/activate
pip install django pymysql pillow python-dotenv
```

1. Copia `.env.example` a `.env` y completa tus credenciales de MySQL, `WHATSAPP_SOPORTE` y SMTP (`EMAIL_*`).
2. Crea la base de datos vacía `secreto_oqentra` en MySQL (`utf8mb4`).
3. Ejecuta migraciones, crea tu superusuario y levanta el servidor:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Rutas principales

| Ruta | Descripción |
| --- | --- |
| `/` | Landing comercial |
| `/login/` | Acceso de organizadores |
| `/dashboard/` | Mis Eventos y créditos |
| `/eventos/<slug>/` | Panel del evento (participantes, exclusiones, sorteo, personalización) |
| `/e/<slug>/` | Acceso del participante (nombre + PIN) |
| `/admin-oqentra/login/` | Acceso administrativo |
| `/admin-oqentra/` | Panel Oqentra (resumen, organizadores, eventos, pagos, auditoría) |

## Notas de correo (SMTP)

- Si `EMAIL_HOST`, `EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD` están definidos en `.env`, Django usa SMTP automáticamente; si no, imprime los correos en consola.
- Para **Namecheap**, usa `EMAIL_HOST=mail.tudominio.com`, `EMAIL_PORT=465` y `EMAIL_USE_SSL=True`.
