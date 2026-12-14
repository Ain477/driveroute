/**
 * Cloudflare project configuration for the fuel route API, read by the `cf` CLI.
 *
 * It declares the Worker, the `FuelRouter` Durable Object that owns the
 * Django container, the container image (built from `./Dockerfile`), and the
 * two secrets the app needs at runtime. Replaces the former `wrangler.jsonc`.
 *
 * Commands: `cf dev`, `cf build`, `cf deploy --dry-run`, `cf deploy`.
 */
import { bindings, defineConfig, defineContainer, exports } from "cf/config";
import * as entrypoint from "./src/index.ts" with { type: "cf-worker" };

/**
 * The Django app container. Its scheduling policy is `durable-object`, so
 * `src/index.ts` picks the image (`images.base`) and instance size at start time.
 */
const fuelRouter = defineContainer({
  name: "fuel-route",
  schedulingPolicy: "durable-object",
  images: {
    base: { dockerfile: "./Dockerfile" },
  },
});

export default defineConfig({
  worker: {
    name: "fuel-route",
    entrypoint,
    // Set this to today's date when the project is created or updated.
    compatibilityDate: "2026-11-09",
    observability: { logs: { enabled: true } },
    exports: {
      // SQLite-backed Durable Object that owns the single container instance.
      FuelRouter: exports.durableObject({ storage: "sqlite", container: fuelRouter }),
      // Handles the container's outbound requests for the allowed hosts (see src/index.ts).
      OutboundHandler: exports.worker(),
    },
    env: {
      // Binding to the FuelRouter Durable Object, used by src/index.ts (env.FUEL_ROUTER).
      FUEL_ROUTER: bindings.durableObject({ worker: "fuel-route", exportName: "FuelRouter" }),
      // Set with `cf secret put` or via `--secrets-file`; read by src/index.ts.
      ORS_API_KEY: bindings.secret(),
      DJANGO_SECRET_KEY: bindings.secret(),
    },
  },
  containers: [fuelRouter],
});
