# Larvitar V0.1 - etapa 1

La etapa 1 añade un motor autónomo independiente de Tkinter y Pillow. El
simulador solo consume su `BehaviorSnapshot` y representa el resultado.

## Ejecución

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --time-scale 4 --debug
```

Controles de desarrollo:

- `I`: forzar `IDLE`.
- `W`: forzar `WALK`.
- `L`: forzar `LOOK`.
- `P`: forzar `PLAY`.
- `S`: forzar `SLEEP`.
- `R`: forzar `REACT`.
- `N`: forzar `INTERACT`.
- `0`-`7`: cambiar orientación.
- `+`/`-`: multiplicar o reducir la velocidad del tiempo.
- `D`: mostrar u ocultar el estado interno.
- `Q` o `Esc`: cerrar.

## Comportamiento cubierto

- Transiciones autónomas entre `IDLE`, `WALK`, `LOOK`, `PLAY` y `SLEEP`.
- Estados `REACT` e `INTERACT` disponibles para las siguientes etapas.
- Duraciones aleatorias reproducibles mediante `--seed`.
- Movimiento horizontal con rebote en los límites de `160x80`.
- Evitación básica de repeticiones inmediatas.
- Selección de animaciones reales de Larvitar con alternativas cuando falta
  una animación específica.

Todavía no incluye entradas de usuario, rutinas horarias ni memoria
persistente; quedan para las etapas siguientes.
