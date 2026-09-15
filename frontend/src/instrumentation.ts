export async function register() {
  // The tracing SDK is large and exports over the network, so it is loaded
  // only where a collector is configured (docker-compose), never on Vercel.
  if (process.env.NEXT_RUNTIME === 'nodejs' && process.env.OTEL_EXPORTER_OTLP_ENDPOINT) {
    await import('./instrumentation.node');
  }
}
