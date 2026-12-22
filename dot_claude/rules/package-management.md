# Package Management

## Principle

<package_install_policy>
Never install into system/OS-bundled language runtimes (Python, Node.js, Ruby, etc.) — no `pip install`, `npm install -g`, `gem install`, or `--break-system-packages`. Use the project-scoped tools below instead.
</package_install_policy>

## Required Approach

- CLI tools: Use installed tools
- Python: Use `uv` (`uv run`, `uv pip install`, `uv venv`, `uv add`)
- Node.js: Use an installed mise-managed runtime; use project-local `node_modules` for packages
- Other languages: Use installed mise-managed runtimes and project-scoped dependency tools
- Dependencies passed to `uv run --with` / `uv add` resolve from public PyPI.
  Confirm a dependency exists on PyPI before writing it into a script — a name carried over from a design doc is not evidence that it resolves.

## CLI Tools vs Language Packages

<cli_tool_install_policy>
- Do not install CLI tools via language package managers (`pip install <cli>`, `pipx install <cli>`, `npm install -g <cli>`, `uv tool install <cli>`, etc.)
- Do not install or uninstall CLI tools with `brew`, or use `mise install` / `uninstall` / `use` / `u`; leave host tool management to the operator
</cli_tool_install_policy>
