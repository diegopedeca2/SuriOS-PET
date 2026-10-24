package com.surios.pet.wear;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.MotionEvent;
import android.view.View;

/** SuriOS-styled, dependency-free Wear OS remote-control surface. */
final class PetControlView extends View {
    interface Listener {
        void onConnectRequested();
        void onCommand(PetCommand command);
    }

    private static final int NIGHT = Color.rgb(5, 7, 13);
    private static final int PANEL = Color.rgb(16, 24, 39);
    private static final int PANEL_PRESSED = Color.rgb(25, 48, 68);
    private static final int CYAN = Color.rgb(126, 246, 215);
    private static final int BLUE = Color.rgb(114, 167, 255);
    private static final int LILAC = Color.rgb(200, 184, 255);
    private static final int TEXT = Color.rgb(244, 247, 255);
    private static final int MUTED = Color.rgb(145, 160, 184);
    private static final int WARNING = Color.rgb(255, 203, 115);

    private static final PetCommand[] COMMANDS = {
            PetCommand.SALUDAR, PetCommand.ACARICIAR,
            PetCommand.JUGAR, PetCommand.DESCANSAR,
            PetCommand.DESPERTAR, PetCommand.SI,
            PetCommand.MAS_TARDE, PetCommand.CANCELAR
    };

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pixelPaint = new Paint();
    private final RectF[] buttonRects = new RectF[COMMANDS.length];
    private Listener listener;
    private String linkLabel = "DEMO / SIN ENLACE";
    private String feedback = "LISTO PARA LARVITAR";
    private boolean connected;
    private boolean scanning;
    private int pressedIndex = -1;

    PetControlView(Context context) {
        super(context);
        setFocusable(true);
        pixelPaint.setTypeface(Typeface.MONOSPACE);
        pixelPaint.setSubpixelText(false);
        for (int i = 0; i < buttonRects.length; i++) {
            buttonRects[i] = new RectF();
        }
    }

    void setListener(Listener listener) {
        this.listener = listener;
    }

    void setBleState(String label, boolean connected, boolean scanning) {
        this.linkLabel = label;
        this.connected = connected;
        this.scanning = scanning;
        invalidate();
    }

    void showFeedback(String message) {
        feedback = message;
        invalidate();
        removeCallbacks(clearFeedback);
        postDelayed(clearFeedback, 2_400L);
    }

    private final Runnable clearFeedback = () -> {
        feedback = connected ? "ENLACE ACTIVO" : "LISTO PARA LARVITAR";
        invalidate();
    };

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        int width = getWidth();
        int height = getHeight();
        canvas.drawColor(NIGHT);

        drawHeader(canvas, width);

        float side = Math.max(8f, width * 0.075f);
        float gap = Math.max(5f, width * 0.035f);
        float top = Math.max(34f, height * 0.18f);
        float bottom = height - Math.max(20f, height * 0.10f);
        float cellWidth = (width - 2f * side - gap) / 2f;
        float cellHeight = (bottom - top - 3f * gap) / 4f;

        for (int index = 0; index < COMMANDS.length; index++) {
            int row = index / 2;
            int column = index % 2;
            float left = side + column * (cellWidth + gap);
            float buttonTop = top + row * (cellHeight + gap);
            buttonRects[index].set(left, buttonTop, left + cellWidth, buttonTop + cellHeight);
            drawButton(canvas, buttonRects[index], COMMANDS[index], index == pressedIndex);
        }

        pixelPaint.setTextSize(Math.max(8f, width * 0.045f));
        pixelPaint.setColor(MUTED);
        pixelPaint.setTextAlign(Paint.Align.CENTER);
        canvas.drawText(feedback, width / 2f, height - Math.max(6f, height * 0.035f), pixelPaint);
    }

    private void drawHeader(Canvas canvas, int width) {
        pixelPaint.setColor(CYAN);
        canvas.drawRect(0, 0, width, 2, pixelPaint);

        pixelPaint.setTextAlign(Paint.Align.LEFT);
        pixelPaint.setTypeface(Typeface.create(Typeface.MONOSPACE, Typeface.BOLD));
        pixelPaint.setTextSize(Math.max(11f, width * 0.060f));
        pixelPaint.setColor(TEXT);
        canvas.drawText("SURIOS // PET", 10, Math.max(17f, width * 0.095f), pixelPaint);

        pixelPaint.setTypeface(Typeface.MONOSPACE);
        pixelPaint.setTextSize(Math.max(8f, width * 0.040f));
        pixelPaint.setColor(LILAC);
        canvas.drawText("LARVITAR REMOTE", 10, Math.max(29f, width * 0.145f), pixelPaint);

        float dotX = width - 42f;
        float dotY = Math.max(16f, width * 0.080f);
        pixelPaint.setColor(connected ? CYAN : (scanning ? WARNING : BLUE));
        canvas.drawCircle(dotX, dotY, 4f, pixelPaint);
        pixelPaint.setTextAlign(Paint.Align.RIGHT);
        pixelPaint.setTextSize(Math.max(7f, width * 0.035f));
        pixelPaint.setColor(MUTED);
        String shortLabel = connected ? "BLE OK" : (scanning ? "SCAN" : "DEMO");
        canvas.drawText(shortLabel, width - 10, dotY + 3f, pixelPaint);
    }

    private void drawButton(Canvas canvas, RectF rect, PetCommand command, boolean pressed) {
        paint.setColor(pressed ? PANEL_PRESSED : PANEL);
        canvas.drawRoundRect(rect, 8f, 8f, paint);

        pixelPaint.setStyle(Paint.Style.STROKE);
        pixelPaint.setStrokeWidth(1f);
        pixelPaint.setColor(pressed ? CYAN : Color.rgb(35, 53, 76));
        canvas.drawRoundRect(rect, 8f, 8f, pixelPaint);
        pixelPaint.setStyle(Paint.Style.FILL);

        pixelPaint.setTypeface(Typeface.create(Typeface.MONOSPACE, Typeface.BOLD));
        pixelPaint.setTextSize(Math.max(8f, Math.min(13f, rect.height() * 0.30f)));
        pixelPaint.setColor(pressed ? CYAN : TEXT);
        pixelPaint.setTextAlign(Paint.Align.CENTER);
        Paint.FontMetrics metrics = pixelPaint.getFontMetrics();
        float baseline = rect.centerY() - (metrics.ascent + metrics.descent) / 2f;
        canvas.drawText(command.label, rect.centerX(), baseline, pixelPaint);
        pixelPaint.setTypeface(Typeface.MONOSPACE);
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                pressedIndex = hitButton(event.getX(), event.getY());
                if (pressedIndex < 0 && event.getY() < getHeight() * 0.18f) {
                    pressedIndex = -2;
                }
                invalidate();
                return true;
            case MotionEvent.ACTION_UP:
                int released = hitButton(event.getX(), event.getY());
                int previous = pressedIndex;
                pressedIndex = -1;
                invalidate();
                if (previous == -2 && event.getY() < getHeight() * 0.18f) {
                    if (listener != null) {
                        listener.onConnectRequested();
                    }
                } else if (previous >= 0 && previous == released && listener != null) {
                    listener.onCommand(COMMANDS[released]);
                }
                return true;
            case MotionEvent.ACTION_CANCEL:
                pressedIndex = -1;
                invalidate();
                return true;
            default:
                return true;
        }
    }

    private int hitButton(float x, float y) {
        for (int index = 0; index < buttonRects.length; index++) {
            if (buttonRects[index].contains(x, y)) {
                return index;
            }
        }
        return -1;
    }
}
