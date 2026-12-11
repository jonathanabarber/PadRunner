#!/usr/bin/env bash
# Copies the PadRunner web app (../docs) into www/ for the store build - code only, no well data.
# The app loads well data from the live website, so the download stays small and wells update nightly.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf www && mkdir -p www
for f in index.html app.js style.css config.js team.js team-ui.js icon.svg icon-192.png icon-512.png apple-touch-icon.png manifest.webmanifest; do cp "../docs/$f" www/; done
python3 - <<'PY'
p = 'www/index.html'; s = open(p).read()
tag = '<script>window.PR_DATA = "https://jonathanabarber.github.io/PadRunner/";</script>\n'
if 'PR_DATA' not in s: s = s.replace('<script src="config.js"></script>', tag + '<script src="config.js"></script>', 1)
open(p, 'w').write(s)
PY
echo "www/ ready: $(ls www | tr '\n' ' ')"
