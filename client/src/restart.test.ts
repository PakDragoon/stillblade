import { describe, expect, it, vi } from 'vitest';
import { PROTOCOL_VERSION } from '@shared/protocol';
import { DEFAULT_ROOM_OPTIONS, parseRoomOptions, roomOptionsQuery } from '@shared/room-options';
import {
    RESTART_WAIT, checkHealth, closeAction, healthUrl, parseRestartChoice, readHealth, restartChoice, roomEndedScreen,
    waitForServer, waitOutRestart, type Clock, type HealthVerdict, type RestartPage
} from './restart';

/** A clock that only moves when something sleeps. */
function fakeClock(): Clock & { time: number; slept: number[] } {
    const c = {
        time: 0, slept: [] as number[],
        now: () => c.time,
        sleep: async (ms: number) => { c.slept.push(ms); c.time += ms; }
    };
    return c;
}

/** Answers from a list; `down` once it runs out. */
const answers = (...list: HealthVerdict[]): (() => Promise<HealthVerdict>) => async () => list.shift() ?? 'down';

describe('a closed connection', () => {
    it('waits out a server restart whether or not the automatic reconnect was used', () => {
        expect(closeAction(1001, false)).toBe('restart');
        expect(closeAction(1001, true)).toBe('restart');
    });

    it('keeps the kick and the other disconnects as they were', () => {
        expect(closeAction(4001, false)).toBe('removed');
        expect(closeAction(4001, true)).toBe('removed');
        for (const code of [1000, 1006, 1008, 1011, 1012, 1013]) {
            expect(closeAction(code, false)).toBe('reconnect');
            expect(closeAction(code, true)).toBe('lost');
        }
    });
});

describe('reading /health', () => {
    it('derives the address from the socket address', () => {
        expect(healthUrl('wss://play.example.com')).toBe('https://play.example.com/health');
        expect(healthUrl('ws://localhost:8080/')).toBe('http://localhost:8080/health');
    });

    it('is ready only on a good answer, and says when the protocol differs', () => {
        expect(readHealth({ ok: true, protocol: PROTOCOL_VERSION }, PROTOCOL_VERSION)).toBe('ready');
        expect(readHealth({ ok: true }, PROTOCOL_VERSION)).toBe('ready');
        expect(readHealth({ ok: true, protocol: PROTOCOL_VERSION + 1 }, PROTOCOL_VERSION)).toBe('update');
        expect(readHealth({ ok: true, protocol: PROTOCOL_VERSION - 1 }, PROTOCOL_VERSION)).toBe('update');
        for (const body of [null, 'ok', 7, {}, { ok: false, protocol: PROTOCOL_VERSION }]) expect(readHealth(body, PROTOCOL_VERSION)).toBe('down');
    });

    const respond = (status: number, body: string): typeof fetch => async () => new Response(body, { status });

    it('treats a refused request, a proxy error and a page that is not JSON as down', async () => {
        const good = JSON.stringify({ ok: true, protocol: 3 });
        await expect(checkHealth('http://x/health', 3, 100, respond(200, good))).resolves.toBe('ready');
        await expect(checkHealth('http://x/health', 3, 100, respond(502, good))).resolves.toBe('down');
        await expect(checkHealth('http://x/health', 3, 100, respond(200, '<html>'))).resolves.toBe('down');
        await expect(checkHealth('http://x/health', 3, 100, async () => { throw new TypeError('Failed to fetch'); })).resolves.toBe('down');
    });

    it('gives up on a request that never answers', async () => {
        const hang: typeof fetch = (_url, init) => new Promise((_resolve, reject) => {
            init!.signal!.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
        });
        await expect(checkHealth('http://x/health', 3, 5, hang)).resolves.toBe('down');
    });
});

describe('waiting for the server', () => {
    const timing = { firstMs: 3000, everyMs: 2000, limitMs: 9000 };

    it('waits before the first request, so the old server is not taken for the new one', async () => {
        const clock = fakeClock();
        const check = vi.fn(async (): Promise<HealthVerdict> => { expect(clock.time).toBe(3000); return 'ready'; });
        await expect(waitForServer(check, clock, timing, () => false)).resolves.toBe('ready');
        expect(check).toHaveBeenCalledOnce();
    });

    it('keeps asking until the server answers', async () => {
        const clock = fakeClock();
        await expect(waitForServer(answers('down', 'down', 'update'), clock, timing, () => false)).resolves.toBe('update');
        expect(clock.slept).toEqual([3000, 2000, 2000]);
    });

    it('stops at the limit', async () => {
        const clock = fakeClock();
        const check = vi.fn(answers());
        await expect(waitForServer(check, clock, timing, () => false)).resolves.toBe('timeout');
        expect(check).toHaveBeenCalledTimes(4); // at 3, 5, 7 and 9 seconds
    });

    it('still asks once when the timers ran late', async () => {
        const clock = fakeClock();
        const late: Clock = { now: clock.now, sleep: () => clock.sleep(600_000) };
        await expect(waitForServer(answers('ready'), late, timing, () => false)).resolves.toBe('ready');
    });

    it('stops when cancelled, also while a request is out', async () => {
        let cancelled = false;
        const check = async (): Promise<HealthVerdict> => { cancelled = true; return 'ready'; };
        await expect(waitForServer(check, fakeClock(), timing, () => cancelled)).resolves.toBe('cancelled');
    });

    it('is bounded at a few minutes', () => {
        expect(RESTART_WAIT.limitMs).toBeGreaterThanOrEqual(60_000);
        expect(RESTART_WAIT.limitMs).toBeLessThanOrEqual(300_000);
    });
});

describe('the page during a restart', () => {
    const timing = { firstMs: 10, everyMs: 10, limitMs: 30 };

    function page(check: () => Promise<HealthVerdict>, over: Partial<RestartPage> = {}): { page: RestartPage; log: string[] } {
        const log: string[] = [];
        return {
            log,
            page: {
                check, clock: fakeClock(),
                showWaiting: () => { log.push('waiting'); },
                showTimedOut: () => { log.push('timed out'); },
                showUpdateRequired: () => { log.push('update required'); },
                remember: () => { log.push('remember'); },
                reload: () => { log.push('reload'); },
                toMenu: () => { log.push('menu'); },
                ...over
            }
        };
    }

    it('remembers the room and reloads when the server is back', async () => {
        const p = page(answers('down', 'ready'));
        await waitOutRestart(p.page, timing);
        expect(p.log).toEqual(['waiting', 'remember', 'reload']);
    });

    it('shows the update screen instead of reloading by itself when the new server speaks another protocol', async () => {
        const p = page(answers('update'));
        await waitOutRestart(p.page, timing);
        expect(p.log).toEqual(['waiting', 'remember', 'update required']);
    });

    it('asks after the limit, and waits again if told to', async () => {
        let serverUp = false;
        const p = page(async () => (serverUp ? 'ready' : 'down'), {
            showTimedOut: keepWaiting => { p.log.push('timed out'); serverUp = true; keepWaiting(); }
        });
        await waitOutRestart(p.page, timing);
        expect(p.log).toEqual(['waiting', 'timed out', 'waiting', 'remember', 'reload']);
    });

    it('never reloads after Back to menu', async () => {
        let back = (): void => { /* set by the screen */ };
        const p = page(async () => { back(); return 'ready'; }, { showWaiting: b => { back = b; } });
        await waitOutRestart(p.page, timing);
        expect(p.log).toEqual(['menu']);
    });

    it('stays on the timed-out screen until a button is pressed', async () => {
        const check = vi.fn(answers());
        const p = page(check);
        void waitOutRestart(p.page, timing);
        await new Promise(resolve => setTimeout(resolve, 20));
        const asked = check.mock.calls.length;
        await new Promise(resolve => setTimeout(resolve, 20));
        expect(check).toHaveBeenCalledTimes(asked);
        expect(p.log).toEqual(['waiting', 'timed out']);
    });
});

describe('the room offered after the reload', () => {
    const options = { ...DEFAULT_ROOM_OPTIONS, public: true, roundsToWin: 3, suppressed: true };
    const choice = restartChoice({ name: 'Ada', room: '', map: '', quick: true }, 'quiet-heron-42', 'warehouse', options);

    it('asks for the same code, map and options, creating or joining', () => {
        expect(choice).toEqual({ name: 'Ada', room: 'quiet-heron-42', map: 'warehouse', options, quick: false });
        // No intent: the server refuses neither the first player (join) nor the second (create).
        expect(choice.intent).toBeUndefined();
        const query = new URLSearchParams();
        roomOptionsQuery(choice.options!, query);
        expect(parseRoomOptions(query)).toEqual(options);
    });

    it('keeps a practice range a practice range', () => {
        const p = restartChoice({ name: '', room: '', map: '', practice: 'ghosts' }, 'practice-ab12', 'greybox', options);
        expect(p.practice).toBe('ghosts');
        expect(roomEndedScreen(p).button).toBe('Start a new practice range');
        expect(roomEndedScreen(p).message).not.toContain('practice-ab12');
    });

    it('says plainly that the room ended', () => {
        const screen = roomEndedScreen(choice);
        expect(screen.message).toContain('quiet-heron-42');
        expect(screen.message).toContain('ended');
        expect(screen.button).toBe('Create a new room');
    });

    it('survives the reload, and ignores anything else in storage', () => {
        expect(parseRestartChoice(JSON.stringify(choice))).toEqual(choice);
        for (const text of [null, '', 'nonsense', 'null', '7', '{}', '{"room":"a"}']) expect(parseRestartChoice(text)).toBeNull();
    });
});
