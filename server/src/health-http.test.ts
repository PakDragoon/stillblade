import { createServer, request, type IncomingHttpHeaders, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import { handleHealthRequest } from './health-http';

let server: Server | undefined;
afterEach(() => { server?.close(); server = undefined; });

/** One request against a server that serves only the health route. */
async function ask(path: string, allowedOrigins: string[], origin?: string, method = 'GET'):
    Promise<{ status: number; headers: IncomingHttpHeaders; body: string }> {
    server = createServer((req, res) => {
        if (!handleHealthRequest(req, res, { health: () => ({ ok: true, protocol: 7 }), allowedOrigins })) res.writeHead(404).end();
    });
    await new Promise<void>(resolve => server!.listen(0, '127.0.0.1', resolve));
    const { port } = server.address() as AddressInfo;
    return new Promise((resolve, reject) => {
        const req = request({ host: '127.0.0.1', port, path, method, headers: origin ? { origin } : {} }, res => {
            let body = '';
            res.on('data', c => { body += c; });
            res.on('end', () => resolve({ status: res.statusCode!, headers: res.headers, body }));
        });
        req.on('error', reject);
        req.end();
    });
}

const GAME = 'https://game.example.com';

describe('GET /health', () => {
    it('answers an uptime check, which sends no origin', async () => {
        const r = await ask('/health', [GAME]);
        expect(r.status).toBe(200);
        expect(JSON.parse(r.body)).toEqual({ ok: true, protocol: 7 });
        expect(r.headers['cache-control']).toBe('no-store');
        expect(r.headers['access-control-allow-origin']).toBeUndefined();
    });

    it('lets the game page on another host read it', async () => {
        const r = await ask('/health', [GAME], GAME);
        expect(r.headers['access-control-allow-origin']).toBe(GAME);
        expect(r.headers.vary).toBe('origin');
    });

    it('sends no cross-origin header to a page that is not allowed', async () => {
        const r = await ask('/health', [GAME], 'https://elsewhere.example.com');
        expect(r.status).toBe(200);
        expect(r.headers['access-control-allow-origin']).toBeUndefined();
    });

    it('echoes any origin in development, where no list is set', async () => {
        const r = await ask('/health', [], 'http://localhost:5173');
        expect(r.headers['access-control-allow-origin']).toBe('http://localhost:5173');
    });

    it('leaves other paths and methods alone', async () => {
        expect((await ask('/healthz', [])).status).toBe(404);
        server!.close();
        expect((await ask('/health', [], undefined, 'POST')).status).toBe(404);
    });
});
