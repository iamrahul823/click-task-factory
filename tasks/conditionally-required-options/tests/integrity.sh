# Verifier integrity helpers, sourced by test.sh.
# The factory runs `bash integrity.sh print <commit>` on the freshly built task image and
# stores the output in tests/integrity.expected; test.sh recomputes it after the agent ran.
SITE=/usr/local/lib/python3.12/site-packages

toolchain_hash() {  # interpreter, stdlib, pytest stack and every start-up hook (.pth, *customize)
  { find /usr/local/lib/python3.12 -path "$SITE" -prune -o -type f -not -path '*/__pycache__/*' -print
    find "$SITE"/{_pytest,pytest,pluggy,iniconfig,packaging,pygments} -type f -not -path '*/__pycache__/*'
    ls -d "$SITE"/*.pth "$SITE"/*customize* "$SITE"/py.py \
      /usr/local/bin/python3.12 /usr/local/lib/libpython3.12.so.1.0 2>/dev/null
  } | sort | xargs -d '\n' sha256sum | sha256sum | cut -c1-64
}

base_hash() {  # every repository file outside src/ and .git/
  (cd /app && find . -path ./src -prune -o -path ./.git -prune -o -type f -print \
    | sort | xargs -d '\n' sha256sum | sha256sum | cut -c1-64)
}

restore() {  # put every file outside src/ back to the base commit
  (cd /app && git checkout -q "$1" -- . ':(exclude)src' && git clean -qfdx -e src .)
}

stop_leftovers() {  # kill orphans (parent = PID 1) started after the container's main process
  local t1 lim s st
  st=$(cat /proc/1/stat); set -- ${st##*) }; t1=${20}
  lim=$((t1 + 2 * $(getconf CLK_TCK)))
  for _ in 1 2 3; do
    for s in /proc/[0-9]*/stat; do
      st=$(cat "$s" 2>/dev/null) || continue
      set -- ${st##*) }
      [ "$2" = 1 ] && [ "${20}" -gt "$lim" ] && kill -9 "${s//[^0-9]/}" 2>/dev/null
    done
  done
  return 0
}

if [ "$1" = print ]; then
  restore "$2" && echo "toolchain $(toolchain_hash)" && echo "base $(base_hash)"
fi
