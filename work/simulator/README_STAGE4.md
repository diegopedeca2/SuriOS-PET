# Larvitar V0.1 - etapa 4

La etapa 4 añade interacciones espontáneas iniciadas por Larvitar.

## Funcionamiento

- El planificador espera un intervalo aleatorio antes de proponer algo.
- Selecciona entre atención, juego, curiosidad, saludo y paseo.
- Evita repetir inmediatamente el mismo tipo de propuesta.
- Aplica cooldown global y cooldown individual por propuesta.
- Si no hay respuesta, cierra la pregunta sin penalización.
- `MÁS TARDE` usa un cooldown más largo.
- Mientras duerme, Larvitar no inicia propuestas.

## Controles

Cuando aparezca una pregunta:

- `Y`: responder sí.
- `N`: responder no.
- `M`: responder más tarde.

El texto se muestra actualmente como una capa de desarrollo fuera del área
virtual de `160x80`; la composición final dentro de la pantalla física se
definirá en una fase posterior.

## Ejecución

```powershell
python D:\PETSuriOS\work\simulator\pet_simulator.py --autonomous --time-scale 4 --debug
```

La persistencia, las rutinas horarias y la memoria se mantienen fuera de esta
etapa.
