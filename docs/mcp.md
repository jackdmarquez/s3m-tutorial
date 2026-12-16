# Use the tutorial with an AI agent (MCP server)

`s3m_mcp` is a small [MCP](https://modelcontextprotocol.io) server. It gives an agent **exactly the operations this tutorial teaches** and nothing else:
the same things you do with `python -m s3m_client`, as 21 tools. Use it when you want to say "check that Lux is up, then show me the job you would submit"
instead of typing the commands.

It is optional: every lesson works without it.

## What the agent can do

| Group | Tools |
|---|---|
| Status, token | `get_status`, `token_check` |
| Jobs (Open and Moderate) | `job_queues`, `job_whoami`, `job_resources`, `job_list`, `job_status`, `job_submit`, `job_cancel` |
| Clusters (Open only) | `cluster_backends`, `cluster_list`, `cluster_status`, `cluster_tls`, `cluster_provision`, `cluster_creds`, `cluster_extend`, `cluster_delete` |
| Streams (Open only) | `stream_ping`, `stream_info`, `stream_tail`, `stream_send` |

Not included, on purpose: storing a token (you do that yourself, lesson 1), ssh, copying files, and anything the tutorial does not cover.

## Safety rules built in

- **Everything that changes something is a preview until `confirm=True`:** `job_submit`, `job_cancel`, `cluster_provision`, `cluster_creds`, `cluster_extend`, `cluster_delete`, `stream_send`. The agent shows you the preview, and only calls again with `confirm=True` after you agree. Jobs spend allocation.
- **No secrets pass through the agent.** Tokens and cluster passwords stay in their files (`~/.config/olcf/`, mode 600); no tool returns them. Never paste a token into the chat.
- **Small by design:** a job is one node, at most 120 minutes; a cluster at most 4 CPUs and 16 GB. Streaming tools work only on the cluster you name, from its own credentials file.
- Frontier has four queues and no default: the agent has to ask you which one.

## Install

You need Python **3.10 or newer** (the rest of the tutorial runs on 3.9).

```bash
source venv/bin/activate
pip install -r requirements-mcp.txt
python -m s3m_mcp --print-config
```

`--print-config` prints the settings for **this clone**, with absolute paths, for both clients below. Copy what it prints; do not type paths by hand.

**Run these three commands in this order, with the virtual environment active.** The path it prints is the Python that runs the server: if it is the system Python (no `venv` in the path) or one without the packages, the client reports `CONNECTION_CLOSED`. `--print-config` warns on the screen when that is the case.

### Claude Code

Run the `claude mcp add ...` line it printed, once. Then start `claude` in any folder and ask, for example:

> Is Odo up? Which queues does Frontier have?

Check it with `/mcp` inside Claude Code: `s3m-tutorial` should be listed as connected.

### Antigravity

Open the agent's menu, choose **MCP servers**, then **Manage MCP servers** and **View raw config**, and add the `s3m-tutorial` entry that `--print-config` printed inside `mcpServers`. Save it and refresh the server list.

### Other clients

Any MCP client that starts a server over stdio works. The command is `python -m s3m_mcp` with `PYTHONPATH` set to the repository folder, which is what `--print-config` prints.

## The expired certificate

The clusters' TLS certificate expired on 2026-10-07. `--print-config` already adds `REDIS_TLS_IGNORE_EXPIRY=1` to the server's environment (it skips **only** the expiry date; the chain and host name are still checked). Print the settings with `--no-cert-workaround` to leave it out once OLCF renews the certificate.

## Try it, step by step

1. "What is the status of Odo, Lux and Frontier?" (`get_status`)
2. "Check my Open token." (`token_check`)
3. "Show me the queues on Frontier." (`job_queues`)
4. "Preview a hello job on Odo for project abc123 in `/gpfs/.../s3m-tutorial`." You get the JobSpec and nothing is sent.
5. Only if you want to spend the allocation: "Submit it." The agent calls `job_submit` again with `confirm=True`.
6. "List my clusters", "ping mycluster", "send a message to run demo1", "show me the last messages".

## If something goes wrong

| Symptom | Fix |
|---|---|
| `ImportError` or `needs Python 3.10+` | Use Python 3.10 or newer for the venv, then `pip install -r requirements-mcp.txt` |
| `CONNECTION_CLOSED` when the client starts the server | It is using a Python that lacks the packages (often the system Python). Activate the venv, `pip install -r requirements-mcp.txt`, remove the old entry (`claude mcp remove s3m-tutorial`) and add the one `--print-config` prints now |
| The client says the server failed to start | Run `python -m s3m_mcp --print-config` again and paste what it prints: the paths must be absolute and point to your venv's Python |
| A tool answers `no token file ...` | Store the token first (lesson 1): the server reads `~/.config/olcf/s3m-<enclave>.token` |
| `no credentials file for cluster ...` | Create the cluster (lesson 4) or run `cluster_creds` for an existing one |
| Certificate errors on the stream tools | `REDIS_TLS_IGNORE_EXPIRY=1` must be in the server's `env` (see above), then restart the server |
