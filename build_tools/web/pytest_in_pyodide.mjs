// The repository's tests inside Pyodide, with the wheels of the web page, run by Node:
//
//   node --stack-size=4000 build_tools/web/pytest_in_pyodide.mjs \
//        --pyodide <folder with pyodide.mjs> --wheels <folder with the two wheels> \
//        --path <emtk> --path <mmfdb/src> [--path ...] -- test/core/test_no_database.py -rf
//
// It shows in minutes what does not work without threads, processes, sockets, file locks, the
// database and 64-bit integers, where the page in a browser shows one click at a time.
// okf/workflows/browser-version.md says where the folders come from and how to read the result.
import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const options = { "--pyodide": [], "--wheels": [], "--path": [], "--package": [] };
const given = process.argv.slice(2);
while (given.length && given[0] !== "--") {
  const [name, value] = given.splice(0, 2);
  if (!(name in options) || !value) {
    console.error(`unknown option or no value: ${name}`);
    process.exit(2);
  }
  options[name].push(value);
}
const pytestArguments = given.slice(1);
const [pyodideFolder] = options["--pyodide"];
if (!pyodideFolder || !pytestArguments.length) {
  console.error("needed: --pyodide <folder> and, after --, the arguments of pytest");
  process.exit(2);
}
const dist = path.resolve(pyodideFolder);
const { loadPyodide, version } = await import(pathToFileURL(path.join(dist, "pyodide.mjs")).href);
const cache = path.join(dist, "package-cache"); // packages that the folder does not hold
fs.mkdirSync(cache, { recursive: true });
const pyodide = await loadPyodide({
  indexURL: dist + path.sep,
  packageCacheDir: cache,
  packageBaseUrl: cache,
  cdnUrl: `https://cdn.jsdelivr.net/pyodide/v${version}/full/`,
  env: { HOME: "/tmp/home", PYTHONUTF8: "1", PYTHONDONTWRITEBYTECODE: "1", CHISURF_NO_USER_SETTINGS: "1" },
});
const quiet = { messageCallback: () => {} };
await pyodide.loadPackage(
  ["numpy", "scipy", "pyyaml", "Pillow", "lzma", "fonttools", "requests", "pyodide-http", "pytest", "click",
    ...options["--package"]],
  quiet,
);
for (const folder of options["--wheels"])
  for (const name of fs.readdirSync(folder).filter((n) => n.endsWith(".whl")))
    await pyodide.loadPackage(path.resolve(folder, name), quiet);

const places = ["/repo", ...options["--path"].map((_, i) => `/path/${i}`)];
[ROOT, ...options["--path"]].forEach((root, i) => {
  pyodide.FS.mkdirTree(places[i]);
  pyodide.FS.mount(pyodide.FS.filesystems.NODEFS, { root: path.resolve(root) }, places[i]);
});
pyodide.globals.set("PLACES", pyodide.toPy(places));
pyodide.globals.set("ARGUMENTS", pyodide.toPy(pytestArguments));
const code = pyodide.runPython(`
import os, pathlib, sys, types

os.makedirs("/tmp/home", exist_ok=True)
sys.path[:0] = list(PLACES)
os.chdir("/repo")

# What only the test harness needs: the account's name, and the places of the database, which the
# root conftest asks for and the page does not have.
account = types.ModuleType("pwd")
account.getpwuid = lambda uid: types.SimpleNamespace(pw_dir="/tmp/home", pw_name="web")
sys.modules["pwd"] = account
store = types.ModuleType("mmfdb.store")
store.__path__ = []
resolver = types.ModuleType("mmfdb.store.database_resolver")
resolver.object_store_root = lambda: pathlib.Path("/tmp/mmfdb/objects")
resolver.user_database_path = lambda: pathlib.Path("/tmp/mmfdb/mmfdb.db")
sys.modules["mmfdb.store"], sys.modules["mmfdb.store.database_resolver"] = store, resolver
import mmfdb.config

mmfdb.config.configured_database_path = lambda *a, **k: None
mmfdb.config.configured_database_url = lambda *a, **k: None

# As the page starts; but work that is started runs at once, because no frame follows here.
from chisurf.core.runtime import foreground
from chisurf import web

assert foreground.install(lambda work: work())
web._install_tttrlib_python_modules()
web.platform_numpy()

import pytest

int(pytest.main(["-q", "-p", "no:cacheprovider", "--basetemp=/tmp/pytest", "-o", "addopts=", "--tb=short",
                 "--continue-on-collection-errors", *ARGUMENTS]))
`);
process.exit(code);
