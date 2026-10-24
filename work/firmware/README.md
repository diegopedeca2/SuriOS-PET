# PET firmware core

Esta carpeta contiene el núcleo independiente del hardware para PET. Está
preparado para integrarse después con Arduino o ESP-IDF cuando se confirme el
pinout interno del módulo `ESP32-S3-LCD-0.96`.

## Capas

- `include/pet/pet_core.hpp`: contratos para pantalla, catálogo de assets,
  almacenamiento, motor de animaciones y máquina de estados.
- `src/pet_core.cpp`: implementación sin dependencias de Arduino, ESP-IDF ni
  controlador TFT.
- `tests/`: reservado para pruebas de integración del núcleo.

## Adaptadores pendientes

1. `Display`: adaptador ST7789 que dibuje RGB565 usando la máscara de 1 byte
   por píxel.
2. `AnimationCatalog`: catálogo generado a partir de los `manifest.json` y
   archivos `.bin` de `assets/mascota/animaciones/exportadas/Groudon`.
3. `Storage`: persistencia en NVS o LittleFS.
4. Entrada: botones o sensores cuando se confirme el diseño final.

El núcleo usa ticks de 16 ms por defecto, equivalentes a una base aproximada
de 60 FPS. Los estados de interacción son de una sola ejecución y vuelven a
`Idle`; `Idle`, `Walk` y `Sleep` se repiten.
