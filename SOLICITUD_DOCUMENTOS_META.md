# Documentos requeridos para verificar el salón en Meta

Para activar WhatsApp Business Platform (WABA Cloud API) con número propio y con posibilidad de enviar mensajes proactivos (recordatorios, notificaciones), Meta exige **Business Verification**. Este trámite toma 24–72 horas hábiles una vez enviada la documentación completa.

Este documento se le entrega a la dueña del salón al inicio del onboarding.

---

## Lo que necesitamos de ti

### 1. Datos legales del salón

- [ ] **RUT del salón** (persona jurídica) o **RUT de la dueña** si es persona natural con giro.
- [ ] **Razón social** exacta tal como aparece en SII.
- [ ] **Giro** registrado (ej: "Servicios de peluquería y otros tratamientos de belleza").
- [ ] **Dirección comercial** completa (calle, número, comuna, ciudad).
- [ ] **Teléfono de contacto** del negocio (puede ser el chip que se usará para WhatsApp).
- [ ] **Email de contacto oficial** del salón.
- [ ] **Sitio web o Instagram/Facebook** (aunque sea en construcción — Meta valida presencia online).

### 2. Documentos escaneados (PDF o foto legible)

- [ ] **Iniciación de actividades ante el SII** o **e-RUT** con giro visible.
- [ ] **Patente comercial municipal** (si corresponde al tipo de actividad en tu comuna).
- [ ] **Cédula de identidad de la dueña** (ambos lados).
- [ ] **Comprobante de domicilio comercial** (cuenta de servicio básico a nombre del salón o contrato de arriendo).

### 3. Cuenta Meta Business

- [ ] Crear una cuenta en **business.facebook.com** con el email oficial del salón (no un email personal prestado).
- [ ] Agregarme (`adrianquilodran@gmail.com`) como **admin** del Business Manager para hacer la configuración técnica.

### 4. Número de WhatsApp

- [ ] **Chip nuevo** o chip del salón que NO esté siendo usado con WhatsApp personal ni WhatsApp Business actualmente.
- [ ] Si el chip ya tenía WhatsApp: desde la app → Ajustes → Cuenta → Eliminar mi cuenta. **Hacer esto antes** de registrarlo en WABA.
- [ ] El chip debe poder recibir SMS y llamadas durante el proceso de verificación (Meta envía código por ambos medios).

### 5. Cuenta Instagram

- [ ] Cuenta Instagram del salón configurada como **"Business"** o **"Creator"** (Ajustes → Cuenta → Cambiar a cuenta profesional). **No puede ser Personal**.
- [ ] Acceso a esa cuenta (me la abrís desde tu celular durante el paso de autorización).

---

## Qué hacemos nosotros

Con todo lo anterior en mano, el implementador (Adrián):

1. Configura el Business Manager y sube los documentos al formulario de Business Verification.
2. Crea la app Meta, agrega el producto WhatsApp, registra el chip, obtiene los tokens permanentes.
3. Registra los templates de mensaje (recordatorio de cita, reprogramación, vuelve pronto) — **aprobación Meta: 24–48 h adicionales**.
4. Conecta la cuenta Instagram vía Business Login y obtiene el token de publicación.
5. Todo queda cargado en el servidor — vos no tenés que tocar nada técnico.

---

## Calendario sugerido

| Día | Acción |
|---|---|
| D+0 | Envío este documento, empieza a juntar papeles |
| D+1 / D+2 | Me entregas documentos y accesos |
| D+2 | Subo verification + empiezo setup técnico |
| D+3 a D+5 | Meta aprueba verification + templates |
| D+5 a D+7 | Testing con la dueña + primeras estilistas |
| D+7 en adelante | Operación real con clientas |

---

## Contacto

**Adrián Quilodrán**
WhatsApp: +56 9 9092 1299
Email: adrianquilodran@gmail.com
