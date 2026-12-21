# Media Image

`SKILL_SHEET_MEDIA_IMAGE` · `MEDIA-PIPE-001` · `media_editing`

## Run

Follow the [Cross-platform image export playbook](../playbooks/SKILL_CROSS_PLATFORM_IMAGE_EXPORT.md).
Select PNG, JPG, or SVG based on transparency and vector needs, target explicit pixel dimensions and DPI, and preserve or intentionally strip ICC color profiles.

## Verify

Confirm output format, dimensions, file size budget, and color space match the target display or document without unintended cropping or aliasing.

## Deliver

Return a `png`, `jpg`, or `svg` artifact only after the [payload contract](../../schemas/media.schema.json) and `QA_GATE_MEDIA_OUTPUT` pass.
On `ERR_MEDIA_001` stop. Export using supported codec/profile and normalized sizing.
