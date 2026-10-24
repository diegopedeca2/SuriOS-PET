package com.surios.pet.wear;

/** Commands exposed by the Wear OS remote control. */
enum PetCommand {
    SALUDAR("SALUDAR", "SALUDAR"),
    ACARICIAR("ACARICIAR", "ACARICIAR"),
    JUGAR("JUGAR", "JUGAR"),
    DESCANSAR("DESCANSAR", "DESCANSAR"),
    DESPERTAR("DESPERTAR", "DESPERTAR"),
    SI("SÍ", "RESPUESTA:SI"),
    MAS_TARDE("MÁS TARDE", "RESPUESTA:MAS_TARDE"),
    CANCELAR("CANCELAR", "CANCELAR");

    final String label;
    final String wireValue;

    PetCommand(String label, String wireValue) {
        this.label = label;
        this.wireValue = wireValue;
    }
}
