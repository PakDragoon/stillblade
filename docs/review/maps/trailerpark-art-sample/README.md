# Trailer Park art sample

This review records the approved sample at `cc4278b`. The [complete art pass review](../trailerpark-art-pass/README.md) covers the finished branch.

The sample covers Service Lane along the A yard and the Pump House, the north barrack that contains Site A. Patched asphalt, gravel shoulders and worn lane stripes lead toward the timber fence. Teal lap siding, a galvanized roof and an orange `A / PUMP HOUSE` board mark the main opening. The yellow band on the adjacent one-metre box calls out the jump toward roof 6.

The fence has a visible timber top at 2.08 m and a lighter windscreen above it. The original 3.5 m solid silhouette remains at the north fence. The lap siding on the barrack stops at 2.19 m below the lighter corrugated upper cladding. All sample finishes are projections onto existing faces. Site B and the other routes await approval of this sample.

## Comparisons

Each image puts the fetched greybox on the left and the art sample on the right. The first three use the same standing eye height (1.62 m) and camera angles on both builds. The fourth is overhead. Captures come from a local Chrome practice room at 1280 × 720 on Low, with both HUDs hidden and the overhead camera's weapon layer disabled. See `capture.json` for the camera positions and actual frame draw counts.

- [Service Lane](01_service_lane.jpg)
- [Pump House](02_pump_house.jpg)
- [Site A entrance](03_site_a_entrance.jpg)
- [Overhead](04_overhead.jpg)

## Rebuild and checks

Put both 1K diffuse JPGs for the sample in `tools/blender/source-art/textures/`. A full bake also needs the existing Kloofendal HDRI under `tools/blender/source-art/hdri/`. The direct file links and licences are in the [map credits](../../../../client/public/maps/CREDITS.md).

Run `npm run map -- trailerpark` with Blender 5.3, setting `BLENDER` if it is outside the default location. The existing pipeline builds both the projected albedo atlas and the map. `npm run map -- trailerpark --no-bake` can refresh the albedo with the packaged light atlas after colour-only changes. Builds without the two JPGs reuse the packaged albedo. `node tools/trailerpark-shots.mjs --art-sample --out <directory>` captures the four views against a local Vite client and practice server.

- Rebuilt with a full 4096² daylight bake at 1,024 samples. The final albedo revision reused that bake.
- The generated map's complete gameplay data matches the fetched greybox by deep comparison, excluding the two render fields `baked` and `look`. The 437 collision boxes, spawns, bomb sites, bounds and navigation are identical.
- `mapkit.py` passed for Trailer Park, Test Map 1 and Warehouse. Trailer Park measured 63.4 m for its longest checked sightline, 0 of 25 opposing spawn-eye pairs visible and 1.40 m clearance at both crouch openings.
- TypeScript typecheck and all eight Trailer Park movement tests passed. Browser capture verified practice-room loading and rendered Low-tier views. Integrated-GPU frame rate and human play are unmeasured.
- Low draws 8 calls for the world including the sky (greybox 7), plus one first-person knife draw at player height. The map shader still reads only the albedo and lightmap. Map download payload including shared textures and sky is 3,179,458 bytes (3.03 MiB). The geometry is 945,148 bytes.
