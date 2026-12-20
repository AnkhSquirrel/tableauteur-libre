# Security

## Supported versions

Only the latest release, and the `main` branch, get security fixes.

## Threat model

Tableauteur Libre is a local, single-user (or single-household) server. By design:
- it has **no authentication and no HTTPS**: anyone who can reach the page can use it, install and delete
  resources, and clear the history. Exposing it beyond a trusted network needs a reverse proxy that asks for a
  password (see [docs/SELF-HOSTING.md](docs/SELF-HOSTING.md));
- it trusts the official distribution points of the resources it downloads, and checks each file's size, plus a
  checksum for versioned files.

Within that model, these are vulnerabilities:
- a request from another website that changes state, or reads data (CSRF, CORS, DNS rebinding past the `Host`
  check);
- script injection into the page, for example data from a resource rendered as HTML, or a way around the
  Content-Security-Policy;
- reading files outside `web/` or the data folder (path traversal);
- the server opening a network connection the user did not ask for;
- a crafted resource file that makes a build write outside the data folder.

## Reporting a vulnerability

Please report it privately with GitHub's
[private vulnerability reporting](https://github.com/AnkhSquirrel/tableauteur-libre/security/advisories/new), not
in a public issue. Include the version, how the server is run (Python or Docker, and its settings), and the steps
to reproduce. You should get an answer within a week.
