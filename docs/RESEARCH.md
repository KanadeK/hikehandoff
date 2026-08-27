# Prior-art and differentiation record

Research date: 2026-08-27.

## Selection method

The selection pass compared this workspace's existing and previously discussed projects with public web and GitHub results. Searches included:

- `hiking car shuttle planner trailhead`
- `kayak shuttle planner vehicle`
- `open source one-way hike car shuttle planning tool`
- `site:github.com "hiking shuttle" planner`
- `site:github.com "car shuttle" hiking`
- `site:github.com "river shuttle" planner`
- `site:github.com "trailhead vehicle staging" hiking`

Search absence is not proof that no implementation exists. The narrower claim is that this pass found no public GitHub project whose primary job is to compute and explain the self-shuttle sequence for a small group using its own vehicles, seat counts, and per-vehicle driver permissions.

## Adjacent projects

- [GraphHopper](https://github.com/graphhopper/graphhopper) and other routing engines find paths over road or trail graphs. HikeHandoff accepts the one-way drive and route durations as facts and solves the people/vehicle staging problem instead.
- [wanderer](https://github.com/Flomp/wanderer) stores, shares, and plans trails. HikeHandoff has no map, GPX, discovery, or navigation surface.
- [TrailHead](https://trailhead-production-2049.up.railway.app/) is a commercial trip, camp, map, and navigation application. Its public feature description does not provide a replayable exact solver for privately owned shuttle vehicles.
- General carpool and vehicle-routing projects optimize passenger trips or fleet demand. HikeHandoff models the unusual closed loop where one convoy vehicle returns the staging drivers, the group moves without vehicles, and the vehicles left at the finish return everyone afterward.

## Rejected candidates

- Gel lane layout optimizer: rejected after finding [blotRig](https://ucsf-ferguson-lab.github.io/blotrig_rewrite/), which already counterbalances groups and technical replicates across Western blot lanes.
- Alternate-tuning setlist optimizer: rejected after finding Spare Planet and Setlist Manager features that already reorder songs to minimize tuning changes, plus open-source DJ setlist optimizers.
- Theatre quick-change planner: rejected because multiple commercial tools already optimize recital order and produce quick-change reports; it also sits too close to the workspace's existing StageTraffic domain.

## Why HikeHandoff remains differentiated

The output is not a map or checklist shell. It is a deterministic proof object containing:

- an exact subset of vehicles to stage;
- a distinct authorized driver for every staged vehicle;
- a return vehicle that can seat every staging driver;
- enough vehicles left at the finish to seat the entire group;
- post-route passenger assignments; and
- independently replayable state transitions.

The v0.1 scope stays intentionally narrow: one route, two locations, user-supplied durations, no live data, and at most 12 vehicles.
