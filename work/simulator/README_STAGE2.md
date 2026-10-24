# Larvitar V0.1 - etapa 2

La etapa 2 añade una personalidad configurable y variación de comportamiento
sin introducir todavía entradas, rutinas ni memoria persistente.

## Personalidad actual

El perfil `Larvitar-curioso` combina:

- curiosidad alta: favorece `LOOK`;
- independencia media-alta: mantiene periodos autónomos de movimiento;
- juego moderado: introduce `PLAY` sin dominar la conducta;
- calma alta: conserva periodos de `IDLE` relativamente largos;
- sueño moderado: permite descansar sin convertirlo en una necesidad.

Los valores están en `PersonalityConfig` y se pueden sustituir sin cambiar el
simulador ni el futuro adaptador del ESP32.

## Variación

- Las animaciones se seleccionan entre las disponibles para cada estado.
- Se evita repetir inmediatamente la misma animación.
- Los estados recientes reciben un cooldown básico.
- Las duraciones se aleatorizan dentro de rangos configurables.
- La personalidad modifica los pesos de transición y las duraciones.
- `--seed` permite repetir exactamente una sesión para depuración.

Ejemplo:

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --time-scale 4 --debug --seed 246
```
