# Media Gif

`SKILL_SHEET_MEDIA_GIF` · `MEDIA-PIPE-003` · `media_editing`

## Run

Follow the [Animated GIF optimization playbook](../playbooks/SKILL_IMAGE_GIF_OPTIMIZE.md).
Extract clean source frames, normalize dimensions and frame delay, convert frames to an optimized shared color palette, and set explicit loop count.

## Verify

Inspect animation timing, transparency artifacts, palette banding, and output byte size against delivery constraints.

## Deliver

Return a `gif` artifact only after the [payload contract](../../schemas/media.schema.json) and `QA_GATE_MEDIA_OUTPUT` pass.
On `ERR_MEDIA_001` stop. Export using supported codec/profile and normalized sizing.
