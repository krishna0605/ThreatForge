// The backend on Railway: one service that answers requests and runs the scans, and a small Redis.
// How to use this file, and how to go back to Render: docs/railway.md
import { defineRailway, github, project, redis, service, volume } from "railway/iac";

const SINGAPORE = "asia-southeast1-eqsg3a"; // the closest region to the database in Mumbai
const WEBSITE = "https://threat-forge.vercel.app";

export default defineRailway((ctx) => {
  const queue = redis("redis", { region: SINGAPORE, volume: { region: SINGAPORE } });

  // Uploads wait here until they are scanned, so a restart or a new version never loses one.
  const uploads = volume("uploads", { region: SINGAPORE, sizeMB: 5000 });

  const backend = service("backend", {
    source: github("krishna0605/ThreatForge", {
      branch: "main",
      rootDirectory: "backend",
      checkSuites: true, // a new version waits until the checks on GitHub are green
    }),
    build: {
      builder: "DOCKERFILE",
      dockerfilePath: "Dockerfile",
      watchPatterns: ["/backend/**"], // a change of the website does not restart the backend
    },
    replicas: { [SINGAPORE]: 1 },
    healthcheck: "/api/health/live",
    healthcheckTimeout: 120,
    volumeMounts: { "/data": uploads },
    deploy: {
      restartPolicyType: "ALWAYS",
      drainingSeconds: 30, // open requests may finish before the old version stops
      // Railway bills what is used. These limits only stop a mistake from becoming expensive.
      limitOverride: { containers: { cpu: 1, memoryBytes: 512 * 1024 * 1024 } },
    },
    env: {
      FLASK_CONFIG: "production",
      WEB_CONCURRENCY: "1",
      UPLOAD_FOLDER: "/data/uploads",
      RAILWAY_RUN_UID: "0", // only to hand /data over, then start.sh gives these rights up
      CORS_ORIGINS: WEBSITE,
      FRONTEND_URL: WEBSITE,
      REDIS_URL: queue.env.REDIS_URL,
      // Entered once by hand as shared variables of the project, never written down here.
      SECRET_KEY: ctx.shared.SECRET_KEY,
      JWT_SECRET_KEY: ctx.shared.JWT_SECRET_KEY,
      ENCRYPTION_KEY: ctx.shared.ENCRYPTION_KEY,
      SUPABASE_URL: ctx.shared.SUPABASE_URL,
      SUPABASE_SERVICE_KEY: ctx.shared.SUPABASE_SERVICE_KEY,
      ML_SERVICE_URL: ctx.shared.ML_SERVICE_URL,
      ML_API_KEY: ctx.shared.ML_API_KEY,
    },
  });

  return project("threatforge", {
    // Optional settings such as the email key can be added in the dashboard and stay untouched.
    variables: { ignore: ["backend/RESEND_*", "backend/VAPID_*", "backend/SENTRY_DSN"] },
    resources: [backend, queue, uploads],
  });
});
