# Sample requests

| File | What it demonstrates |
|---|---|
| `complete_request.txt` | A well-formed request: title, sponsor, business unit, dates, CapEx/OpEx, benefit, resource lines and strategic alignment. |
| `incomplete_request.txt` | A vague request that triggers the PMO follow-up brief (sponsor, business unit, dates, finance, resource confirmation). |
| `ambiguous_request.txt` | A one-line request with almost no Clarity fields. |
| `clarity_sandbox_import.json` | Example CA Clarity sandbox import record covering every target in `app/data/clarity_field_mapping.json`. |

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

Check the sandbox fixture matches the mapping:

```bash
cd backend
.venv/bin/python scripts/validate_clarity_mapping.py --check-fixture
```

Save a parsed payload JSON and dry-run validate it against the Clarity mapping:

```bash
cd backend
.venv/bin/python scripts/validate_clarity_mapping.py /path/to/payload.json
```
