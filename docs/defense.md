# Defense: how to actually hide text in a screenshot

Our measurements say a pixelation mosaic is a lossy average, not redaction: at small block sizes (≤ 5–7 px for typical chat fonts) a template matcher recovers nearly all of the text; at 9 px it is already unreliable, but that is a thin margin that shrinks as fonts grow (18 px text at 9 px blocks was still 52% per character in our benchmark) and evaporates as soon as some plaintext, a reference screenshot or a small candidate set exists.

## Do

1. **Opaque solid block.** Draw a fully opaque rectangle (e.g. #000 or #FFF at 100% opacity) over the sensitive area, large enough to cover ascenders/descenders with margin. No original pixels remain under it.
2. **Crop.** Remove the region entirely, or take the screenshot with sensitive parts not rendered.
3. **Re-render.** Rebuild the image (e.g. export a PDF/page with the sensitive text replaced), so the original pixels never exist in the output.
4. **Cover the whole bubble** — not just the glyph area — to avoid leaking character count through bubble width or gaps.
5. When sharing a message as text is an option, quote the text only.

## Don't

- **Pixelation mosaic** (what WeChat's built-in "马赛克" tool does): block means preserve the stroke layout; our benchmark recovers 100% of characters at 3 px blocks, 90% at 5 px, ~half at 7 px.
- **Gaussian blur**: invertible by deconvolution; also out of scope here but not safe.
- **Semi-transparent brush / marker**: the underlying pixel values are still in the file and can be extracted by contrast stretching. (A public test found ~96% opacity left recoverable text.)
- **Small mosaic blocks "just to be safe"**: smaller blocks are *worse*.

## Practical checklist before posting a chat screenshot

- [ ] Sensitive area replaced by a 100% opaque solid fill or removed by cropping.
- [ ] The full bubble/text block covered, including the surroundings, so width/length does not leak the character count.
- [ ] No other copy of the original image is attached as a thumbnail, preview or link.
- [ ] For images: verify in an image editor that the covered region has a single colour (pick the eyedropper — no residual shading).
- [ ] If the leak would be serious (passwords, amounts, IDs), don't post the screenshot.

## What cannot be protected by mosaicking

- Password/passcode digits, amounts, ID numbers and short messages are the worst case: their candidate space is tiny, so even a coarse mosaic plus context may suffice.
- Anything where the sender's other messages reveal the same content.
