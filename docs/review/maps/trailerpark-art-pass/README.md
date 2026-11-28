# Trailer Park art pass

The final art pass extends the approved Service Lane and Pump House sample over the playable greybox. Baked daylight lights weathered siding, patched asphalt, gravel shoulders, corrugated sheds, timber fencing and parked vehicles. Timber rails and pale windbreaks give the perimeter a roughly two-metre visual datum. The original wall heights still govern cover.

| Area | Callout and visual cue |
|---|---|
| Site A and the west approach | **Pump House**, teal lap siding and the red entrance board off **Service Lane** |
| Site B and the northwest route | **Drain**, blue wall placard, weathered retaining banks and yellow stair nosings |
| North connector | **Bus**, a faded school bus with amber bodywork and dark window bands |
| West lane | **Trailers**, a cream and green pair beside the timber route marker |
| South approach | **Office**, timber single-storey structure with a sign over its east door, plus the van to its east |
| East route | **Catwalk**, raised steel deck, yellow edge markings and the sign at its north end |

The existing jump-box tops are marked below the lip. Dark horizontal straps distinguish taller crouch cover. Both crouch openings have striped headers, and the raised walkway, roof opening and pit stairs retain their contrast markings.

## East access revision

The north and south ramps are at the east catwalk ends. Each rises 2 m using nine 0.20 m collision steps and the final step onto the deck. The landing extends across the top of the closed east room at the same height as the square-hole roof. The north ramp starts 1.5 m in from the old deck end to leave standing room around the original jump box there. The existing two-jump approach via box 10 from the west remains, and hole 7 still drops into the lower passage.

## Matched browser views

The greybox is on the left and the finished art is on the right. The actual Chrome Low-tier client rendered both at 1280 × 720 in a local Trailer Park practice room. Cameras match exactly. Standing and crouched shots use the corresponding player eye height. The overhead views have their sky, fog and viewmodel disabled for each build, and the east-route panels use the same crop. Camera positions, draw calls, keyboard movement and page errors are in [capture.json](capture.json).

| | | |
|---|---|---|
| [Service Lane](01_service_lane.jpg) | [Pump House](02_pump_house.jpg) | [Site A entrance](03_site_a_entrance.jpg) |
| [B Drain sign](04_drain_b.jpg) | [Drain steps](05_drain_steps.jpg) | [Office](06_office.jpg) |
| [North ramp](07_catwalk.jpg) | [North crawl opening](08_north_crawl.jpg) | [Trailers](09_trailers.jpg) |
| [Bus](10_bus.jpg) | [South ramp](11_south_ramp.jpg) | [Map overhead](12_overhead.jpg) |
| [East route overhead](13_east_route.jpg) | | |

## Rebuild and verification

Run `npm run map -- trailerpark` with Blender 5.3. Set `BLENDER` when using a custom installation. Rebuilding the albedo from its source requires the two 1K CC0 diffuse images in `tools/blender/source-art/textures/`. The daylight bake uses the Kloofendal HDRI in `tools/blender/source-art/hdri/`. Download links, provenance and licences are in the [map credits](../../../../client/public/maps/CREDITS.md). A build without the diffuse source files uses the shipped albedo atlas. Use `node tools/trailerpark-shots.mjs --art-pass --out <directory>` against the local practice server and Vite client to reproduce the cameras.

The art-only rebuild matched the greybox at `96ca2a5` after removing `baked` and `look`. The east access revision changes the collision and navigation around the catwalk. Spawn points, plant zones, map bounds, and all collision boxes outside that revision still match the greybox. Collision boxes increase from 437 to 446 and navigation nodes from 3,350 to 3,366. The checker passed for all registered maps. Trailer Park has two 1.40 m crouch openings and a 63.4 m maximum measured sightline.

TypeScript and all eight Trailer Park movement tests passed. The full test suite reported 586 passing tests and one datastore failure, which also reproduced on the base branch. Browser capture verifies loading, keyboard movement and rendering on Low. Integrated-GPU frame rate and mouse play remain unmeasured.

The final 4096² daylight bake used 1,024 samples. The world uses six GLB primitives and one sky draw, for seven Low-tier world draw calls. Player-height captures measured up to eight total with the knife. The shader still uses two texture reads per world fragment. The map payload is 3,178,324 bytes (3.03 MiB), including shared textures and sky. The GLB is 964,008 bytes.
