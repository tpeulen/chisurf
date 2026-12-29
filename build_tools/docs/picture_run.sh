#!/bin/bash
# Run a picture script where no path, user or host of this computer can be read in the picture.
#
#   picture_run.sh OUT NAME COMMAND...
#
# The command runs in a private mount namespace (bubblewrap, Linux) without network and without a
# display. It sees the tree as /srv/chisurf (read only), its settings as /srv/settings, the scratch
# folder as /srv/scratch, the photon files as /srv/tttr-data, and is the user "user" on the host
# "workstation". Its pictures land in OUT/docs, a copy of the tree's docs/ that is made once:
# look at them there, then copy them into the tree.
#
# Example, with the checkouts of the other programs beside this one:
#
#   export PYTHON_ENV=~/envs/test EMTK=~/dev/emtk CHIMOL=~/dev/chimol MMFDB=~/dev/mmfdb
#   export NDXPLORER=~/dev/ndxplorer TTTR_DATA=~/data/tttr-data
#   build_tools/docs/picture_run.sh /tmp/pictures audifier \
#       python docs/guides/screenshots/tool_windows.py audifier_waterfall
#
# Further variables: TTTRLIB, IMP_BFF (folders that hold the built packages, when the environment has
# none), BFF_DATA (the rotamer library, for QuEst), THREADS (default 2). NAME must differ between two
# runs at the same time. Run each script alone in a namespace: settings stay from run to run in
# OUT/run/NAME, remove that folder for a fresh start.
set -eu
[ $# -ge 3 ] || { sed -n '2,25p' "$0"; exit 2; }
OUT=$(mkdir -p "$1" && cd "$1" && pwd); NAME=$2; shift 2
case "$NAME" in *[!A-Za-z0-9_.-]*) echo "NAME: letters, digits, _ . - only" >&2; exit 2;; esac
TREE=${TREE:-$(cd "$(dirname "$0")/../.." && pwd)}
RUN=$OUT/run/$NAME
mkdir -p "$RUN/settings/cache" "$RUN/scratch" "$RUN/home" "$RUN/data" "$RUN/mmfdb" "$OUT/cache"
[ -d "$OUT/docs" ] || cp -r "$TREE/docs" "$OUT/docs"
printf 'user:x:%s:%s:User:/srv/home:/bin/bash\n' "$(id -u)" "$(id -g)" > "$OUT/passwd"
printf 'user:x:%s:\n' "$(id -g)" > "$OUT/group"

BIND=() PATHS=/srv/chisurf:/srv/chisurf/docs/guides BIN=/usr/bin:/bin
place() {  # folder on this computer, folder in the namespace, folder for PYTHONPATH ("" = none)
  [ -n "$1" ] || return 0
  BIND+=(--ro-bind "$1" "$2"); [ -z "$3" ] || PATHS=$3:$PATHS
}
place "${TTTR_DATA:-}" /srv/tttr-data ""
place "${BFF_DATA:-}" /srv/bffdata ""
place "${NDXPLORER:-}" /srv/chisurf/modules/ndxplorer /srv/chisurf/modules/ndxplorer
place "${CHIMOL:-}" /srv/chimol /srv/chimol
place "${MMFDB:-}" /srv/mmfdb /srv/mmfdb/src
place "${EMTK:-}" /srv/emtk /srv/emtk
place "${IMP_BFF:-}" /srv/bff /srv/bff
place "${TTTRLIB:-}" /srv/tttrlib /srv/tttrlib
place "${PYTHON_ENV:-}" /srv/python "" && [ -z "${PYTHON_ENV:-}" ] || BIN=/srv/python/bin:$BIN

exec bwrap --die-with-parent --unshare-user --unshare-pid --unshare-uts --unshare-net --unshare-ipc \
  --hostname workstation \
  --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /home --tmpfs /srv --tmpfs /run \
  --ro-bind "$OUT/passwd" /etc/passwd --ro-bind "$OUT/group" /etc/group \
  --ro-bind "$TREE" /srv/chisurf --bind "$OUT/docs" /srv/chisurf/docs \
  ${BIND[@]+"${BIND[@]}"} \
  --bind "$RUN/settings" /srv/settings --bind "$OUT/cache" /srv/settings/cache \
  --bind "$RUN/mmfdb" /srv/mmfdb-settings --bind "$RUN/scratch" /srv/scratch \
  --bind "$RUN/home" /srv/home --bind "$RUN/data" /srv/data \
  --chdir /srv/chisurf --clearenv \
  --setenv PATH "$BIN" --setenv HOME /srv/home --setenv USER user --setenv LOGNAME user \
  --setenv LANG C.UTF-8 --setenv LC_NUMERIC C --setenv TERM xterm-256color --setenv SHELL /bin/bash \
  --setenv PYTHONPATH "$PATHS" --setenv PYTHONUNBUFFERED 1 --setenv PYTHONUTF8 1 \
  --setenv PYTHONDONTWRITEBYTECODE 1 --setenv OMP_NUM_THREADS "${THREADS:-2}" \
  --setenv OPENBLAS_NUM_THREADS 1 --setenv MKL_NUM_THREADS 1 --setenv MPLBACKEND Agg \
  --setenv VK_DRIVER_FILES /usr/share/vulkan/icd.d/lvp_icd.x86_64.json --setenv LIBGL_ALWAYS_SOFTWARE 1 \
  --setenv QT_QPA_PLATFORM offscreen --setenv WAYLAND_DISPLAY "" --setenv DISPLAY "" \
  --setenv IMP_BFF_GPU off --setenv IMP_BFF_DATA /srv/bffdata --setenv TMPDIR /srv/scratch \
  --setenv CHISURF_SETTINGS_DIR /srv/settings --setenv MMFDB_SETTINGS_DIR /srv/mmfdb-settings \
  --setenv CHISURF_SHOT_DATA /srv/data/pictures --setenv TTTRLIB_DATA /srv/tttr-data \
  --setenv CHISURF_TTTR_DATA /srv/tttr-data "$@"
