# Tarea diaria Smartick (9:30 pm CDMX)

Dashboard: https://reportes-chasep.chasep13588.workers.dev/p/smartick/
Archivos: `data.json` (datos), `template.html` (diseño), `build.py` (genera index.html, PDF y resumen).

## 1. Leer correos nuevos
- Gmail rp13588@gmail.com, `from:latam@smartick.com newer_than:3d`.
- Ignora los mensajes cuyo ID ya esté en `procesados` (IDs de Spark) y también los que ya estén en `procesados_gmail` (IDs de Gmail). Al procesar uno, agrega su ID de Gmail a `procesados_gmail`.
- Ignora promociones o bienvenida (sin datos de sesión).

## 2. Cómo convertir cada correo en una sesión
Asunto "🧮 <Nombre> · Sesión de Matemáticas · DD/MM/AAAA[ - Incompleta]" → fecha = la del asunto; nina = antonella / luciana.
- Cuerpo "Hoy <Nombre> realizó una prueba de nivel" → `estado: "prueba"`.
- Asunto con "Incompleta" o cuerpo "no finalizó" → `estado: "incompleta"`.
- Cuerpo "El rendimiento ... fue BUENO/REGULAR/..." → `estado: "completa"` y `rendimiento` = esa palabra.
- Línea "H:MM - H:MM a. m./p. m. <Velocidad> NN%" → inicio/fin en 24 h, minutos = fin − inicio, velocidad, efectividad.
- "Realizó N ejercicios" → ejercicios.
- Bajo "CONTENIDO EFECTIVIDAD VELOCIDAD": cada línea "<tema> ok/total" → temas.
- "completó este tutorial: <título>" → tutoriales. "Logros obtenidos: <logro>" → logros.
- Si la suma de los totales de los temas ≠ ejercicios, pon en `nota`: "Smartick reporta N ejercicios, pero los temas suman M."
Asunto "Sesión de <Nombre> de Matemáticas sin realizar el día DD/MM/AAAA" → `estado: "sin_sesion"` en ESA fecha (reemplaza "sin_reporte"/"pendiente").

## 3. Completar días
- Para cada niña y cada día desde su `inicio` hasta hoy: si no hay registro, agrega `sin_reporte` (días pasados) o `pendiente` (hoy).
- Un día con `pendiente` o `sin_reporte` se reemplaza en cuanto llegue su correo.
- Nunca dupliques (fecha, nina). `corte` = hoy; `generado` = fecha y hora actual.
- Si aparece una hija nueva (p. ej. Carola), agrégala a `ninas` con su fecha de inicio y un color nuevo.

## 4. Generar y publicar
`python3 build.py <carpeta_salida>` → valida, regenera `index.html`, crea `Smartick_<fecha>.pdf` y `resumen.txt`. Commit "Actualiza smartick <fecha>" y push a main.

## 5. Enviar al grupo de WhatsApp "Smartick" (Alejandro + Chantal), automático sin pedir OK
Skill whatsapp-chrome. Revisa que el reporte de hoy no esté ya enviado. Envía:
1. Texto: el contenido de `resumen.txt` (cada salto de línea = shift+Enter) + línea "📊 Dashboard: https://reportes-chasep.chasep13588.workers.dev/p/smartick/".
2. PDF `Smartick_<fecha>.pdf`.
3. HTML `Smartick_dashboard.html` (copia de index.html).
Archivos en la Mac mini: /Users/alejandrosepulveda/Claude/WhatsApp/salida/.
Marca como leídos en Gmail los correos de Smartick procesados.
