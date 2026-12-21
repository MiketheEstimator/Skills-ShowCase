# Media Video

`SKILL_SHEET_MEDIA_VIDEO` · `MEDIA-PIPE-002` · `media_editing`

## Run

Follow the [Optimized video export playbook](../playbooks/SKILL_OPTIMIZED_VIDEO_EXPORT.md).
Encode web-ready MP4 (H.264) or WebM with an explicit CRF quality target, supported pixel format, normalized dimensions, and `faststart` metadata placement.

## Verify

Check container codec profile, audio/video duration alignment, frame rate, and progressive playback compatibility across target browsers.

## Deliver

Return a `mp4` or `webm` artifact only after the [payload contract](../../schemas/media.schema.json) and `QA_GATE_MEDIA_OUTPUT` pass.
On `ERR_MEDIA_001` stop. Export using supported codec/profile and normalized sizing.
