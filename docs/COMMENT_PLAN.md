# Offline comment preparation plan

This phase models the Xiaohongshu pages and preparation sequence without controlling a phone.

## Safety boundary

- `plan-comment` does not create a device inventory or connect to Android.
- The comment source is read from a UTF-8 file and is not included in JSON output.
- Output contains a SHA-256 content fingerprint and a character count for later verification.
- The last action is always `stop_for_confirmation`.
- There is no publish or submit action in the action model.

## Command

```powershell
xhs-mobile plan-comment `
  --account ACC02 `
  --note-id NOTE_ID `
  --comment-file C:\path\to\comment.txt `
  --image-slot 1
```

Omit `--image-slot` for a text-only comment. Image slots are 1-based and limited to 1 through 9. The planned media flow uses the dedicated `xhscomment` album.

The JSON is a review artifact only: `dry_run` is true and `executable` is false.
