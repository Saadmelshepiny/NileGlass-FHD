# NileGlass FHD – plugin status files

Any plugin can show its state in the skin (infobar badge, home screen, notices)
by writing one small JSON file. The skin only reads it; nothing is sent back.

    /tmp/NileGlass/status/<PluginName>.json

```json
{
  "name": "SaadEPG",
  "badge": "EPG 45%",
  "text": "تحديث الدليل 45%",
  "level": "busy",
  "updated": 1764340000,
  "ttl": 600,
  "notify": {"id": "epg-done-2811", "title": "الدليل اتحدث", "body": "1200 برنامج", "popup": false}
}
```

| field   | meaning |
|---------|---------|
| badge   | short text (≤ 16 chars) shown in the infobar while the file is fresh |
| text    | one line shown in the home screen under "حالة الإضافات" |
| level   | `ok`, `busy`, `warn`, `error` (worst is shown first) |
| updated | unix time of the last change (the file time is used when missing) |
| ttl     | seconds the badge/text stay valid (default 600) |
| notify  | a note for the notices list; added once per `id`; `popup: true` also shows a short message |

Write the file atomically (write `name.json.tmp`, then rename). Delete it, or let
`ttl` run out, when there is nothing to show. The skin reads the folder every 15 s.
