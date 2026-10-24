# Cierre documental del sprint — SuriOS PET / Larvitar V0.1

**Fecha de cierre:** 24/10/2026  
**Estado:** pausado hasta disponer del ESP32-S3 con pantalla 160×80  
**Alcance:** simulador, assets de Larvitar, motor de comportamiento, rutinas,
interacciones y mando Wear OS

## Resultado

El sprint queda cerrado en el entorno de simulación. La siguiente fase requiere
verificación sobre el hardware físico: inicialización de la pantalla, tiempos
reales, consumo, almacenamiento, Bluetooth BLE y respuesta visual del módulo.

## Entregado

### Simulador

- Motor de comportamiento autónomo independiente del renderizador.
- Estados `IDLE`, `WALK`, `LOOK`, `PLAY`, `SLEEP`, `REACT` e `INTERACT`.
- Movimiento horizontal con las direcciones corregidas de Larvitar.
- Escala nominal de sprite 300 %, limitada automáticamente por el área 160×80.
- Interacciones mediante teclado y secuencias temporizadas.
- Portraits mostrados como una pantalla temporal de 80×80 píxeles dentro del
  lienzo lógico 160×80.

### Rutinas horarias

- Al iniciar el dispositivo: `Sleep` 10 s → `Wake` → portrait `Inspired`.
- A las 14:00 y 21:00: pregunta `¿VAMOS A COMER?`.
- Respuesta afirmativa: portrait `Joyous` → animación `Eat`.
- Respuesta negativa o “más tarde”: portrait `Worried` y reintento a los 30
  minutos.
- Sin respuesta: cierre sin penalización y reintento a los 30 minutos.
- A las 23:00: portrait `Sigh` → animación `EventSleep`.
- Fuera de rutinas: `Idle` 60 s → animación aleatoria 10 s, excluyendo `Eat`,
  `Wake`, `Sleep` y `EventSleep`.
- La hora se obtiene del reloj real del sistema mediante `datetime.now()`.

### Interacciones manuales

- `G`: saludar.
- `C`: acariciar; portrait `Joyous` durante 10 s.
- `J`: jugar; portrait `Happy` y `Swing`, `Rotate`, `Hop` en orden aleatorio,
  5 s cada uno.
- `V`: paseo; `Walk` durante 3 s con dirección aleatoria.
- `R`: descansar.
- `E`: despertar.
- `Y`, `N`, `M`: responder a la rutina de comida.

### Assets

- Larvitar identificado como Pokémon #0246.
- 17 portraits cruzados con los nombres de PMD Sprite Repository:
  `Normal`, `Happy`, `Pain`, `Angry`, `Worried`, `Sad`, `Crying`, `Shouting`,
  `Teary-Eyed`, `Determined`, `Joyous`, `Inspired`, `Surprised`, `Dizzy`,
  `Sigh`, `Stunned` y `Special3`.
- Renombrados los 17 PNG, 17 archivos RGB565 y 17 máscaras.
- El pipeline conserva los nombres de emoción al regenerar Larvitar.
- Los assets originales se mantienen separados de los exportados.

### Wear OS

- Proyecto independiente en `work/wearos`.
- Aplicación standalone para Wear OS con estética SuriOS.
- Ocho controles BLE: saludar, acariciar, jugar, descansar, despertar, sí,
  más tarde y cancelar.
- Servicio BLE, característica de comandos y característica de estado definidos
  en `work/wearos/README.md`.
- APK debug generado correctamente. La conexión real queda pendiente del
  firmware BLE del ESP32-S3.

## Auditoría técnica

| Área | Resultado |
|---|---|
| Tests Python | 34 correctos |
| Validación de portraits | 17 entradas, 51 archivos asociados, 0 faltantes |
| Animaciones requeridas | `Sleep`, `Wake`, `Eat`, `EventSleep`, `Swing`, `Rotate`, `Hop` y `Walk` disponibles |
| Avance de frames | Verificado específicamente para `Eat` |
| Resolución lógica | 160×80 |
| Compilación Wear OS | `:wear:assembleDebug` correcta |
| Firmware C++ independiente | Fuente revisada; compilación no ejecutada porque no hay toolchain C++ instalado |
| Persistencia física | Pendiente de seleccionar NVS/LittleFS y validar hardware |
| Pantalla táctil | No confirmada; el diseño actual no depende de ella |
| Bluetooth | BLE disponible en ESP32-S3; servicio del firmware pendiente |
| Hardware real | No probado todavía |

## Limitaciones conocidas

1. El pinout exacto y el controlador real de la pantalla deben confirmarse con
   el dispositivo físico.
2. El simulador representa la pantalla y el comportamiento, pero no mide
   rendimiento, consumo, memoria disponible ni latencia del TFT.
3. El servicio BLE del ESP32 todavía no está implementado; la app Wear OS solo
   tiene preparado el cliente GATT.
4. El reloj de inicio y las rutinas están implementados en el simulador; su
   equivalente embebido deberá usar una fuente de hora disponible en el ESP32.
5. Los portraits y sprites procedentes de PMD Collab requieren conservar los
   créditos de sus autores y respetar sus condiciones de uso no comercial.

## Próxima reapertura

Cuando llegue el ESP32-S3:

1. Confirmar modelo, pinout y controlador TFT.
2. Dibujar un frame RGB565 y comprobar orientación, offsets y backlight.
3. Integrar el catálogo exportado de Larvitar.
4. Implementar el servicio BLE con los UUID documentados.
5. Probar las rutinas con el reloj real y revisar tiempos.
6. Validar la app Wear OS contra el dispositivo.
7. Sustituir el almacenamiento de desarrollo por NVS o LittleFS.

## Reproducción de las pruebas

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --debug --sprite-scale 3
```

```powershell
python -m unittest discover -v
```

Para compilar la app Wear OS:

```powershell
cd D:\PETSuriOS\work\wearos
.\gradlew.bat :wear:assembleDebug
```

## Control de versiones

El proyecto no tenía repositorio Git ni remoto configurado al realizar el
cierre. Se prepara un repositorio local inicial con el alcance de este sprint:
documentación, simulador, firmware base, Wear OS, guía del ESP32 y assets de
Larvitar. Los assets de las demás mascotas y de SCARAX permanecen sin mezclar
ni modificar, pendientes de sus propios sprints. El `push` requiere
proporcionar posteriormente la URL del remoto autorizado.
