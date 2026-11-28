/**
 * The game server restarts to install updates (after every merge to `main`), closing each socket with code 1001
 * (`shutdown()` in server/src/main.ts). Every room ends with it. This is what the client decides about that; main.ts
 * and ui.ts draw the screens: wait until the new server answers `GET /health`, reload the page (a new build may be
 * out), then say plainly that the room ended and offer a new one.
 */
import type { RoomOptions } from '@shared/room-options';
import type { JoinChoice } from './ui';

/** WebSocket "going away": what the server sends when it shuts down. */
export const RESTART_CLOSE_CODE = 1001;
/** Removed by a vote or by the room's creator. */
export const KICKED_CLOSE_CODE = 4001;
/** sessionStorage key: the room to offer once the page has reloaded after a restart. */
export const RESTART_KEY = 'sb-restarted';

export type CloseAction = 'removed' | 'restart' | 'reconnect' | 'lost';

/** What to do when an established connection ends. `triedReconnect`: the one automatic reconnect is used up. */
export function closeAction(code: number, triedReconnect: boolean): CloseAction {
    if (code === KICKED_CLOSE_CODE) return 'removed';
    if (code === RESTART_CLOSE_CODE) return 'restart';
    return triedReconnect ? 'lost' : 'reconnect';
}

// ---- is the new server up? -------------------------------------------------------------------------------------

/** `down`: no usable answer yet. `ready`: it answers. `update`: it answers, speaking another protocol than this page. */
export type HealthVerdict = 'down' | 'ready' | 'update';

/** The health address of the game server, derived from its WebSocket address. */
export function healthUrl(serverBase: string): string {
    return `${serverBase.replace(/^ws(s?):/, 'http$1:').replace(/\/+$/, '')}/health`;
}

/** Reads a `/health` body. */
export function readHealth(body: unknown, protocol: number): HealthVerdict {
    if (typeof body !== 'object' || body === null) return 'down';
    const b = body as { ok?: unknown; protocol?: unknown };
    if (b.ok !== true) return 'down';
    return typeof b.protocol === 'number' && b.protocol !== protocol ? 'update' : 'ready';
}

/**
 * One health request. Anything but a good answer is `down`: refused, the proxy's 502, a page that is not JSON, or no
 * answer within `timeoutMs`. The browser also refuses the answer unless the server allows this page's origin
 * (server/src/health-http.ts).
 */
export async function checkHealth(url: string, protocol: number, timeoutMs = 5000,
    fetchFn: typeof fetch = (input, init) => fetch(input, init)): Promise<HealthVerdict> {
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), timeoutMs);
    try {
        const r = await fetchFn(url, { cache: 'no-store', signal: abort.signal });
        return r.ok ? readHealth(await r.json(), protocol) : 'down';
    } catch {
        return 'down';
    } finally {
        clearTimeout(timer);
    }
}

export interface WaitTiming {
    /** Before the first request: long enough for the old server to be gone (it exits within 2 s of closing us). */
    firstMs: number;
    /** Between a failed request and the next. */
    everyMs: number;
    /** After this long without an answer, stop and ask the player. */
    limitMs: number;
}

export const RESTART_WAIT: Readonly<WaitTiming> = { firstMs: 3000, everyMs: 2000, limitMs: 180_000 };

export interface Clock {
    now(): number;
    sleep(ms: number): Promise<void>;
}

export type WaitOutcome = 'ready' | 'update' | 'timeout' | 'cancelled';

/**
 * Polls until the server answers or `limitMs` has passed. It always asks once more after the last wait, so a page whose
 * timers a hidden tab slowed down still finds a server that is already back.
 */
export async function waitForServer(check: () => Promise<HealthVerdict>, clock: Clock, timing: Readonly<WaitTiming>,
    cancelled: () => boolean): Promise<WaitOutcome> {
    const started = clock.now();
    await clock.sleep(timing.firstMs);
    while (!cancelled()) {
        const verdict = await check();
        if (cancelled()) break;
        if (verdict !== 'down') return verdict;
        if (clock.now() - started >= timing.limitMs) return 'timeout';
        await clock.sleep(timing.everyMs);
    }
    return 'cancelled';
}

/** What the wait needs from the page. Every `back` leaves for the menu and ends the wait. */
export interface RestartPage {
    check(): Promise<HealthVerdict>;
    clock: Clock;
    showWaiting(back: () => void): void;
    showTimedOut(keepWaiting: () => void, back: () => void): void;
    /** The "Game update required" screen with its Reload button. */
    showUpdateRequired(): void;
    /** Keeps the room to offer across the reload. */
    remember(): void;
    reload(): void;
    toMenu(): void;
}

/** The whole wait, from the closed socket to the reload (or the update screen, or the player leaving). */
export async function waitOutRestart(page: RestartPage, timing: Readonly<WaitTiming> = RESTART_WAIT): Promise<void> {
    let left = false;
    const back = (): void => { left = true; page.toMenu(); };
    for (let wait = timing; ; wait = { ...timing, firstMs: 0 }) {
        page.showWaiting(back);
        const outcome = await waitForServer(() => page.check(), page.clock, wait, () => left);
        if (outcome === 'cancelled') return;
        if (outcome === 'timeout') {
            await new Promise<void>(resolve => page.showTimedOut(resolve, back));
            continue;
        }
        page.remember();
        if (outcome === 'update') page.showUpdateRequired();
        else page.reload();
        return;
    }
}

// ---- after the reload ------------------------------------------------------------------------------------------

/**
 * The join that replaces the room that ended: the same code, map and options, with no `intent`, so the server creates
 * it for whoever arrives first and puts the others in it. Friends who press the button end up together again.
 */
export function restartChoice(previous: JoinChoice, room: string, map: string, options: RoomOptions): JoinChoice {
    const choice: JoinChoice = { name: previous.name, room, map, options: { ...options }, quick: false };
    if (previous.practice) choice.practice = previous.practice;
    return choice;
}

/** The stored room, or null when there is none or it is not one this page wrote. */
export function parseRestartChoice(text: string | null): JoinChoice | null {
    if (!text) return null;
    try {
        const c = JSON.parse(text) as Partial<JoinChoice> | null;
        return c && typeof c.name === 'string' && typeof c.room === 'string' && typeof c.map === 'string' ? c as JoinChoice : null;
    } catch {
        return null;
    }
}

/** The screen after the reload: what happened, and what the main button does. */
export function roomEndedScreen(choice: JoinChoice): { title: string; message: string; button: string } {
    const title = 'The server was updated';
    if (choice.practice) {
        return { title, message: 'Your practice range ended when the game server restarted.', button: 'Start a new practice range' };
    }
    return {
        title,
        message: `Your room (${choice.room}) ended when the game server restarted, and its score is gone. You can create a new room with the same code and settings. Friends from your old room who do the same will join you in it.`,
        button: 'Create a new room'
    };
}
