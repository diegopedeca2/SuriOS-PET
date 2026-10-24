# SuriOS PET — mando Wear OS

Aplicación inicial para usar un reloj Wear OS como mando de interacción de PET.
La mascota, las animaciones, la personalidad y la memoria permanecen en el
ESP32-S3; el reloj solo muestra controles y envía órdenes BLE.

## Interfaz

La primera pantalla sigue el lenguaje visual de SuriOS:

- Fondo nocturno casi negro.
- Paneles azul petróleo y acentos cian/lila.
- Tipografía monoespaciada y etiquetas breves.
- Ocho acciones en una cuadrícula compacta para relojes redondos o cuadrados.
- Indicador superior `DEMO`, `SCAN` o `BLE OK`.

Acciones incluidas:

`SALUDAR`, `ACARICIAR`, `JUGAR`, `DESCANSAR`, `DESPERTAR`, `SÍ`,
`MÁS TARDE` y `CANCELAR`.

## Protocolo BLE inicial

El ESP32 deberá anunciarse con un nombre que empiece por `SuriOS PET`,
`PET-SuriOS` o `Larvitar`.

| Elemento | UUID |
| --- | --- |
| Servicio PET | `d5f0b100-7f7c-4a76-8f0d-5a6f2a3d1000` |
| Comandos | `d5f0b101-7f7c-4a76-8f0d-5a6f2a3d1000` |
| Estado | `d5f0b102-7f7c-4a76-8f0d-5a6f2a3d1000` |

La característica de comandos acepta texto UTF-8 terminado en salto de línea:

```text
SALUDAR
ACARICIAR
JUGAR
DESCANSAR
DESPERTAR
RESPUESTA:SI
RESPUESTA:MAS_TARDE
CANCELAR
```

## Abrir y compilar

Abrir `D:\PETSuriOS\work\wearos` en Android Studio y seleccionar el módulo
`wear`. También se puede compilar desde PowerShell cuando el SDK esté
configurado:

```powershell
.\gradlew.bat :wear:assembleDebug
```

El modo visual se puede probar sin el ESP32: las pulsaciones muestran la orden
en pantalla y la aplicación permanece en estado `DEMO / SIN ENLACE`.

## Estado actual

- Interfaz del mando: implementada.
- Permisos BLE y búsqueda de `SuriOS PET`: implementados.
- Conexión GATT y escritura de comandos: implementadas.
- Servicio BLE equivalente en el firmware del ESP32: pendiente.
