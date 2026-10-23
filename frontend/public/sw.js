// Shows messages about finished scans, also when no page is open.
self.addEventListener('push', (event) => {
  let message = {};
  try {
    message = event.data.json();
  } catch {
    // Browsers insist that something is shown, so an unreadable message still gets a title.
  }
  event.waitUntil(
    self.registration.showNotification(message.title || 'ThreatForge', {
      body: message.body || 'There is something new in your workspace.',
      icon: '/icon-192.png',
      data: { url: message.url || '/dashboard' },
    }),
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const address = new URL(event.notification.data.url, self.location.origin);
  if (address.origin !== self.location.origin) return;
  event.waitUntil(
    self.clients.matchAll({ type: 'window' }).then(async (pages) => {
      const page = pages.find((candidate) => new URL(candidate.url).pathname === address.pathname);
      return page ? page.focus() : self.clients.openWindow(address.href);
    }),
  );
});
