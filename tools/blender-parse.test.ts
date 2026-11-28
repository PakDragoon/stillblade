import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

// Nothing else in `npm test` or the typecheck reads the Blender tools, so a bad merge once left the map builder
// unable to start. This compiles every file without running it (no Blender needed, nothing written).
const dir = fileURLToPath(new URL('./blender', import.meta.url));
const python = ['python3', 'python'].find(cmd =>
    spawnSync(cmd, ['-c', 'import sys; sys.exit(sys.version_info < (3, 10))']).status === 0);

const CHECK = `
import pathlib, sys
files = sorted(p for p in pathlib.Path(sys.argv[1]).rglob('*.py') if 'source-art' not in p.parts)
for p in files:
    try:
        compile(p.read_bytes(), str(p), 'exec')
    except SyntaxError as e:
        print('%s:%s: %s' % (p, e.lineno, e.msg))
print('checked', len(files))
`;

// Skipped on a machine without Python 3.10 or newer.
describe.skipIf(!python)('Blender tools', () => {
    it('every Python file under tools/blender parses', () => {
        const run = spawnSync(python!, ['-I', '-c', CHECK, dir], { encoding: 'utf8' });
        expect(run.status, run.stderr).toBe(0);
        expect(run.stdout.trim()).toMatch(/^checked [1-9]\d*$/);     // any parse error is listed above this line
    });
});
