# Wep: photoreal virtual tour of the renovated flat (design)

Date: 2026-10-30 · Company: Wep (with Emet) · Status: approved in chat by Alvaro

## Intent

Wep sells photorealistic 3D designs of properties. The first client is a flat that has not been renovated yet. The client must see the finished flat before the work starts, in a tour that feels like a real Matterport tour (reference: https://century21.es/comprar/C0026-02688, tour `https://my.matterport.com/show/?m=hXSqqkDN28y`), but rendered, with real-life textures. It has to sell, so quality is the whole point.

## Inputs (local only, never committed)

Folder `~/Desktop/Wep 3D Modeling/`:
- `New blue print of the house we need to actually render .jpeg`: the new layout, with red furniture and a 0–5 m scale bar ("ESCALA GRÁFICA"). This is the source of truth for the layout.
- `Old blue print of the house.jpeg`: the current flat ("Planta de pisos 1º-2º y 3º"). Context only.
- `Notes taken in the first house.rtf`: Alvaro's notes for this flat. They are applied on top of the new blueprint.
- `Ejemplo de las texturas que tendria que tener el render.png`: the quality and texture bar.

## Goals

1. A web link the client opens that shows the tour:
   - **Walkthrough:** photoreal 360° views. You click floor markers to move from spot to spot, room by room.
   - **Dollhouse:** a 3D cutaway of the whole flat that you can rotate.
   - **Floor plan:** a top-down view with room labels. Clicking a room opens its 360° view.
2. Really modern style, at the material and light quality of the reference image:
   - matte plaster walls, large-format stone/microcement floors, oak wood with visible grain, dark green or black accents, brass details, linen and leather
   - warm, low golden-hour sun with soft raking shadows
3. Everything free. No paid tools, credits or subscriptions.
4. Repeatable. The next property should reuse the pipeline with a new layout file.

## Non-goals (this job)

- Tours from real photos of existing homes. That needs a 360° camera scan, so it's later work.
- Video walkthrough export, VR headset support, measuring tool, Emet dashboard integration.
- SpacePlanner AI renders (they are paid).

## Anti-goals (fails even if it works)

- Any surface that looks flat, plastic or "CG". Every material is a real scanned PBR texture.
- Wrong proportions. A room that feels smaller or bigger than the blueprint misleads the client.
- Client plans or renders leaking through the public repo.

## Notes from Alvaro, as constraints (translated)

- A wardrobe just inside the entrance, on the right. A door to the first bedroom.
- Bedroom 4 has a window. Its bed may be turned to the other side.
- "Corridor goes on the left, not the right, and the bedrooms on the left, the opposite of now." This conflicts with the blueprint, so it must be confirmed on the layout check (Task 2).
- Master bedroom: bathroom inside it, plus a dressing area.
- Wardrobes are 60 cm deep.
- The last bedroom has a 2 m bed, a desk under its window at the end of the corridor, a shoe-rack and passage zone to the right of the bed, and a two-leaf window with clearance left so it can open.
- The second bathroom is wider than the first.
- Small bathroom is at least 1.20 m wide.
- Big bathroom is at least 1.80 m (can be a bit narrower), with a 1.60 m interior so the bedroom gets more depth.
- 3.50 m from the big bathroom partition to the first bedroom wall. The other bathroom takes the remaining width.

## How (decided)

- **Layout file:** `plan/flat.json`, hand-digitised from the new blueprint, metres, origin at the bottom-left outer corner. It holds walls, openings, rooms, furniture and tour spots. The blueprint's scale bar sets the scale, and the notes' dimensions override it.
- **3D and rendering:** Blender (free), driven by Python scripts headless, rendered with Cycles on the Mac's GPU (Apple M4, Metal).
- **Materials and furniture:** Poly Haven (CC0) through its public API, plus ambientCG (CC0). Lighting is a Nishita sky with the sun at golden hour.
- **Tour web page:** static, using Photo Sphere Viewer with its Virtual Tour plugin for the walkthrough, and three.js for the dollhouse. Both are open source and load from a CDN with pinned versions.
- **Hosting:** Vercel free plan (same account as Emet).
- **Repo:** https://github.com/alvaroli01/3d-modeling-emet (public). Code and `plan/flat.json` are committed. Assets, renders and client files are git-ignored. The deployed tour is reachable only by its link.

## Calls left to the builder (marked as Claude's calls)

- Spot positions: 1–3 per room at 1.60 m eye height, about 12–15 total.
- Pano size: 6144×3072. Samples: 512 with OIDN denoise.
- The modern palette and the specific material and furniture assets.
- Ceiling height is 2.60 m, because the blueprint has no section. Walls are 0.10 m interior partitions, 0.30 m façade.
- The dollhouse uses the same Blender materials exported to GLB, lit in the browser by a Poly Haven HDRI. Lighting isn't baked. Baking is an upgrade if it looks flat.
- SpacePlanner (https://spaceplanner.co/es) is optional for Alvaro to sanity-check the layout. The pipeline doesn't depend on it. Importing into it needs an account, which Alvaro must create himself.

## Constraints and risks

- Disk: about 55 GB free. Close-up surfaces use 4K textures, everything else 2K, and `assets/` + `out/` stay under 20 GB.
- Render time: about 5–15 min per pano on the M4, so a full tour takes a few hours of rendering.
- The blueprint is a phone photo with slight perspective, so measurements are about ±5 cm. The notes' numbers win.
