# Packaging and distribution

GCC ships as a Python package (`pip`/`pipx`), a source ZIP with `.sha256`
checksum, and a Windows Inno Setup installer. This directory holds the
maintainers' checklist and generator for the package-manager manifests that
make GCC installable by name.

## Generate manifests

```bash
python scripts/generate_package_manifests.py \
  --sha256 <release-zip-sha256> \
  --output-dir packaging/generated
```

The generator is offline. It renders, from the single-source version:

- `winget/GitHub.CommandCenter.yaml` - for submission to
  [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs) once the
  signed installer is attached to the GitHub release.
- `homebrew/github-command-center.rb` - for a Homebrew tap once the package
  is published to PyPI; point `url`/`sha256` at the PyPI sdist at submission.
- `scoop/github-command-center.json` - for
  [ScoopInstaller/Main](https://github.com/ScoopInstaller/Main) once the
  release ZIP checksum is known.

Without `--sha256` the checksum fields contain `REPLACE_WITH_RELEASE_SHA256`
so a template can never be mistaken for a verified manifest.

## Release checklist

1. Bump `__version__` (single source) and run the four gates.
2. Build `dist/*.zip` + `.sha256`, the wheel/sdist and the Windows installer.
3. Sign the installer (Authenticode) and notarize the macOS build.
4. Publish to PyPI (`pipx install github-command-center` then works).
   Project metadata (SPDX `license = "MIT"`, classifiers, project URLs) is
   declared in `pyproject.toml` and verified from the built wheel's
   `METADATA`. Preferred publishing path: PyPI Trusted Publishing - add a
   pending publisher for this repository/workflow/environment `pypi`, then
   enable a publish job in the release workflow. Never commit API tokens.
5. Regenerate manifests with the real checksum and open the winget, Scoop
   and Homebrew tap pull requests.
6. Attach the ZIP, checksum, installer and SBOM to the GitHub release.

## Not yet shipped

- macOS `.dmg`/`.pkg` and notarization (CI smoke runs on `macos-latest`).
- Flatpak and AppImage manifests (planned after the desktop entry/icon are
  finalized).
- Auto-update beyond the existing SHA-256 verified release flow.
