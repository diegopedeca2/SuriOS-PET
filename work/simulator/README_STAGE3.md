# Larvitar V0.1 - etapa 3

La etapa 3 añade interacciones manuales como eventos independientes del
teclado y del futuro hardware.

## Acciones

| Tecla | Acción | Respuesta inicial |
|---|---|---|
| `G` | Saludar | `REACT` + `Nod`/`Head` |
| `C` | Acariciar | `REACT` + `Nod`/`Pose` |
| `J` | Jugar | `PLAY` + `Hop`/`Tumble`/`Trip`/`Pose` |
| `R` | Descansar | `SLEEP` + `Sleep`/`EventSleep`/`Laying` |
| `E` | Despertar | `REACT` + `Wake` |

Las acciones se gestionan mediante `LarvitarInteractionController`; el
simulador solo traduce teclas a `UserAction`. Esto permite reemplazar después
el teclado por botones físicos sin cambiar la lógica.

Mientras Larvitar duerme, las acciones distintas de `DESPERTAR` se rechazan
sin penalización. Las reacciones tienen una duración limitada y vuelven al
comportamiento autónomo.

## Ejecución

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --time-scale 4 --debug
```

Todavía no se incluyen interacciones espontáneas, rutinas horarias ni memoria.
