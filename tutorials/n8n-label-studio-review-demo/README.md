# n8n + Label Studio: human review for low-confidence invoice fields

Tested 03/12/2026 on Docker Desktop (Windows): n8n 2.8.3, Label Studio 1.23.0.

## Flow
1. **Invoice review - main** (`workflow-main.json`)
   Webhook `POST /webhook/invoice-in` with `{invoice_id, fields:[{name, value, confidence, crop}]}`
   -> fields with confidence < 0.85 become one Label Studio task each (crop image, extracted value, confidence,
   and `$execution.resumeUrl` in task data) -> **Wait** node (resume on webhook, 48 h cap).
   No low fields -> auto-approved. Timeout -> `needs_manual_review`.
2. **Invoice review - Label Studio router** (`workflow-router.json`)
   Label Studio webhook `ANNOTATION_CREATED` -> `POST /webhook/ls-annotation` -> lists the project's tasks
   -> when every flagged field of that invoice has an annotation, POSTs `{corrections}` to the resume URL.
   The main run then merges: `model` / `model, confirmed` / `human fix`.

Label config: `label-config.xml` (Correct/Wrong required, text box for the fix, hotkeys 1/2).

## Run it
```
docker network create demo-net
docker run -d --name label-studio --network demo-net -p 8081:8080 -v ls-data:/label-studio/data \
  -e LABEL_STUDIO_USERNAME=... -e LABEL_STUDIO_PASSWORD=... -e LABEL_STUDIO_USER_TOKEN=... \
  -e SSRF_PROTECTION_ENABLED=false heartexlabs/label-studio:latest
docker run -d --name n8n-demo --network demo-net -p 5678:5678 -v n8n_demo_data:/home/node/.n8n n8nio/n8n:latest
python build_workflows.py      # writes the two workflow JSON files (edit token/project id first)
python test_flow.py            # end-to-end check via API;  --ui to review by hand at :8081
```

## Gotchas found while building
- Label Studio 1.23: **legacy API tokens are disabled by default** for a new organization
  ("legacy token authentication has been disabled"). Enable them in Organization settings, or use a
  Personal Access Token (refresh -> access token) in n8n.
- **SSRF protection** rejects webhook URLs that resolve to private IPs (`192.168.0.0/16` etc.), so n8n on the
  same host/network needs `SSRF_PROTECTION_ENABLED=false` or a public HTTPS URL.
- Webhook URL validation rejects bare container names (`http://n8n-demo:5678`): use a dotted hostname.
- The n8n HTTP node splits a JSON array response into one item per element: read all items in the Code node.
- Two reviewers finishing the last two fields at the same moment can both trigger a resume; the second call
  hits an already-finished execution and is ignored (`continueRegularOutput`).

## Local demo credentials
demo@aiprofreelancer.local / DemoPass2026! (n8n http://localhost:5678, Label Studio http://localhost:8081). Local only.
