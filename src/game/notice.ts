/**
 * A short line at the top of the screen for things the player must know but that have no screen
 * of their own: a save that could not be written, a purchase that went through while away.
 * Read out by screen readers (role=status); gone after a few seconds. It never takes a tap, so it
 * cannot block a button under it.
 */

const NOTICE_MS = 5000;
let current: { node: HTMLElement; timer: number } | null = null;

export function showNotice(text: string, ms = NOTICE_MS): void {
  if (typeof document === 'undefined' || !document.body) {
    return;
  }
  if (current) {
    window.clearTimeout(current.timer);
    current.node.remove();
    current = null;
  }
  const node = document.createElement('div');
  node.className = 'app-notice';
  node.setAttribute('role', 'status');
  node.dataset.notice = 'true';
  node.textContent = text;
  Object.assign(node.style, {
    position: 'fixed',
    top: 'calc(env(safe-area-inset-top, 0px) + 10px)',
    left: '50%',
    transform: 'translateX(-50%)',
    maxWidth: 'min(90vw, 560px)',
    padding: '8px 14px',
    borderRadius: '8px',
    background: 'rgba(8, 12, 22, 0.92)',
    color: '#f2f5fa',
    font: '600 14px/1.35 system-ui, sans-serif',
    textAlign: 'center',
    zIndex: '10000',
    boxShadow: '0 4px 16px rgba(0, 0, 0, 0.45)',
    pointerEvents: 'none',
  });
  const close = (): void => {
    if (current?.node === node) {
      window.clearTimeout(current.timer);
      current = null;
    }
    node.remove();
  };
  document.body.append(node);
  current = { node, timer: window.setTimeout(close, ms) };
}
