# Sample requests

| File | What it demonstrates |
|---|---|
| `complete_request.txt` | A well-formed request: title, sponsor, business unit, dates, CapEx/OpEx, benefit, resource lines and strategic alignment. |
| `incomplete_request.txt` | A vague request that triggers the PMO follow-up brief (sponsor, business unit, dates, finance, resource confirmation). |
| `ambiguous_request.txt` | A one-line request with almost no Clarity fields. |

Try them with the running API:

```bash
curl -s http://localhost:8000/api/v1/intake/parse \
  -H "Content-Type: application/json" \
  --data "$(python - <<'PY'
import json, pathlib
text = pathlib.Path("samples/complete_request.txt").read_text()
print(json.dumps({
    "raw_text": text,
    "source_channel": "email",
    "requester": {
        "name": "Dana Whitfield",
        "email": "dana.whitfield@example.com",
        "phone": "+1 555 0100",
        "business_unit": "Customer Operations"
    }
}))
PY
)" | python -m json.tool
```
