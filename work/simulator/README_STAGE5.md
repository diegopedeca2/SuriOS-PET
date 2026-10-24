# Larvitar V0.1 — rutinas horarias y portraits

Esta etapa añade la primera planificación basada en la hora real del sistema.
El reloj del ordenador no se acelera con `--time-scale`; ese multiplicador solo
acelera las duraciones visuales durante las pruebas.

## Inicio del dispositivo

Al iniciar el modo autónomo del simulador:

1. `Sleep` durante 10 segundos.
2. `Wake`.
3. Portrait `Inspired` con el saludo de buenos días.

Después comienza el ciclo normal: `Idle` durante un minuto y, a continuación,
un sprite aleatorio durante 10 segundos. Los bloques aleatorios no seleccionan
`Eat`, `Wake`, `Sleep` ni `EventSleep`.

## Rutinas de comida

A las 14:00 y a las 21:00 aparece:

```text
¿VAMOS A COMER?  [Y sí / N no / M más tarde]
```

- `Y`: portrait `Joyous` y después `Eat`.
- `N` o `M`: portrait `Worried`, vuelta al comportamiento normal y nuevo aviso
  a los 30 minutos.
- Sin respuesta: se cierra sin penalización y se vuelve a intentar a los 30
  minutos.

La rutina de las 23:00 tiene prioridad: portrait `Sigh` y después `EventSleep`,
que queda activo hasta una interacción de despertar o una nueva conexión.

## Teclas manuales

- `G`: saludar.
- `C`: acariciar — portrait `Joyous` durante 10 segundos.
- `J`: jugar — portrait `Happy` y después `Swing`, `Rotate` y `Hop` en orden
  aleatorio, 5 segundos cada uno.
- `V`: paseo — `Walk` durante 3 segundos en una dirección aleatoria.
- `R`: descansar.
- `E`: despertar.
- `Y`, `N`, `M`: responder a la pregunta de comida.
- `D`: mostrar depuración.
- `+` / `-`: acelerar o ralentizar las duraciones visuales.
- `Q` o `Esc`: salir.

## Ejecución

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --debug --sprite-scale 3
```

Las horas se consultan con `datetime.now()` en cada ciclo. Las pruebas
automatizadas permiten inyectar una hora fija para comprobar las rutinas sin
tener que esperar a las 14:00, 21:00 o 23:00.
