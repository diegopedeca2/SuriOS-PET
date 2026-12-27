# SuriOS-PET

Mascota virtual para ESP32-S3 con simulador en Python y mando para Wear OS.

| Componente | Dónde empezar |
| --- | --- |
| Simulador | [Motor y pruebas](work/simulator/) |
| Dispositivo | [Firmware](work/firmware/) |
| Reloj | [Aplicación Wear OS](work/wearos/) |
| Conversión de recursos | [Herramientas](work/tools/) |
| Historial | [Cierres de sprint](docs/) |

## Pruebas del simulador

Desde la raíz del proyecto, con Python y Pillow instalados, ejecuta `python -B -m unittest discover -s work/simulator`.

Las pruebas usan los recursos de Larvitar y Groudon. El repositorio incluye la muestra de Larvitar. Para regenerar los archivos de Groudon si faltan, necesitas estos originales locales.

- `assets/mascota/animaciones/originales/Groudon sprites.zip`
- `assets/mascota/retratos/originales/Groudon portraits.png`

Con ambos archivos disponibles, ejecuta `python work/tools/asset_pipeline.py`. El script escribe las animaciones y los retratos de Groudon en sus respectivas carpetas `exportadas`. Puede reemplazar exportaciones anteriores.

## Qué conservar

Guarda los originales, el código y los recursos que empaqueta Wear OS en `work/wearos/wear/src/main/assets`. Git excluye las nuevas carpetas de exportación, salvo la muestra de Larvitar, y la caché de PlatformIO. Una copia de Git por sí sola no incluye los originales locales sin seguimiento.

## Mantenimiento

[SPRINT PET · Reorganización del repositorio](docs/SPRINT_CIERRE_PET_REORGANIZACION_2026-12-27.md) · 27/12/2026
