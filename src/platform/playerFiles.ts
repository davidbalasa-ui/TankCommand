import { Capacitor } from '@capacitor/core';
import { Directory, Encoding, Filesystem } from '@capacitor/filesystem';

/**
 * Puts a file where the player can reach it, and says where, in words.
 *
 * Web: the browser's download (it lands wherever the browser keeps downloads).
 * Android 11 and newer: the shared Documents folder, under TankCommand/, which any file manager
 * shows and no permission is needed for. Older Android (no permission to write there): the app's
 * own folder on shared storage, Android/data/<app>/files/, which a file manager or a computer can
 * still open. The WebView ignores `<a download>`, so the app never relies on it.
 */

export type PlayerFileResult = { ok: true; where: string } | { ok: false; message: string };

export interface PlayerFileDeps {
  isNative?: () => boolean;
  fs?: Pick<typeof Filesystem, 'writeFile'>;
  download?: (fileName: string, text: string) => void;
  appId?: string;
}

export const PLAYER_FOLDER = 'TankCommand';
const APP_ID = 'com.davidbalasa.tankcommand';

export function browserDownload(fileName: string, text: string): void {
  if (typeof document === 'undefined') {
    return;
  }
  const blob = new Blob([text], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = fileName;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 0);
}

function reason(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export async function saveFileForPlayer(fileName: string, text: string, deps: PlayerFileDeps = {}): Promise<PlayerFileResult> {
  const native = (deps.isNative ?? (() => Capacitor.isNativePlatform()))();
  if (!native) {
    try {
      (deps.download ?? browserDownload)(fileName, text);
      return { ok: true, where: `${fileName} in your downloads` };
    } catch (error) {
      return { ok: false, message: `The download did not start: ${reason(error)}` };
    }
  }
  const fs = deps.fs ?? Filesystem;
  try {
    await fs.writeFile({
      path: `${PLAYER_FOLDER}/${fileName}`,
      directory: Directory.Documents,
      data: text,
      encoding: Encoding.UTF8,
      recursive: true,
    });
    return { ok: true, where: `Documents/${PLAYER_FOLDER}/${fileName}` };
  } catch {
    // Android 10 and older need a storage permission for Documents, which the game does not ask for.
  }
  try {
    await fs.writeFile({ path: fileName, directory: Directory.External, data: text, encoding: Encoding.UTF8, recursive: true });
    return { ok: true, where: `Android/data/${deps.appId ?? APP_ID}/files/${fileName}` };
  } catch (error) {
    return { ok: false, message: `The file could not be written: ${reason(error)}` };
  }
}
