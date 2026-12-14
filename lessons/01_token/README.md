# Lesson 1 · Your S3M tokens

**You end with:** a token stored safely and checked, for each enclave you will use. **Time:** 15 min. **Needs:** a project with S3M enabled.

**Why:** every call that submits a job or creates a cluster carries your token. S3M has **one token per enclave**: an Open token is refused by
Moderate and the other way round.

| You want to | Token needed |
|---|---|
| Lessons 2, 4-8 (Odo jobs, streaming) | **Open**, with the permissions `iri-frontend-open` (jobs) and `data-streaming` (streaming) |
| Lesson 3 (Lux and Frontier jobs) | **Moderate**, with `iri-frontend-moderate` |

## Steps (repeat for each enclave)

1. Create the token in myOLCF and copy it: **[docs/01-tokens.md](../../docs/01-tokens.md), section 1** (project → S3M Access → New Token → the right
   enclave; lifetime 24 hours; not "one-time").
2. Store it without it appearing on screen:
   ```bash
   python -m s3m_client token store --from-clipboard                       # Open
   python -m s3m_client --enclave moderate token store --from-clipboard    # Moderate
   ```
   Without a clipboard tool (or over ssh) leave out `--from-clipboard` and paste at the hidden prompt.
3. Look at what it did:
   ```bash
   ls -l ~/.config/olcf/
   ```
   Each `s3m-<enclave>.token` line must start with `-rw-------` (mode 600).
4. Check it again at any time:
   ```bash
   python -m s3m_client token check
   python -m s3m_client --enclave moderate token check
   ```

## Expected output (values are examples)

```
user        abc123_auser
project     abc123
enclave     open
permissions data-streaming, iri-frontend-open
expires     2026-12-11T13:52:18Z

OK       enclave: open
OK       it has iri-frontend-open (needed to run jobs through this client)
OK       it has the streaming permission (data-streaming)
```

For Moderate the last line says that streaming is not part of this tutorial there.

## If it fails

See the table in [docs/01-tokens.md](../../docs/01-tokens.md#3-check-it). Usual causes: created without the right permission, copied incompletely, expired,
or the token is for the other enclave.

## Check yourself

- Why are there two token files? Where are they, and who can read them?
- Why must you not paste a token into a chat?
- What happens to the clipboard after `--from-clipboard`?

→ Next: [Lesson 2 · Status and your first job](../02_first_job/README.md)
