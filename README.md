# Sistema privado para pasaporte cubano

Versión mejorada del portal para **Bermudez Notary Multiservice**.

## Qué incluye ahora
- Panel con branding del negocio
- Buscador por nombre, pasaporte, teléfono o referencia
- Expediente por cliente
- Subida de ID, pasaporte y foto
- Checklist del paquete antes de enviar a Washington
- Control de cobros
- Recibo imprimible
- Página imprimible del checklist
- Tracking y estatus del trámite
- Base de datos SQLite local

## Cómo usar
1. Instala Python 3.11 o superior.
2. En la carpeta del proyecto instala dependencias:
   ```bash
   pip install -r requirements.txt
   ```
3. Configura usuario, contraseña y datos del negocio:
   ```bash
   export APP_USERNAME=tuusuario
   export APP_PASSWORD=tuclavefuerte
   export SECRET_KEY=una-clave-larga-y-segura
   export BUSINESS_NAME="Bermudez Notary Multiservice"
   export BUSINESS_PHONE="502-600-6225"
   export BUSINESS_EMAIL="tuemail@ejemplo.com"
   export BUSINESS_CITY="Louisville, Kentucky"
   ```
   En Windows PowerShell:
   ```powershell
   setx APP_USERNAME "tuusuario"
   setx APP_PASSWORD "tuclavefuerte"
   setx SECRET_KEY "una-clave-larga-y-segura"
   setx BUSINESS_NAME "Bermudez Notary Multiservice"
   setx BUSINESS_PHONE "502-600-6225"
   setx BUSINESS_EMAIL "tuemail@ejemplo.com"
   setx BUSINESS_CITY "Louisville, Kentucky"
   ```
4. Ejecuta la app:
   ```bash
   python app.py
   ```
5. Abre en el navegador:
   ```
   http://127.0.0.1:5000
   ```

## Credenciales por defecto
- Usuario: `admin`
- Contraseña: `123456`

## Importante
Esta versión sigue siendo una app local. Antes de usarla con clientes reales:
- cambia credenciales y SECRET_KEY
- no la pongas pública sin HTTPS
- usa respaldos cifrados
- limita quién tiene acceso a la computadora

## Próximos pasos recomendados
- subirla a un servidor privado con HTTPS
- agregar firma del cliente
- exportar PDF real del recibo
- respaldo automático diario
- usuarios separados para empleados
