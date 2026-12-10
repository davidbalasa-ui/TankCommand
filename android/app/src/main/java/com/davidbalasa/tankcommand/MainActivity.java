package com.davidbalasa.tankcommand;

import android.os.Bundle;
import android.view.Window;

import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // The app's own plugin (Google Play Games sign-in and cloud saves).
        registerPlugin(PlayGamesPlugin.class);
        super.onCreate(savedInstanceState);
        hideSystemBars();
    }

    @Override
    public void onResume() {
        super.onResume();
        hideSystemBars();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        // Android brings the bars back after a dialog, the notification shade or the app switcher.
        if (hasFocus) {
            hideSystemBars();
        }
    }

    /**
     * Full screen: status and navigation bars hidden; a swipe from the edge shows them for a moment
     * over the game, then they hide again. Insets (a camera cutout) are left to Capacitor's
     * SystemBars handling, and the page keeps its controls inside env(safe-area-inset-*).
     */
    private void hideSystemBars() {
        Window window = getWindow();
        WindowInsetsControllerCompat controller = WindowCompat.getInsetsController(window, window.getDecorView());
        controller.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        controller.hide(WindowInsetsCompat.Type.systemBars());
    }
}
