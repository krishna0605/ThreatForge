/** Messages that the browser shows, even when no page is open. */
import { addBrowser, removeBrowser } from './account';

export const canPush = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;

/** Asks for permission and signs this browser up. Resolves to null when the person says no. */
export async function turnOnPush(key: string) {
  if ((await Notification.requestPermission()) !== 'granted') return null;
  await navigator.serviceWorker.register('/sw.js');
  const { pushManager } = await navigator.serviceWorker.ready;
  // A subscription made with an earlier key of the server does not work any more.
  await (await pushManager.getSubscription())?.unsubscribe();
  const subscription = await pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  return addBrowser(subscription.toJSON());
}

export async function turnOffPush() {
  const settings = await removeBrowser();
  const registration = await navigator.serviceWorker?.getRegistration();
  await (await registration?.pushManager.getSubscription())?.unsubscribe();
  return settings;
}
