# Prerequisites

## What you need

| Need | For | How to get it | Time |
|---|---|---|---|
| A computer with **Python 3.9+** and a terminal (macOS, Linux, or WSL) | everything | python.org, your package manager | 5 min |
| An **OLCF account** in a project that has **S3M enabled** | tokens (lesson 1) | Account Request Form in myOLCF; ask your PI whether the project has S3M | days to weeks the first time |
| Outbound **HTTPS (port 443)** to `s3m.olcf.ornl.gov`, `amsc-open.s3m.olcf.ornl.gov`, `amsc-moderate.s3m.olcf.ornl.gov` and (streaming) `*.streamio.s3m.olcf.ornl.gov` | all lessons | normally open; from inside corporate networks ask IT | |
| An **Odo account** (XCAMS/UCAMS password) and an **allocation** in the project | lessons 2 and 8 | Odo access is given through OLCF training events; the instructor tells you | |
| A **Moderate account** with an **RSA SecurID** token (PIN + tokencode, or the RSA app) and an allocation | lesson 3 only | Account Request Form, PI approval, RSA activation: can take weeks. Skip lesson 3 without it | weeks |
| `ssh` and `tar` | lessons 2, 3, 8 | preinstalled on macOS/Linux | |

You can follow **lessons 1 and 4-7 with only an Open token** (no RSA, no allocation): streaming from a laptop. Lesson 3 (Lux, Frontier) is the only one that needs a Moderate account.

Ask your instructor for: the **project id** (like `abc123`), and whether you each create your own
cluster or share one (see the [instructor guide](instructor-guide.md#one-cluster-each-or-one-for-everyone)).

## Install

```bash
git clone https://github.com/jackdmarquez/s3m-tutorial s3m-tutorial
cd s3m-tutorial
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m s3m_client --version
```

Expected last line: `s3m_client 1.1.0 (streaming enclave: open)`. Then `python -m s3m_client status` should list the six resources.

Every later command assumes you are in this folder with the virtual environment active
(`source venv/bin/activate`; your prompt shows `(venv)`). A new terminal needs the `source` line again.

**macOS with python.org Python:** if you see `CERTIFICATE_VERIFY_FAILED` in a script that is not part
of this repository, run `export SSL_CERT_FILE=$(python -m certifi)`. The client already uses certifi.

## Rehearse offline (optional)

You can run lessons 5, 6, 7 and the job script of lesson 8 against a **local** Redis that behaves like
an S3M cluster (it only accepts stream commands). It needs no account and no token. It is also the
fallback if the network or the service has a bad day during a class.

```bash
brew install redis                      # macOS;  Debian/Ubuntu: sudo apt install redis-server
scripts/local_redis.sh start
export S3M_CONFIG_DIR="$PWD/.local"
export STREAM_CLUSTER=local
python -m s3m_client stream ping --cluster local
```

Expected: `PING ok: 0 ms with connection + TLS + login, 1 ms on the open connection` (the "TLS" is
only a label; the local server is plain). From here, skip lessons 1-4 and use `--cluster local`
everywhere. When done: `scripts/local_redis.sh stop`.

## Check list before lesson 1

- [ ] `python -m s3m_client --version` prints the version
- [ ] You know your **project id**
- [ ] You can open myOLCF in a browser and see your project
