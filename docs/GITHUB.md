# GitHub

## Current location

Branch **`rsi-cluster-system`** on [investment-research-ai](https://github.com/chatpongt/investment-research-ai/tree/rsi-cluster-system)

Local repo: `~/RSI` → tracks `origin/rsi-cluster-system`

## Split to dedicated repo (optional)

เมื่อ `gh auth login` แล้ว:

```bash
cd ~/RSI
gh repo create rsi-cluster-system --public \
  --description "RSI Cluster — OBSERVE + YouTube/NotebookLM → Notion" \
  --push
git remote set-url origin git@github.com:chatpongt/rsi-cluster-system.git
```

## Workflow doc

[`youtube-notebooklm-workflow.md`](./youtube-notebooklm-workflow.md) — design หลักสำหรับ refactor YouTube pipeline