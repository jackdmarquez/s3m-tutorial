"""s3m_client: a small, documented client for OLCF's S3M (Secure Scientific Service Mesh).

What it covers (see SCOPE.md for what is approved and what is not)
    jobs       Open (Odo, ...) and Moderate (Frontier, Lux): submit and follow jobs through the IRI API v2
    streaming  Open enclave ONLY: Valkey clusters and stream producers/consumers

Modules
    auth     find, read, store and check your S3M tokens (one per enclave)
    status   public status and downtimes of every resource (no token)
    iri      jobs on Open and Moderate systems (IRI API v2)
    api      manage Valkey clusters through the S3M streaming API (Open only)
    conn     connect to a cluster with the credentials file that provisioning saved
    streams  Producer / Consumer helpers built only on stream (X*) commands
    cli      the command line:  python -m s3m_client --help

Everything here is meant to be read. Full reference: docs/client-reference.md
"""

__version__ = "1.1.0"

#: Enclaves where this tutorial covers JOBS. Moderate = Frontier and Lux.
ENCLAVES = ("open", "moderate")
#: The only enclave where STREAMING is approved for everyone. Streaming code in this package never touches another. See SCOPE.md.
ENCLAVE = "open"
