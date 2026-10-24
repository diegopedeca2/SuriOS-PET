package com.surios.pet.wear;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.Window;

/** Wear OS entry point. The watch is a remote control; PET remains on the ESP32. */
public final class MainActivity extends Activity implements
        PetControlView.Listener, PetBleClient.Listener {
    private static final int BLE_PERMISSION_REQUEST = 3001;

    private PetControlView controlView;
    private PetBleClient bleClient;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        controlView = new PetControlView(this);
        controlView.setListener(this);
        bleClient = new PetBleClient(this, this);
        setContentView(controlView);
    }

    @Override
    protected void onDestroy() {
        if (bleClient != null) {
            bleClient.close();
        }
        super.onDestroy();
    }

    @Override
    public void onConnectRequested() {
        if (!hasBlePermission()) {
            requestBlePermission();
            return;
        }
        bleClient.startScan();
    }

    @Override
    public void onCommand(PetCommand command) {
        bleClient.send(command);
        controlView.showFeedback(command.label + (hasBlePermission() ? " / ENVIADO" : " / DEMO"));
    }

    @Override
    public void onBleState(String label, boolean connected, boolean scanning) {
        controlView.setBleState(label, connected, scanning);
        if ("CONECTADO".equals(label)) {
            controlView.showFeedback("LARVITAR EN LINEA");
        }
    }

    @Override
    public void onCommandResult(boolean sent) {
        if (!sent && controlView != null) {
            controlView.showFeedback("DEMO / SIN ENLACE");
        }
    }

    private boolean hasBlePermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            return checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) == PackageManager.PERMISSION_GRANTED
                    && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED;
        }
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void requestBlePermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            requestPermissions(new String[]{
                    Manifest.permission.BLUETOOTH_SCAN,
                    Manifest.permission.BLUETOOTH_CONNECT
            }, BLE_PERMISSION_REQUEST);
        } else {
            requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION}, BLE_PERMISSION_REQUEST);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == BLE_PERMISSION_REQUEST && hasBlePermission()) {
            bleClient.startScan();
        } else if (requestCode == BLE_PERMISSION_REQUEST) {
            controlView.showFeedback("BLE SIN PERMISO");
        }
    }
}
