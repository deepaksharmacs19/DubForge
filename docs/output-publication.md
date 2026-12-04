# Cross-platform output publication

DubForge prefers atomic hard-link publication when
overwrite is disabled.

Some filesystems do not support hard links, including
common removable-storage filesystems.

## Publication policy

1. Use atomic replacement when overwrite is explicit.
2. Otherwise attempt hard-link publication.
3. Fall back to exclusive binary copying for recognized
   unsupported hard-link errors.
4. Never overwrite an existing destination during fallback.

The fallback copies in bounded chunks and flushes the
output before reporting success.

## Safety

- Exclusive destination creation.
- Existing output protection.
- Concurrent publisher protection.
- Cleanup of incomplete copies after handled failures.
- Original exception propagation.
- No automatic fallback for unrelated storage errors.

## Limitations

Exclusive copying is not atomic publication.
The destination may be visible before copying completes.

Unexpected process termination or power failure can
leave incomplete output files.

Fallback assumes a trusted output directory and does
not coordinate with unrelated programs modifying files.

Actual filesystem behavior must be tested on the
target filesystem.

The subtitle publication module can reuse this helper
after the subtitle recovery contribution is merged.
