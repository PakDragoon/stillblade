import { HEAVY_KNIFE_COOLDOWN_TICKS, HEAVY_KNIFE_WINDUP_TICKS, KNIFE_COOLDOWN_TICKS, KNIFE_WINDUP_TICKS } from './constants';

/**
 * The ghosts' knife timing. Both fields count commands the server actually processed for this
 * player, never the client-chosen command number, so skipping ahead in `seq` gains nothing. They
 * travel exactly in the snapshot and the client predicts and replays them like the gun.
 */
export interface KnifeState {
    /** Commands left until a new swing may start. */
    cooldown: number;
    /** Commands left until the swing in progress lands; 0 when not swinging. */
    windup: number;
    /** The committed swing is heavy while the windup is active. */
    heavy?: true;
}

/** What `stepKnife` did this command. */
export const KNIFE_IDLE = 0;
/** A swing started (the windup: sound and visibility spike). */
export const KNIFE_SWING = 1;
/** The swing in progress landed: resolve the hit. */
export const KNIFE_SLASH = 2;
export const KNIFE_HEAVY_SWING = 3;
export const KNIFE_HEAVY_SLASH = 4;

export function createKnifeState(): KnifeState {
    return { cooldown: 0, windup: 0 };
}

/** Nothing in progress: every spawn, and death. */
export function resetKnife(k: KnifeState): void {
    k.cooldown = 0;
    cancelKnifeSwing(k);
}

/** Switching weapons cancels the attack while its recovery time continues. */
export function cancelKnifeSwing(k: KnifeState): void {
    k.windup = 0;
    delete k.heavy;
}

export function copyKnifeState(dst: KnifeState, src: KnifeState): void {
    dst.cooldown = src.cooldown;
    dst.windup = src.windup;
    if (src.heavy) dst.heavy = true;
    else delete dst.heavy;
}

export function sameKnifeState(a: KnifeState, b: KnifeState): boolean {
    return a.cooldown === b.cooldown && a.windup === b.windup && a.heavy === b.heavy;
}

/**
 * Advances the knife by one of its owner's commands. Run for every command a living ghost
 * simulates, by the server and by the client's prediction and replay alike. `armed` is false
 * during the round freeze and while planting; timers still run then, and a swing that is due
 * lands on the first armed command.
 */
export function stepKnife(k: KnifeState, fire: boolean, armed: boolean, altFire = false): number {
    if (k.cooldown > 0) k.cooldown--;
    if (k.windup > 0) {
        if (k.windup > 1) k.windup--;
        else if (armed) {
            const result = k.heavy ? KNIFE_HEAVY_SLASH : KNIFE_SLASH;
            cancelKnifeSwing(k);
            return result;
        }
        return KNIFE_IDLE;
    }
    if ((!fire && !altFire) || !armed || k.cooldown > 0) return KNIFE_IDLE;
    if (altFire) {
        k.heavy = true;
        k.cooldown = HEAVY_KNIFE_COOLDOWN_TICKS;
        k.windup = HEAVY_KNIFE_WINDUP_TICKS;
        return KNIFE_HEAVY_SWING;
    }
    // A swing is committed at the windup: it gives the ghost away before it can land.
    k.cooldown = KNIFE_COOLDOWN_TICKS;
    k.windup = KNIFE_WINDUP_TICKS;
    return KNIFE_SWING;
}
