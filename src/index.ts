import { DurableObject, WorkerEntrypoint } from "cloudflare:workers";

// Hosts the Django app is allowed to call from inside the container.
// Everything else is blocked: the container has no general internet access.
const ALLOWED_HOSTS = [
  "api.heigit.org", // OpenRouteService routing
  "nominatim.openstreetmap.org", // place-name search and autocomplete
  "geocoding.geo.census.gov", // Census batch geocoder (station loading)
];

/**
 * Handles outbound requests from the container for the allowed hosts. It runs in
 * the Workers runtime, so the request leaves Cloudflare's network, not the container's.
 */
export class OutboundHandler extends WorkerEntrypoint<Env> {
  /**
   * Forward one outbound request from the container after checking its host.
   * @param request - the request the container tried to send.
   */
  async fetch(request: Request): Promise<Response> {
    const host = new URL(request.url).hostname;
    if (!ALLOWED_HOSTS.includes(host)) {
      return new Response(`Outbound host not allowed: ${host}`, { status: 403 });
    }
    return fetch(request);
  }
}

const APP_PORT = 8080;
const READY_PATH = "/api/openapi.json";

// One Durable Object owns one container instance. It starts the container on
// first use, waits until Django answers, then forwards every request to it.
/**
 * Durable Object that owns one Django container. It starts the container on first use and forwards requests to it.
 */
export class DriveRouteContainer extends DurableObject<Env> {
  private starting: Promise<void> | null = null;
  // True only after the app has answered on its readiness path. A running
  // container that has not answered yet must not receive traffic.
  private ready = false;

  /**
   * Make sure the container is running and has answered its readiness check before a request is forwarded.
   * Concurrent callers share one startup. A running container that has not yet answered is not treated as ready.
   */
  private async ensureRunning(): Promise<void> {
    const container = this.ctx.container;
    if (!container) throw new Error("No container is configured");

    // Concurrent requests share the same startup promise.
    if (this.starting) return this.starting;
    if (this.ready && container.running) return;

    this.ready = false;
    this.starting = this.start()
      .then(() => {
        this.ready = true;
      })
      .finally(() => {
        this.starting = null;
      });
    return this.starting;
  }

  /**
   * Start the container with its secrets and environment, then poll the readiness path until Django answers.
   * Throws if the app is not ready after about 30 seconds (150 attempts, 200 ms apart).
   */
  private async start(): Promise<void> {
    const container = this.ctx.container!;
    // start() throws on a running container, e.g. after an earlier failed readiness check.
    if (!container.running) {
      // Outbound traffic is intercepted per host and sent through OutboundHandler.
      // Intercepts last only until the container stops, so register them on every start.
      const handler = this.ctx.exports.OutboundHandler;
      for (const host of ALLOWED_HOSTS) {
        await container.interceptOutboundHttps(host, handler);
        await container.interceptOutboundHttp(host, handler);
      }
      container.start({
        image: container.images.base,
        // Routing and place search call OpenRouteService, Nominatim and the Census API,
        // all through OutboundHandler (see ALLOWED_HOSTS).
        enableInternet: false,
        instance: "standard-1",
        env: {
          ORS_API_KEY: this.env.ORS_API_KEY,
          DJANGO_SECRET_KEY: this.env.DJANGO_SECRET_KEY,
          DJANGO_DEBUG: "0",
          DJANGO_ALLOWED_HOSTS: "*",
        },
      });
    }

    // Start returns before the app is listening, so poll the readiness path.
    const port = container.getTcpPort(APP_PORT);
    let lastError: unknown;
    for (let attempt = 0; attempt < 150; attempt++) {
      try {
        const res = await port.fetch(`http://container${READY_PATH}`, {
          signal: AbortSignal.timeout(1000),
        });
        await res.body?.cancel();
        if (res.ok) {
          container.setInactivityTimeout(10 * 60 * 1000);
          return;
        }
        lastError = new Error(`readiness returned ${res.status}`);
      } catch (err) {
        lastError = err;
      }
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
    throw new Error("Container did not become ready", { cause: lastError });
  }

  /**
   * Handle a request for this Durable Object: start the container if needed, then forward the request to it.
   * @param request - the incoming request from the Worker.
   */
  async fetch(request: Request): Promise<Response> {
    await this.ensureRunning();
    // Containers accept plain HTTP only ("HTTPS is not currently supported" otherwise).
    // The public request is HTTPS, so rewrite it to http://container and drop the
    // Host header, which would name the public hostname.
    const url = new URL(request.url);
    url.protocol = "http:";
    url.host = "container";
    const forwarded = new Request(url, request);
    forwarded.headers.delete("host");
    return this.ctx.container!.getTcpPort(APP_PORT).fetch(forwarded);
  }
}

/**
 * Worker entry point. Every request goes to one DriveRouteContainer Durable Object (named "default"),
 * which owns the single container instance.
 */
export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const id = env.DRIVE_ROUTE.idFromName("default");
    return env.DRIVE_ROUTE.get(id).fetch(request);
  },
} satisfies ExportedHandler<Env>;
