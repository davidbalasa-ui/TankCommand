import type { ScreenContext } from './router';
import { button } from './controls';
import { DEFAULT_SETTINGS, type SettingsState } from '../platform/settings';
import { openPrivacyPolicy } from '../platform/links';
import { EDITION_LABELS, currentEdition, setEdition } from '../assets/edition';

/** A phone or tablet without a mouse: edge scrolling and key bindings mean nothing there. */
function touchOnly(): boolean {
  try {
    return window.matchMedia('(pointer: coarse)').matches && !window.matchMedia('(any-pointer: fine)').matches;
  } catch {
    return false;
  }
}

/**
 * Settings is laid out for a 915x412 landscape phone: five sliders in a left
 * column and the toggles in a two-column grid on the right, with the action row
 * (export/import/rebind/back) underneath. As a single column the screen is over
 * 900 px tall, and because `touch-action: none` is set on <html> for TCH-04 the
 * player cannot scroll a touch screen to reach a control below the fold. On a
 * touch-only device the desktop items (edge scroll, key rebinding) are left out.
 */
export function mountSettings(root: HTMLElement, ctx: ScreenContext): () => void {
  const api = ctx.api;
  const desktop = !touchOnly();
  const form = document.createElement('div');
  form.className = 'settings-form';
  const status = document.createElement('p');
  status.className = 'settings-status';
  status.dataset.settingsStatus = 'true';

  const grid = document.createElement('div');
  grid.className = 'settings-grid';
  const sliders = document.createElement('div');
  sliders.className = 'settings-sliders';
  const toggles = document.createElement('div');
  toggles.className = 'settings-toggles';
  const actions = document.createElement('div');
  actions.className = 'settings-actions';
  grid.append(sliders, toggles);
  form.append(status, grid, actions);
  root.append(form);

  const current = (): Readonly<SettingsState> => api?.settings() ?? DEFAULT_SETTINGS;

  const addRange = (
    key: 'masterVolume' | 'musicVolume' | 'effectsVolume' | 'edgeScrollSpeed' | 'cameraSensitivity',
    label: string,
    min: number,
    max: number,
    step: number,
    format: (value: number) => string,
  ): void => {
    const row = document.createElement('label');
    row.className = 'setting-row';
    const text = document.createElement('span');
    const value = document.createElement('span');
    value.className = 'setting-value';
    const input = document.createElement('input');
    input.type = 'range';
    input.min = String(min);
    input.max = String(max);
    input.step = String(step);
    input.value = String(current()[key]);
    input.dataset.setting = key;
    text.textContent = label;
    value.textContent = format(current()[key]);
    input.addEventListener('input', () => {
      const next = Number(input.value);
      api?.setSetting(key, next);
      value.textContent = format(next);
    });
    row.append(text, input, value);
    sliders.append(row);
  };

  addRange('masterVolume', 'Master volume', 0, 1, 0.05, (v) => `${Math.round(v * 100)}%`);
  addRange('musicVolume', 'Music volume', 0, 1, 0.05, (v) => `${Math.round(v * 100)}%`);
  addRange('effectsVolume', 'Effects volume', 0, 1, 0.05, (v) => `${Math.round(v * 100)}%`);
  if (desktop) {
    addRange('edgeScrollSpeed', 'Edge-scroll speed', 0.2, 3, 0.1, (v) => `${v.toFixed(1)}×`);
  }
  addRange('cameraSensitivity', 'Sensitivity', 0.2, 3, 0.1, (v) => `${v.toFixed(1)}×`);

  const quality = button('settings', 'graphicsQuality', 'Graphics: auto', () => {
    const order: SettingsState['graphicsQuality'][] = ['auto', 'low', 'medium', 'high'];
    const index = order.indexOf(current().graphicsQuality);
    const next = order[(index + 1) % order.length] ?? 'auto';
    api?.setSetting('graphicsQuality', next);
    refreshLabels();
  });
  const health = button('settings', 'healthBars', 'Health bars: damaged', () => {
    const next = current().healthBars === 'damaged' ? 'always' : 'damaged';
    api?.setSetting('healthBars', next);
    refreshLabels();
  });
  const edgeScroll = button('settings', 'edgeScroll', 'Edge scroll: on', () => {
    api?.setSetting('edgeScroll', !current().edgeScroll);
    refreshLabels();
  });
  const textSize = button('settings', 'textSize', 'Text size: normal', () => {
    const next = current().textSize === 'normal' ? 'large' : 'normal';
    api?.setSetting('textSize', next);
    refreshLabels();
  });
  const colourBlind = button('settings', 'colourBlind', 'Colour-blind: off', () => {
    api?.setSetting('colourBlind', !current().colourBlind);
    refreshLabels();
  });
  const haptics = button('settings', 'haptics', 'Haptics: on', () => {
    api?.setSetting('haptics', !current().haptics);
    refreshLabels();
  });
  const leftHanded = button('settings', 'leftHanded', 'Layout: right', () => {
    api?.setSetting('leftHanded', !current().leftHanded);
    refreshLabels();
  });
  // Fog is a skirmish option: campaign missions are always played under fog.
  const fog = button('settings', 'fog', 'Skirmish fog: on', () => {
    ctx.setFogOn?.(!(ctx.isFogOn?.() ?? true));
    refreshLabels();
  });
  const fps = button('settings', 'showFps', 'Show FPS: off', () => {
    api?.setSetting('showFps', !current().showFps);
    refreshLabels();
  });
  // Classic or Fun art: the game restarts in the other one, so not in the middle of a match.
  const edition = button('settings', 'edition', `Edition: ${EDITION_LABELS[currentEdition()]}`, () => {
    if (ctx.inMatch?.()) {
      status.textContent = 'Finish or quit the match to change the edition.';
      return;
    }
    status.textContent = 'Restarting…';
    if (!setEdition(currentEdition() === 'fun' ? 'classic' : 'fun')) {
      status.textContent = 'The edition could not be saved on this device.';
    }
  });
  toggles.append(quality, health, ...(desktop ? [edgeScroll] : []), textSize, colourBlind, haptics, leftHanded, fog, fps, edition);

  let listeningFor: 'move' | null = null;
  const rebind = button('settings', 'rebind', 'Rebind keys', () => {
    listeningFor = 'move';
    rebind.textContent = 'Press a key…';
  });
  const keyHandler = (event: KeyboardEvent): void => {
    if (!listeningFor) {
      return;
    }
    event.preventDefault();
    api?.setSetting('keyBindings', {
      ...current().keyBindings,
      [listeningFor]: event.key,
    });
    listeningFor = null;
    refreshLabels();
  };
  window.addEventListener('keydown', keyHandler);

  const exportButton = button('settings', 'export', 'Export save', () => {
    void (async () => {
      if (!api) {
        status.textContent = "Saving isn't available in this browser.";
        return;
      }
      try {
        // Says where the file went (Documents/TankCommand on a phone), or why there was nothing to export.
        status.textContent = (await api.exportSaveFile()).message;
      } catch {
        status.textContent = "Couldn't export the save.";
      }
    })();
  });

  // A 1x1 transparent input, not `display:none`: Chromium will not open a file
  // chooser from a display-none input on every platform, and the import test
  // drives the real chooser event.
  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.accept = 'application/json,.json';
  fileInput.className = 'hidden-file-input';
  fileInput.dataset.control = 'settings.importFile';
  const importButton = button('settings', 'import', 'Import save', () => {
    fileInput.click();
  });
  fileInput.addEventListener('change', () => {
    const file = fileInput.files?.[0];
    if (!file || !api) {
      return;
    }
    void file
      .text()
      .then(async (text) => {
        const result = await api.importSave(text);
        status.textContent = result.message;
      })
      .catch(() => {
        status.textContent = "That file couldn't be read.";
      });
  });

  // Restore purchases: asks Google Play again for the full game unlock (a new phone, a reinstall).
  let restoring = false;
  const restorePurchases = button('settings', 'restorePurchases', 'Restore purchases', () => {
    const purchases = ctx.purchases;
    if (!purchases) {
      status.textContent = "Buying isn't available here. Use the Android app.";
      return;
    }
    if (restoring) {
      return;
    }
    restoring = true;
    restorePurchases.disabled = true;
    status.textContent = 'Checking Google Play…';
    void purchases
      .restore()
      .then((result) => {
        status.textContent = result.message;
      })
      .finally(() => {
        restoring = false;
        restorePurchases.disabled = false;
      });
  });

  // Cloud save (Play build only): optional Google Play Games sign-in; progress then follows the
  // player to another phone. Left out on the web and when Play Games is not set up.
  const cloud = ctx.cloudSave;
  const cloudButton = cloud?.available()
    ? button('settings', 'cloudSave', 'Cloud save: sign in', () => {
        if (!cloud) {
          return;
        }
        const state = cloud.state();
        if (state === 'signingIn' || state === 'syncing') {
          return;
        }
        status.textContent = state === 'signedOut' ? 'Signing in to Google Play Games…' : 'Syncing with the cloud…';
        void (state === 'signedOut' ? cloud.signIn() : cloud.syncNow()).then(() => {
          const after = cloud.state();
          status.textContent =
            after === 'synced'
              ? 'Progress is saved to your Google Play Games account.'
              : after === 'offline'
                ? 'Could not reach the cloud. Progress is still saved on this phone.'
                : after === 'signedOut'
                  ? 'Not signed in. Progress is saved on this phone only.'
                  : '';
        });
      })
    : null;
  const refreshCloud = (): void => {
    if (!cloud || !cloudButton) {
      return;
    }
    const state = cloud.state();
    const name = cloud.playerName();
    cloudButton.textContent =
      state === 'signedOut'
        ? 'Cloud save: sign in'
        : state === 'signingIn'
          ? 'Cloud save: signing in…'
          : state === 'syncing'
            ? 'Cloud save: syncing…'
            : state === 'offline'
              ? 'Cloud save: retry'
              : name
                ? `Cloud save: on (${name})`
                : 'Cloud save: on';
    cloudButton.disabled = state === 'signingIn' || state === 'syncing';
  };
  const unsubscribeCloud = cloudButton ? cloud?.subscribe(refreshCloud) : undefined;
  refreshCloud();

  const privacy = button('settings', 'privacy', 'Privacy', () => {
    openPrivacyPolicy();
  });

  const back = button('settings', 'back', 'Back', () => {
    ctx.router.back();
  });

  actions.append(
    ...(desktop ? [rebind] : []),
    exportButton,
    importButton,
    restorePurchases,
    ...(cloudButton ? [cloudButton] : []),
    privacy,
    back,
    fileInput,
  );

  function refreshLabels(): void {
    const values = current();
    quality.textContent = `Graphics: ${values.graphicsQuality}`;
    health.textContent = `Health bars: ${values.healthBars}`;
    edgeScroll.textContent = `Edge scroll: ${values.edgeScroll ? 'on' : 'off'}`;
    fps.textContent = `Show FPS: ${values.showFps ? 'on' : 'off'}`;
    textSize.textContent = `Text size: ${values.textSize}`;
    colourBlind.textContent = `Colour-blind: ${values.colourBlind ? 'on' : 'off'}`;
    haptics.textContent = `Haptics: ${values.haptics ? 'on' : 'off'}`;
    leftHanded.textContent = `Layout: ${values.leftHanded ? 'left' : 'right'}`;
    fog.textContent = `Skirmish fog: ${ctx.isFogOn?.() === false ? 'off' : 'on'}`;
    const move = values.keyBindings['move'];
    rebind.textContent = move ? `Rebind keys (${move})` : 'Rebind keys';
  }
  refreshLabels();

  return () => {
    window.removeEventListener('keydown', keyHandler);
    unsubscribeCloud?.();
  };
}
