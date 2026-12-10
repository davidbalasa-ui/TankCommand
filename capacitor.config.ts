import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.davidbalasa.tankcommand',
  appName: 'TankCommand',
  webDir: 'dist',
  android: {
    backgroundColor: '#090D16',
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 0,
    },
    // Full screen from the first frame (MainActivity keeps the bars hidden after a swipe or a
    // return from the background). The page is edge to edge and pads its controls with
    // env(safe-area-inset-*), so a camera cutout never covers a button.
    SystemBars: {
      hidden: true,
      insetsHandling: 'css',
      initialViewportFitValueHint: 'cover',
    },
  },
};

export default config;
