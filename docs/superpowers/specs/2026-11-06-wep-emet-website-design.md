# WEP-EMET business website — design

**Date:** 2026-11-06 · **Owner:** Alvaro

## What it is
A one-page marketing site for WEP-EMET: photorealistic interior renders (main service) and 360° virtual tours (second service) for inmobiliarias and promoters selling unbuilt or renovated homes. Its job is to make an estate agent trust the quality in 10 seconds and contact us.

## Decisions (from Alvaro, 2026-11-06)
- **Languages:** Spanish (default, `/`) + English (`/en/`), with a toggle.
- **Portfolio:** the 26 delivered photos ("Entrega completa", the first client's flat). **The client has agreed** to their use.
- **Contact:** WhatsApp button, email (mailto), and booking a call (free Cal.com link).
- **Hosting:** free. `wep-emet.vercel.app` (Vercel Hobby). It must not look cheap: no third-party badges, our own favicon, OG share image, custom 404, real meta title/description. A custom domain (~€10/yr) is an optional later step, not in scope.
- **Repo:** new **private** repo `alvaroli01/wep-emet-web`. The render repo is public, and its rule is that renders are never committed there.

## Sections (single page, in order)
1. **Hero:** a full-bleed render, the brand, a one-line promise, and a CTA "Pide presupuesto" that jumps to contact.
2. **Del plano a la foto:** a before/after slider (Blender base render ↔ final photo), 3 pairs.
3. **Galería:** 12 curated photos, plus a lightbox to see each one large.
4. **Servicios:** Render fotorrealista; Tour virtual 360°.
5. **Cómo trabajamos:** 3 steps: send plans + references → we model it in 3D → you get the photos.
6. **Contacto:** WhatsApp, email, "Agenda una llamada".
7. **Footer:** © WEP-EMET, language switch.

## Constraints
- Free only. No paid services, fonts or CDNs that need keys.
- Static HTML/CSS/JS. No framework. A tiny Python build fills the ES/EN text from one template.
- Fast on mobile 4G: images are WebP, responsive (`srcset` 960/1600/2400), lazy below the fold.
- Accessible: alt text on every photo, keyboard-usable lightbox and slider, visible focus, `prefers-reduced-motion` respected.
- No invented numbers (prices, delivery days, client counts) in the copy unless Alvaro gives them.
