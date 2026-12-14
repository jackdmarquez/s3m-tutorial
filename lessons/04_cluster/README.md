# Lesson 4 · Your streaming cluster

**You end with:** a running Valkey cluster of your own and a credentials file. **Time:** 10 min. **Needs:** lesson 1.

**Why:** the cluster is the meeting point: producers and consumers both connect *out* to it.

> Sharing one cluster in a class? Your instructor gives you a credentials file instead. Save it as
> `~/.config/olcf/valkey-<name>.json` with `chmod 600`, skip to step 4, and use `<name>` as your cluster name.

## Steps

1. See what S3M offers (read-only):
   ```bash
   python -m s3m_client cluster backends
   python -m s3m_client cluster list
   ```
2. Pick a name: 2-21 characters, lowercase letters, digits, dashes, starting with a letter. Make it yours, e.g. `tut-` + your initials.
   ```bash
   export STREAM_CLUSTER=tut-ab        # replace ab; the lesson scripts read this variable
   ```
3. Look at the request first. Without `--yes` nothing is sent:
   ```bash
   python -m s3m_client cluster provision $STREAM_CLUSTER
   ```
   Then create it. The default is 1 CPU and 1 GB, plenty for the tutorial:
   ```bash
   python -m s3m_client cluster provision $STREAM_CLUSTER --yes --wait
   ```
   It saves `~/.config/olcf/valkey-<name>.json` (mode 600) with the cluster's address, user **and password**. The password is
   not shown on screen. If you lose the file, `python -m s3m_client cluster creds $STREAM_CLUSTER` rebuilds it from the cluster's status
   (anyone with your project's token can do that, so a token deserves the care of a password).
4. Know the certificate situation, then connect:
   ```bash
   python -m s3m_client cluster tls --cluster $STREAM_CLUSTER
   ```
   If it says `expired`, run `export REDIS_TLS_IGNORE_EXPIRY=1` ([why and what it skips](../../docs/04-troubleshooting.md#the-tls-certificate-has-expired)).
   Put that line in every terminal you open for the lessons.
   ```bash
   python -m s3m_client stream ping --cluster $STREAM_CLUSTER
   ```

## Expected output

```
PING ok: 90 ms with connection + TLS + login, 12 ms on the open connection
```

The numbers depend on your network (a few ms to about 100 ms; the first includes the TLS handshake and login).

## Things to know

- A cluster **lives 7 days** unless extended: `python -m s3m_client cluster extend $STREAM_CLUSTER --yes`.
- It holds data **in memory**. 1 GB is for messages, not for files.
- `cluster status NAME` shows health, size and time left, with passwords hidden.
- Size: `valkey-general` accepts 1-4 CPUs and 1-4 GB of memory (`cluster backends` shows the current limits); the tutorial uses 1 and 1.
- Everyone with the credentials file can read and write your streams.

## Check yourself

- What does the credentials file contain, and why is its mode 600?
- Why is there no `--enclave` option?
- What happens to your data after 7 days if you do nothing?

→ Next: [Lesson 5 · Hello, stream](../05_hello/README.md)
