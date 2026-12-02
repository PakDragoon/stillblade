import * as pc from 'playcanvas';
import { loadAssetTracked } from './fetch-progress';
import type { FileTrack } from './loading';
import { SIGHTS, SIGHT_IRON } from '@shared/weapons';

/**
 * First-person rigs: arms and hands holding one weapon, built by tools/blender/viewmodel.py into
 * client/public/models/viewmodel_{rifle,pistol,knife}.glb.
 *
 * Each rig is ONE skinned mesh (arms, gloves and the weapon with its moving parts), so it is one draw call, drawn
 * with its gun's textured material (weapons.ts `WeaponMaterials`). The rifle (package T, tools/blender/fpm4.py) is the
 * owner's M4 animation pack as authored: the pack's own arm and finger joints, "weapon" (the gun's frame, origin at the
 * grip) and under it "mag", "round", "bolt", "catch", "trigger", "rearsight" (the folding rear sight, shrunk away
 * whenever an optic is mounted), "sup" and the sights. The pistol (tools/blender/viewmodel.py) keeps the soldier's arm
 * chains with the M4 pack's gloved hands; its moving parts are "mag", "slide" and "sup". Empties "muzzle" (suppressor
 * front), "muzzle_bare" (bare muzzle front) and "aim_<sight>" hang from the weapon bone. The knife (package V,
 * tools/blender/fpknife.py) is the owner's knife pack as authored: its hands' joints, "weapon" (the pack's knife socket
 * under hand_r) holding the karambit, and two meshes on the same armature ("rig_knife"): "vm_knife" (a defender's
 * colours) and "vm_ghost" (a ghost's), one shown at a time by node name.
 *
 * Aimed: `<rig>_aim_<sight>` clips (one frame) hold the same grip with the arms solved from shoulders that keep their
 * place relative to the eye; presenter.ts lays them over the idle pose by the aim progress (`blend`), so the arms do
 * not slide into view with the gun. The gun bone is the same in both, so the sight picture is unchanged.
 *
 * Rig space: for a gun, the rig's origin is the grip at the gun's hip pose (presenter.ts places the rig root exactly
 * where it used to place the bare gun, so aiming, drawing, kick and sway still move the whole rig); for the knife it
 * is the knife pack's eye (presenter.ts draws it with that pack's field of view). Clips are sampled by time, not played: `pose(clip, t)` writes every bone for time t, so the reload
 * follows the predicted reload progress exactly and the knife follows the predicted swing. Sampling is plain linear
 * interpolation over the exported keys (every bone is keyed on every frame at 30 fps), with no allocation.
 *
 * The suppressor is hidden by shrinking the "sup" bone after each sample (no second mesh, no extra draw call); the
 * reload clips hide the magazine the same way while it is off screen. The rifle's optional sights (package M) are
 * bones "sight_<SightId>" (one per SIGHTS entry but iron); every one but the mounted sight is shrunk the same way.
 */

const P_POS = 0, P_ROT = 1, P_SCALE = 2;
const HIDDEN = 0.001;

interface Channel {
    node: pc.GraphNode;
    prop: number;
    times: ArrayLike<number>;
    values: ArrayLike<number>;
    /** Last key index found, to start the next search from (clips are sampled mostly forward). */
    last: number;
}

export interface VmClip {
    readonly name: string;
    readonly duration: number;
    readonly channels: Channel[];
}

const tq = new pc.Quat();
const tq2 = new pc.Quat();
const tv = new pc.Vec3();

/**
 * Samples a channel at time t. With w < 1 the sample is blended into the node's current value by w (slerp / lerp):
 * VmRig.blend lays an aimed pose over the pose already written.
 */
function sampleChannel(c: Channel, t: number, w0 = 1): void {
    const times = c.times, n = times.length;
    let i = c.last < n - 1 ? c.last : 0;
    if (times[i] > t) i = 0;
    while (i < n - 2 && times[i + 1] <= t) i++;
    c.last = i;
    let w = 0;
    if (n > 1 && t > times[i]) {
        const span = times[i + 1] - times[i];
        w = span > 0 ? Math.min(1, (t - times[i]) / span) : 1;
    }
    const v = c.values;
    if (c.prop === P_ROT) {
        const a = i * 4, b = Math.min(i + 1, n - 1) * 4;
        let bx = v[b], by = v[b + 1], bz = v[b + 2], bw = v[b + 3];
        // Shortest way round (the importer already aligns signs; this is a guard).
        if (v[a] * bx + v[a + 1] * by + v[a + 2] * bz + v[a + 3] * bw < 0) { bx = -bx; by = -by; bz = -bz; bw = -bw; }
        const u = 1 - w;
        tq.set(v[a] * u + bx * w, v[a + 1] * u + by * w, v[a + 2] * u + bz * w, v[a + 3] * u + bw * w).normalize();
        if (w0 < 1) tq.slerp(tq2.copy(c.node.getLocalRotation()), tq, w0);
        c.node.setLocalRotation(tq);
        return;
    }
    const a = i * 3, b = Math.min(i + 1, n - 1) * 3, u = 1 - w;
    let x = v[a] * u + v[b] * w, y = v[a + 1] * u + v[b + 1] * w, z = v[a + 2] * u + v[b + 2] * w;
    if (w0 < 1) {
        tv.copy(c.prop === P_POS ? c.node.getLocalPosition() : c.node.getLocalScale());
        x = tv.x + (x - tv.x) * w0; y = tv.y + (y - tv.y) * w0; z = tv.z + (z - tv.z) * w0;
    }
    if (c.prop === P_POS) c.node.setLocalPosition(x, y, z);
    else c.node.setLocalScale(x, y, z);
}

/** Two-bone arm pose in the imported rig's coordinate space. All scratch objects are reused. */
class PlantArm {
    private readonly reach = new pc.Vec3();
    private readonly bend = new pc.Vec3();
    private readonly elbow = new pc.Vec3();
    private readonly forearm = new pc.Vec3();
    private readonly q = new pc.Quat();
    private readonly upperPose = new pc.Quat();
    private readonly lowerPose = new pc.Quat();
    private readonly handPose = new pc.Quat();
    private readonly inverse = new pc.Quat();

    constructor(private readonly upper: pc.GraphNode, private readonly lower: pc.GraphNode,
        private readonly hand: pc.GraphNode, private readonly side: number) {}

    reachFor(x: number, y: number, z: number, wristTilt: number,
        pointX?: number, pointY = 0, pointZ = 0): void {
        const start = this.upper.getLocalPosition();
        const upperLength = this.lower.getLocalPosition().length();
        const lowerLength = this.hand.getLocalPosition().length();
        this.reach.set(x - start.x, y - start.y, z - start.z);
        const distance = Math.min(this.reach.length(), upperLength + lowerLength - 0.004);
        this.reach.normalize();

        // Keep the elbow out and below the case. Project that bias perpendicular to the reach.
        this.bend.set(this.side * 0.68, -0.91, 0.04);
        const along = this.bend.dot(this.reach);
        this.bend.set(this.bend.x - this.reach.x * along, this.bend.y - this.reach.y * along,
            this.bend.z - this.reach.z * along).normalize();
        const offset = (distance * distance + upperLength * upperLength - lowerLength * lowerLength) / (2 * distance);
        const height = Math.sqrt(Math.max(0, upperLength * upperLength - offset * offset));
        this.elbow.copy(this.reach).mulScalar(offset).add(this.bend.mulScalar(height));
        this.forearm.copy(this.reach).mulScalar(distance).sub(this.elbow).normalize();
        this.elbow.normalize();

        // Align each animated bone by the shortest rotation, preserving the authored axial roll.
        this.upperPose.copy(this.upper.getLocalRotation());
        this.upperPose.transformVector(this.lower.getLocalPosition(), this.bend).normalize();
        this.q.setFromDirections(this.bend, this.elbow);
        this.upperPose.mul2(this.q, this.upperPose);
        this.upper.setLocalRotation(this.upperPose);
        this.inverse.copy(this.upperPose).invert().transformVector(this.forearm, this.forearm);
        this.lowerPose.copy(this.lower.getLocalRotation());
        this.lowerPose.transformVector(this.hand.getLocalPosition(), this.bend).normalize();
        this.q.setFromDirections(this.bend, this.forearm);
        this.lowerPose.mul2(this.q, this.lowerPose);
        this.lower.setLocalRotation(this.lowerPose);

        this.handPose.copy(this.hand.getLocalRotation());
        this.q.setFromEulerAngles(this.side * wristTilt, 0, 0);
        this.handPose.mul(this.q);
        if (pointX !== undefined) {
            // Point the right index finger toward the case in rig space, not along the forearm.
            this.reach.set(pointX - x, pointY - y, pointZ - z).normalize();
            this.inverse.mul2(this.upperPose, this.lowerPose).invert().transformVector(this.reach, this.reach);
            this.bend.set(-1, 0, 0);
            this.handPose.transformVector(this.bend, this.bend);
            this.q.setFromDirections(this.bend, this.reach);
            this.handPose.mul2(this.q, this.handPose);
        }
        this.hand.setLocalRotation(this.handPose);
    }
}

export class VmRig {
    readonly root: pc.Entity;
    readonly meshInstances: pc.MeshInstance[] = [];
    readonly clips = new Map<string, VmClip>();
    /** Suppressor front and bare barrel front (guns; null for the knife). */
    readonly muzzle: pc.GraphNode | null;
    readonly muzzleBare: pc.GraphNode | null;
    private readonly sup: pc.GraphNode | null;
    /** Per sight (SIGHTS index): its bone, or null (iron sights, or a rig without that sight). */
    private readonly sightBones: (pc.GraphNode | null)[];
    /** The rifle's folding rear sight (package T): folded away (shrunk) whenever an optic is mounted. */
    private readonly rearSight: pc.GraphNode | null;
    private sight = SIGHT_IRON;
    private readonly variants = new Map<string, pc.Entity>();
    private suppressed = true;
    private variant = '';
    private lastClip: VmClip | null = null;
    private lastTime = -1;
    private readonly weaponBone: pc.GraphNode | null;
    private readonly plantLeft: PlantArm | null;
    private readonly plantRight: PlantArm | null;
    private readonly plantIndex: (pc.GraphNode | null)[];
    private readonly indexPose = new pc.Quat();
    private planting = false;

    constructor(res: pc.ContainerResource, layers: number[], material: pc.Material) {
        const e = res.instantiateRenderEntity({ castShadows: false, receiveShadows: false });
        e.name = 'viewmodel-rig';
        this.root = e;
        for (const r of e.findComponents('render') as pc.RenderComponent[]) {
            r.castShadows = false;
            r.receiveShadows = false;
            r.layers = layers;
            for (const mi of r.meshInstances) {
                mi.material = material;
                // Always in front of the camera; skinned bounds would also shrink with the hidden parts.
                mi.cull = false;
                this.meshInstances.push(mi);
            }
            this.variants.set(r.entity.name, r.entity);
        }
        this.sup = e.findByName('sup');
        this.sightBones = SIGHTS.map((d, i) => (i === SIGHT_IRON ? null : e.findByName(`sight_${d.id}`)));
        this.rearSight = e.findByName('rearsight');
        this.muzzle = e.findByName('muzzle');
        this.muzzleBare = e.findByName('muzzle_bare');
        this.weaponBone = e.findByName('weapon');
        const plantArm = (suffix: string, side: number): PlantArm | null => {
            const upper = e.findByName(`upperarm_${suffix}`);
            const lower = e.findByName(`lowerarm_${suffix}`);
            const hand = e.findByName(`hand_${suffix}`);
            return upper && lower && hand ? new PlantArm(upper, lower, hand, side) : null;
        };
        const isKnife = this.variants.has('vm_ghost');
        this.plantLeft = isKnife ? plantArm('l', -1) : null;
        this.plantRight = isKnife ? plantArm('r', 1) : null;
        this.plantIndex = isKnife ? [e.findByName('index_01_r'), e.findByName('index_02_r'), e.findByName('index_03_r')] : [];
        for (const a of res.animations) {
            const track = a.resource as pc.AnimTrack | undefined;
            if (!track) continue;
            const name = track.name.replace(/^.*\|/, '');
            const channels: Channel[] = [];
            for (const curve of track.curves) {
                const path = curve.paths[0];
                const nodeName = path.entityPath[path.entityPath.length - 1];
                const node = e.findByName(nodeName);
                const prop = path.propertyPath[0] === 'localPosition' ? P_POS
                    : path.propertyPath[0] === 'localRotation' ? P_ROT
                        : path.propertyPath[0] === 'localScale' ? P_SCALE : -1;
                if (!node || prop < 0) continue;
                channels.push({
                    node, prop, times: track.inputs[curve.input].data, values: track.outputs[curve.output].data, last: 0
                });
            }
            this.clips.set(name, { name, duration: track.duration, channels });
        }
    }

    /** Shows only the mesh named `name` (the knife rig's "vm_knife" or "vm_ghost"); no-op if there is no such mesh. */
    setVariant(name: string): void {
        if (name === this.variant || !this.variants.has(name)) return;
        this.variant = name;
        this.variants.forEach((ent, n) => { ent.enabled = n === name; });
    }

    /** The suppressor on or off (room option); the muzzle in use follows. */
    setSuppressed(on: boolean): void {
        if (on === this.suppressed) return;
        this.suppressed = on;
        this.lastTime = -1;
    }

    /** The sight mounted (index into SIGHTS); the others are shrunk away at the next pose. */
    setSight(sight: number): void {
        if (sight === this.sight) return;
        this.sight = sight;
        this.lastTime = -1;
    }

    /** Muzzle point of the look in use. */
    activeMuzzle(): pc.GraphNode | null {
        return this.suppressed ? this.muzzle : this.muzzleBare;
    }

    /** Poses every bone at `time` seconds of `clip` (clamped to the clip). Cheap when nothing changed. */
    pose(clip: VmClip | undefined, time: number): void {
        if (!clip) return;
        if (this.planting) {
            this.planting = false;
            this.weaponBone?.setLocalScale(1, 1, 1);
        }
        const t = time < 0 ? 0 : time > clip.duration ? clip.duration : time;
        if (clip === this.lastClip && t === this.lastTime) return;
        this.lastClip = clip;
        this.lastTime = t;
        const ch = clip.channels;
        for (let i = 0; i < ch.length; i++) sampleChannel(ch[i], t);
        this.hideParts();
    }

    /** Use the ghost hands and the same skeleton while handling the objective prop. */
    posePlant(idle: VmClip, x: number, y: number, z: number, tap: number, placing: number): void {
        this.pose(idle, 0);
        this.plantLeft?.reachFor(x - 0.136, y - 0.034, z + 0.115, -12);
        this.plantRight?.reachFor(x + 0.134 - tap * 0.021, y + 0.070 - tap * 0.030,
            z + 0.119 - tap * 0.024, 19 - placing * 22, x + 0.068, y + 0.032, z + 0.023);
        // The index finger extends ahead of the keypad tap while the other fingers stay curled.
        for (let i = 0; i < this.plantIndex.length; i++) {
            const joint = this.plantIndex[i];
            if (joint) joint.setLocalRotation(this.indexPose.slerp(joint.getLocalRotation(), pc.Quat.IDENTITY, 0.55 + 0.29 * tap));
        }
        this.weaponBone?.setLocalScale(HIDDEN, HIDDEN, HIDDEN);
        this.planting = true;
        this.lastTime = -1;
    }

    /**
     * Blends `clip` at `time` over the pose written last (by `pose`) by weight w (0..1): the aimed arms
     * (<rig>_aim_<sight>) over the idle hold. Call after `pose` every frame it applies; a no-op at w = 0.
     */
    blend(clip: VmClip | undefined, time: number, w: number): void {
        if (!clip || w <= 0) return;
        const t = time < 0 ? 0 : time > clip.duration ? clip.duration : time;
        const ch = clip.channels;
        for (let i = 0; i < ch.length; i++) sampleChannel(ch[i], t, w > 1 ? 1 : w);
        this.hideParts();
        this.lastTime = -1; // the next pose() must write every bone again
    }

    private hideParts(): void {
        if (this.sup && !this.suppressed) this.sup.setLocalScale(HIDDEN, HIDDEN, HIDDEN);
        const sb = this.sightBones;
        for (let i = 0; i < sb.length; i++) if (sb[i] && i !== this.sight) sb[i]!.setLocalScale(HIDDEN, HIDDEN, HIDDEN);
        if (this.rearSight && this.sight !== SIGHT_IRON) this.rearSight.setLocalScale(HIDDEN, HIDDEN, HIDDEN);
    }
}

/** Loads one viewmodel GLB. Rejects if it fails to load or lacks the weapon bone or its clips. */
export function loadViewmodel(app: pc.Application, url: string, filename: string, layers: number[],
    material: pc.Material, clips: readonly string[], file: FileTrack | null = null): Promise<VmRig> {
    return new Promise((resolve, reject) => {
        const asset = new pc.Asset(filename, 'container', { url, filename });
        asset.once('load', () => {
            const res = asset.resource as pc.ContainerResource | undefined;
            if (!res) { reject(new Error(`${filename} loaded without a resource`)); return; }
            const rig = new VmRig(res, layers, material);
            for (const c of clips) {
                if (!rig.clips.has(c)) { reject(new Error(`${filename} has no "${c}" clip`)); return; }
            }
            if (!rig.root.findByName('weapon')) { reject(new Error(`${filename} has no weapon bone`)); return; }
            resolve(rig);
        });
        asset.once('error', (err: unknown) => {
            app.assets.remove(asset);
            reject(new Error(`Failed to load ${url}: ${String(err)}`));
        });
        loadAssetTracked(app, asset, file);
    });
}
