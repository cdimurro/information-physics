# Security Policy

`information-physics` is a zero-dependency, pure-Python local calculation library and read-only stdio MCP server. It makes no network calls, reads no environment credentials, and writes files only when explicitly directed by the caller (e.g., `information-physics report --output ...`).

## Reporting a Vulnerability

Please report security or integrity issues (such as canonical serialization mismatches or digest verification bypasses) privately via GitHub Security Advisories at:

https://github.com/cdimurro/information-physics/security/advisories/new

Please include a minimal reproduction payload and Python version.
