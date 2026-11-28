import type { IncomingMessage, ServerResponse } from 'node:http';
import { originAllowed } from './reports';

export interface HealthHttpDeps {
    /** What the server says about itself right now. */
    health: () => object;
    allowedOrigins: readonly string[];
}

/**
 * `GET /health`, for uptime checks, the deploy, and the game page waiting out a server restart (client/src/restart.ts).
 * Anyone may ask. A browser page on another host may only read the answer if its origin is allowed: the header is
 * sent for such an origin only, never as a wildcard (as for `GET /rooms`).
 * Returns true if the request was for this route.
 */
export function handleHealthRequest(req: IncomingMessage, res: ServerResponse, deps: HealthHttpDeps): boolean {
    if (req.method !== 'GET' || req.url !== '/health') return false;
    const origin = req.headers.origin;
    if (origin && originAllowed(origin, deps.allowedOrigins)) {
        res.setHeader('access-control-allow-origin', origin);
        res.setHeader('vary', 'origin');
    }
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify(deps.health()));
    return true;
}
