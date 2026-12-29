# Development, tests and releases

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md) · [Inventory](inventory.md)

## Source layout, tests and reproducible package build

Sources live under `cmk_addons_plugins/fortimanager/`.
`cmk_addons/plugins` is a symlink to `../cmk_addons_plugins`, enabling local
imports through `cmk_addons.plugins.fortimanager`. Only `cmk_addons_plugins`
is packaged; the import symlink is excluded.

| File | Purpose |
| --- | --- |
| `libexec/agent_fortimanager` | HTTPS client, login/logout, API collection and agent section output |
| `server_side_calls/fortimanager.py` | Builds the special-agent command from the host and rule settings, including password references |
| `rulesets/special_agent.py` | Connection settings, credentials and ADOM exclusions in Setup |
| `rulesets/check_parameters.py` | Configurable monitoring thresholds and units |
| `graphing/fortimanager.py` | Metrics, graphs and license perfometer |
| `agent_based/fortimanager.py` | Compatibility imports for checks compiled before the module split |
| `agent_based/fortimanager_api.py` | JSON parser and API status |
| `agent_based/fortimanager_system.py` | System overview, version and global device group utilization |
| `agent_based/fortimanager_license.py` | Device license capacity and utilization |
| `agent_based/fortimanager_adoms.py` | Per-ADOM device counts by type and FortiSASE Fabric Connector status |
| `agent_based/fortimanager_support.py` | Support status and expiry |
| `agent_based/fortimanager_resources.py` | CPU, memory and disk |
| `lib/common.py` | Shared validation, numeric conversion and singleton discovery |

All checks continue to consume the shared `fortimanager` agent section.
Splitting the modules does not change service names or plugin IDs.

The data flow is: the Setup rule supplies connection settings, the server-side
call starts the collector, and the collector fetches API data using the selected
authentication method. Admin user mode logs in and out; API user mode uses a token. It then emits the JSON agent section. The parser validates that section;
the individual checks discover services and produce states and metrics.

Run these commands from the project root using Python 3.12 to match CI.
Create a virtual environment once and activate it in each new shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -B -m unittest discover -s tests -v
python3 -B build_mkp.py
```

Offline tests cover HTTP/JSON-RPC handling, session cookies, logout,
Bearer headers, token collection without GUI queries or login/logout,
authentication-specific discovery, secret-reference forwarding,
authentication errors, partial failures, empty ADOMs, ADOM name encoding,
missing values, license calculations, support expiry, memory units, plugin
registration and package contents, including the executable special agent.
They also model both extended dictionary constructors and verify that saved,
empty and disabled exclusion lists remain unchanged.

Without a local Checkmk installation, tests use API doubles. These do not
replace installation and discovery in a real site. Firmware-specific GUI
endpoints, memory units and account permissions must match the target appliance.
Package construction requires no external dependencies and excludes tests
and Python caches.

For a standalone API test, the agent can read its password from stdin:

```sh
python3 cmk_addons_plugins/fortimanager/libexec/agent_fortimanager \
  --address fmg.example.org --user monitoring --password-stdin
```

For an API user, read the generated token from stdin instead:

```sh
python3 cmk_addons_plugins/fortimanager/libexec/agent_fortimanager \
  --address fmg.example.org --api-token-stdin
```

Supply the secret through stdin for terminal tests. Use the Checkmk rule
for production operation.

The package test compares the built MKP with `tests/expected_package.json`.
When adding, renaming or removing packaged files, review the file list and
update the expected paths and executable in the same change.

To check reproducibility, compare the default build above with a second build
using the same sources and Python environment. A silent `cmp` with exit code 0
means the files are identical.

```sh
first=$(mktemp) &&
  cp check_fortimanager-1.0.5.mkp "$first" &&
  python3 -B build_mkp.py &&
  cmp "$first" check_fortimanager-1.0.5.mkp &&
  rm "$first"
```

## Check the installed package

As the Checkmk site user, replace `HOST` with the configured host name.
Use `cmk -D HOST` to check the data source and `cmk -d HOST` to inspect the agent output.
After service discovery, run `cmk -nv HOST` and compare the results with the
[monitoring guide](monitoring.md). Keep the agent output private.

## CI and releases

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`.
Changes limited to Markdown files (`**/*.md`) and documentation paths
(`**/docs/**`) skip the workflow. CI runs lint checks and offline tests,
then builds the MKP.

Only a successful push build on `main` triggers publication of the versioned
MKP as a GitHub Release asset. `.github/scripts/release_version.py` reuses
the highest stable `vMAJOR.MINOR.PATCH` tag on the current commit.
Otherwise it increments the highest stable tag's patch number or starts at
`v1.0.0` if no stable tags exist.

The release job uses the automatic `GITHUB_TOKEN` with `contents: write`.

Download installable packages from the repository's
[GitHub Releases](https://github.com/mayuranasairatnam/checkmk_fortimanager/releases).

Local builds default to `1.0.5` and produce `check_fortimanager-1.0.5.mkp`.
To override the version for one build, run `python3 -B build_mkp.py --version 1.2.3`.

## Lint checks

Run the workflow commands from the project root with the virtual environment
active. Ruff checks Python files and the extensionless script pattern shown
below. yamllint checks YAML files.

```sh
python3 -m pip install ruff==0.17.4 yamllint==1.38.0
python3 -m ruff check --isolated --target-version py311 --select E4,E7,E9,F --config 'extend-include = ["**/libexec/agent_*"]' .
yamllint -d '{extends: default, ignore: [".git/", ".venv/", ".ansible/", "dist/"]}' .
```
