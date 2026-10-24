package com.surios.pet.wear;

import android.annotation.SuppressLint;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothGatt;
import android.bluetooth.BluetoothGattCallback;
import android.bluetooth.BluetoothGattCharacteristic;
import android.bluetooth.BluetoothGattService;
import android.bluetooth.BluetoothManager;
import android.bluetooth.le.BluetoothLeScanner;
import android.bluetooth.le.ScanCallback;
import android.bluetooth.le.ScanResult;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

/**
 * Small BLE central for the PET remote control.
 *
 * The UUIDs are deliberately kept in one place so the ESP32 firmware can use
 * exactly the same protocol. The firmware will advertise as "SuriOS PET".
 */
final class PetBleClient {
    static final UUID SERVICE_UUID = UUID.fromString("d5f0b100-7f7c-4a76-8f0d-5a6f2a3d1000");
    static final UUID COMMAND_UUID = UUID.fromString("d5f0b101-7f7c-4a76-8f0d-5a6f2a3d1000");
    static final UUID STATUS_UUID = UUID.fromString("d5f0b102-7f7c-4a76-8f0d-5a6f2a3d1000");

    interface Listener {
        void onBleState(String label, boolean connected, boolean scanning);
        void onCommandResult(boolean sent);
    }

    private static final long SCAN_WINDOW_MS = 8_000L;
    private final Context context;
    private final Listener listener;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final BluetoothAdapter adapter;
    private BluetoothLeScanner scanner;
    private BluetoothGatt gatt;
    private BluetoothGattCharacteristic commandCharacteristic;
    private boolean scanning;

    PetBleClient(Context context, Listener listener) {
        this.context = context.getApplicationContext();
        this.listener = listener;
        BluetoothManager manager = (BluetoothManager) this.context.getSystemService(Context.BLUETOOTH_SERVICE);
        adapter = manager == null ? null : manager.getAdapter();
    }

    @SuppressLint("MissingPermission")
    void startScan() {
        if (adapter == null || !adapter.isEnabled()) {
            state("BLUETOOTH OFF", false, false);
            return;
        }
        if (scanning) {
            return;
        }
        scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) {
            state("BLE NO DISP.", false, false);
            return;
        }
        scanning = true;
        state("BUSCANDO", false, true);
        scanner.startScan(scanCallback);
        mainHandler.postDelayed(this::stopScan, SCAN_WINDOW_MS);
    }

    @SuppressLint("MissingPermission")
    void stopScan() {
        if (!scanning) {
            return;
        }
        scanning = false;
        if (scanner != null) {
            scanner.stopScan(scanCallback);
        }
        if (gatt == null) {
            state("SIN ENLACE", false, false);
        }
    }

    @SuppressLint("MissingPermission")
    void send(PetCommand command) {
        if (gatt == null || commandCharacteristic == null) {
            listener.onCommandResult(false);
            return;
        }
        commandCharacteristic.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT);
        commandCharacteristic.setValue((command.wireValue + "\n").getBytes(StandardCharsets.UTF_8));
        boolean accepted = gatt.writeCharacteristic(commandCharacteristic);
        listener.onCommandResult(accepted);
    }

    @SuppressLint("MissingPermission")
    void close() {
        stopScan();
        if (gatt != null) {
            gatt.close();
            gatt = null;
        }
        commandCharacteristic = null;
    }

    @SuppressLint("MissingPermission")
    private void connect(BluetoothDevice device) {
        stopScan();
        state("CONECTANDO", false, false);
        gatt = device.connectGatt(context, false, gattCallback, BluetoothDevice.TRANSPORT_LE);
    }

    private void state(String label, boolean connected, boolean scanning) {
        mainHandler.post(() -> listener.onBleState(label, connected, scanning));
    }

    private boolean isPetName(String name) {
        if (name == null) {
            return false;
        }
        String normalized = name.trim().toUpperCase();
        return normalized.startsWith("SURIOS PET")
                || normalized.startsWith("PET-SURIOS")
                || normalized.startsWith("LARVITAR");
    }

    private final ScanCallback scanCallback = new ScanCallback() {
        @Override
        public void onScanResult(int callbackType, ScanResult result) {
            BluetoothDevice device = result.getDevice();
            String name = result.getScanRecord() == null
                    ? null
                    : result.getScanRecord().getDeviceName();
            if (name == null) {
                try {
                    name = device.getName();
                } catch (SecurityException ignored) {
                    // Permission is checked by MainActivity before scanning.
                }
            }
            if (isPetName(name)) {
                connect(device);
            }
        }
    };

    private final BluetoothGattCallback gattCallback = new BluetoothGattCallback() {
        @Override
        public void onConnectionStateChange(BluetoothGatt callbackGatt, int status, int newState) {
            if (newState == BluetoothGatt.STATE_CONNECTED) {
                state("DESCUBRIENDO", false, false);
                callbackGatt.discoverServices();
            } else {
                commandCharacteristic = null;
                state("SIN ENLACE", false, false);
            }
        }

        @Override
        public void onServicesDiscovered(BluetoothGatt callbackGatt, int status) {
            BluetoothGattService service = callbackGatt.getService(SERVICE_UUID);
            commandCharacteristic = service == null ? null : service.getCharacteristic(COMMAND_UUID);
            if (commandCharacteristic == null) {
                state("PROTOCOLO?", false, false);
            } else {
                state("CONECTADO", true, false);
            }
        }
    };
}
